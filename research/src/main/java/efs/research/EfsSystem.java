package efs.research;

import com.wearelunatic.efs.crypto.AuthenticatedFieldCipher;
import com.wearelunatic.efs.crypto.ExactBlindIndexer;
import com.wearelunatic.efs.crypto.NgramBlindIndexer;
import com.wearelunatic.efs.crypto.ScopedKeyDeriver;
import com.wearelunatic.efs.language.CanonicalTextNormalizer;
import com.wearelunatic.efs.search.EncryptedFuzzySearchService;
import com.wearelunatic.efs.search.FuzzySearchResult;
import com.wearelunatic.efs.search.IndexLeakage;
import com.wearelunatic.efs.search.ProtectedDeletionStrategy;
import com.wearelunatic.efs.search.ProtectedExactStrategy;
import com.wearelunatic.efs.search.ProtectedIndexStrategy;
import com.wearelunatic.efs.search.ProtectedNgramStrategy;
import com.wearelunatic.efs.search.SearchOutcome;
import com.wearelunatic.efs.search.SearchPolicy;
import com.wearelunatic.efs.search.SearchRequest;
import com.wearelunatic.efs.search.TokenIndexRepository;
import java.security.SecureRandom;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import javax.crypto.spec.SecretKeySpec;

/** The shipped EncryptedFuzzySearchService over a pluggable token repository. */
public final class EfsSystem implements SearchSystem {
  public enum Kind {
    /** exact + bigram + trigram tokens; APPROXIMATE contract (production allowlist). */
    NGRAM_2_3,
    /** bigram tokens only with a count-filter retrieval repository (research variant). */
    NGRAM_2_COUNT_FILTER,
    /** exact + deletion neighbourhood of radius r; BOUNDED_FUZZY contract (outside allowlist). */
    DELETION
  }

  private static final String KEY_ID = "k1";
  private static final String FIELD = "name";

  private final String id;
  private final Kind kind;
  private final int radius;
  private int candidateLimit;
  private String idOverride;
  private final TokenIndexRepository repository;
  private final String tenant;
  private final EncryptedFuzzySearchService service;
  private final Runnable beforeBuild;
  private final java.util.function.Supplier<Long> footprint;

  public EfsSystem(
      String id,
      Kind kind,
      int radius,
      int candidateLimit,
      TokenIndexRepository repository,
      Runnable beforeBuild,
      java.util.function.Supplier<Long> footprint) {
    this.id = id;
    this.kind = kind;
    this.radius = radius;
    this.candidateLimit = candidateLimit;
    this.repository = repository;
    this.beforeBuild = beforeBuild;
    this.footprint = footprint;
    this.tenant = "tenant-" + id;
    byte[] raw = new byte[32];
    new SecureRandom().nextBytes(raw);
    ScopedKeyDeriver deriver =
        new ScopedKeyDeriver(ignored -> new SecretKeySpec(raw, "HmacSHA256"));
    List<ProtectedIndexStrategy> strategies =
        switch (kind) {
          case NGRAM_2_3 ->
              List.of(
                  new ProtectedExactStrategy(new ExactBlindIndexer()),
                  new ProtectedNgramStrategy(2, new NgramBlindIndexer()),
                  new ProtectedNgramStrategy(3, new NgramBlindIndexer()));
          case NGRAM_2_COUNT_FILTER ->
              List.of(new ProtectedNgramStrategy(2, new NgramBlindIndexer()));
          case DELETION ->
              List.of(
                  new ProtectedExactStrategy(new ExactBlindIndexer()),
                  new ProtectedDeletionStrategy(
                      new ExactBlindIndexer(),
                      radius,
                      ProtectedDeletionStrategy.DEFAULT_MAX_INPUT_CODE_POINTS,
                      ProtectedDeletionStrategy.DEFAULT_MAX_TOKEN_COUNT));
        };
    SearchPolicy policy =
        kind != Kind.DELETION
            ? SearchPolicy.productionDefault()
            : new SearchPolicy(
                Set.of("efs-exact", "efs-delete-r" + radius),
                Set.of(IndexLeakage.EQUALITY, IndexLeakage.FREQUENCY, IndexLeakage.TOKEN_OVERLAP));
    this.service =
        new EncryptedFuzzySearchService(
            deriver,
            new AuthenticatedFieldCipher(),
            new CanonicalTextNormalizer(),
            strategies,
            repository,
            policy);
  }

  @Override
  public String id() {
    return idOverride == null ? id : idOverride;
  }

  /** Reuses the built index with a different candidate cap. */
  public void useCandidateLimit(int limit) {
    this.candidateLimit = limit;
    this.idOverride = id + "-cap" + limit;
  }

  @Override
  public void build(List<String> values) throws Exception {
    beforeBuild.run();
    repository.initializeSchema();
    for (int i = 0; i < values.size(); i++) {
      service.indexValue(tenant, FIELD, "r" + i, KEY_ID, values.get(i));
    }
  }

  @Override
  public QueryResult query(String text, int k) throws Exception {
    SearchRequest request =
        kind != Kind.DELETION
            ? SearchRequest.approximate(tenant, FIELD, KEY_ID, text, candidateLimit, 0.0)
            : SearchRequest.boundedFuzzy(tenant, FIELD, KEY_ID, text, k, candidateLimit, 0.0);
    if (repository instanceof CountFilterTokenIndex filter) {
      filter.setEditBudget(k);
    }
    SearchOutcome outcome = service.search(request);
    Set<Integer> candidates = new TreeSet<>();
    Set<Integer> matches = new TreeSet<>();
    for (FuzzySearchResult result : outcome.matches()) {
      int index = Integer.parseInt(result.recordId().substring(1));
      candidates.add(index);
      if (levenshtein(text, result.value()) <= k) {
        matches.add(index);
      }
    }
    boolean incomplete =
        outcome.candidateLimitExceeded()
            || (repository instanceof CountFilterTokenIndex filter && filter.noGuarantee());
    boolean claimed =
        repository instanceof CountFilterTokenIndex
            ? !incomplete
            : outcome.candidateRetrievalComplete();
    return new QueryResult(candidates, matches, incomplete, claimed, outcome.candidatesVerified());
  }

  private static int levenshtein(String a, String b) {
    return new com.wearelunatic.efs.search.CodePointLevenshteinScorer().distance(a, b);
  }

  @Override
  public String placement() {
    return repository instanceof com.wearelunatic.efs.postgres.PostgresTokenIndexRepository
        ? "persistent-keyed-token-index+ciphertext(postgresql)"
        : "keyed-token-heap-index+ciphertext(in-process)";
  }

  @Override
  public void insert(int recordId, String value) throws Exception {
    service.indexValue(tenant, FIELD, "r" + recordId, KEY_ID, value);
  }

  @Override
  public void remove(int recordId, String value) throws Exception {
    service.delete(tenant, FIELD, "r" + recordId);
  }

  @Override
  public long footprintBytes() {
    return footprint.get();
  }
}
