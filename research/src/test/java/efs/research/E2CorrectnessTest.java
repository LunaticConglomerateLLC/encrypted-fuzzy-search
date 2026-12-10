package efs.research;

import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertFalse;
import static org.testng.Assert.assertTrue;
import static org.testng.Assert.expectThrows;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.AuthenticatedFieldCipher;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ExactBlindIndexer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.NgramBlindIndexer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ScopedKeyDeriver;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.language.CanonicalTextNormalizer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.CodePointLevenshteinScorer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.EncryptedFuzzySearchService;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.IndexLeakage;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedDeletionStrategy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedExactStrategy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedIndexStrategy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedNgramStrategy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedToken;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchOutcome;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchPolicy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchRequest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.testng.annotations.Test;

/** E2: retrieval-correctness checks against a brute-force Levenshtein oracle. */
public class E2CorrectnessTest {
  private static final CodePointLevenshteinScorer LEV = new CodePointLevenshteinScorer();

  private static List<String> allStrings(String alphabet, int maxLength) {
    List<String> out = new ArrayList<>();
    List<String> level = List.of("");
    for (int len = 1; len <= maxLength; len++) {
      List<String> next = new ArrayList<>();
      for (String prefix : level) {
        for (char c : alphabet.toCharArray()) {
          next.add(prefix + c);
        }
      }
      out.addAll(next);
      level = next;
    }
    return out;
  }

  /** H1: |G(q) ∩ G(s)| >= |G(q)| - k*q whenever ed(q,s) <= k (distinct grams, no padding). */
  @Test
  public void countFilterBoundHoldsExhaustively() {
    List<String> strings = allStrings("abc", 6);
    long checked = 0;
    for (int q : new int[] {2, 3}) {
      for (int k : new int[] {1, 2}) {
        for (String query : strings) {
          if (query.length() < q) {
            continue;
          }
          Set<String> queryGrams = Grams.of(query, q);
          int threshold = queryGrams.size() - k * q;
          for (String record : strings) {
            if (record.length() < q || LEV.distance(query, record) > k) {
              continue;
            }
            checked++;
            int shared = Grams.sharedCount(queryGrams, Grams.of(record, q));
            assertTrue(
                shared >= threshold,
                "bound violated q=" + q + " k=" + k + " query=" + query + " record=" + record);
          }
        }
      }
    }
    System.out.println("E2 count-filter exhaustive pairs checked: " + checked);
  }

  /** H1b: when the threshold is not positive the filter gives no guarantee; show it is real. */
  @Test
  public void shortStringsCanShareNoToken() {
    assertEquals(LEV.distance("lee", "lxe"), 1);
    assertFalse(Grams.sharesAny(Grams.production("lee"), Grams.production("lxe")));
    assertEquals(LEV.distance("li", "lo"), 1);
    assertFalse(Grams.sharesAny(Grams.production("li"), Grams.production("lo")));

    List<String> strings = allStrings("abc", 6);
    int invisible = 0;
    int maxLengthWithInvisible = 0;
    for (String a : strings) {
      Set<String> ga = Grams.production(a);
      for (String b : strings) {
        if (LEV.distance(a, b) == 1 && !Grams.sharesAny(ga, Grams.production(b))) {
          invisible++;
          maxLengthWithInvisible =
              Math.max(maxLengthWithInvisible, Math.min(a.length(), b.length()));
        }
      }
    }
    System.out.println(
        "E2 ed=1 pairs with zero shared bigram/trigram token over {a,b,c}^<=6: "
            + invisible
            + ", longest shorter-string length among them: "
            + maxLengthWithInvisible);
    assertTrue(invisible > 0);
  }

  /** The plaintext gram model matches the shipped token implementation. */
  @Test
  public void gramModelMatchesRealTokens() throws Exception {
    byte[] raw = new byte[32];
    new SecureRandom().nextBytes(raw);
    SecretKey key = new SecretKeySpec(raw, "HmacSHA256");
    ProtectedNgramStrategy bi = new ProtectedNgramStrategy(2, new NgramBlindIndexer());
    ProtectedNgramStrategy tri = new ProtectedNgramStrategy(3, new NgramBlindIndexer());
    List<String> strings = allStrings("ab", 5);
    strings.addAll(List.of("lee", "lxe", "li", "lo", "smith", "smyth", "nguyen", "o'brien"));
    for (String a : strings) {
      for (String b : strings) {
        Set<ProtectedToken> ta = new HashSet<>(bi.createTokens(key, a, null));
        ta.addAll(tri.createTokens(key, a, null));
        Set<ProtectedToken> tb = new HashSet<>(bi.createTokens(key, b, null));
        tb.addAll(tri.createTokens(key, b, null));
        Set<ProtectedToken> shared = new HashSet<>(ta);
        shared.retainAll(tb);
        assertEquals(
            shared.size(),
            Grams.sharedCount(Grams.production(a), Grams.production(b)),
            a + " vs " + b);
      }
    }
  }

  /** H3 (algorithm): deletion neighbourhood of radius r shares a token for every ed <= r pair. */
  @Test
  public void deletionNeighbourhoodIsCompleteExhaustively() throws Exception {
    byte[] raw = new byte[32];
    new SecureRandom().nextBytes(raw);
    SecretKey key = new SecretKeySpec(raw, "HmacSHA256");
    List<String> strings = allStrings("abc", 5);
    strings.add("");
    for (int r : new int[] {1, 2}) {
      ProtectedDeletionStrategy strategy =
          new ProtectedDeletionStrategy(new ExactBlindIndexer(), r, 128, 4096);
      List<Set<ProtectedToken>> tokens = new ArrayList<>();
      for (String s : strings) {
        tokens.add(new HashSet<>(strategy.createTokens(key, s, null)));
      }
      long checked = 0;
      for (int i = 0; i < strings.size(); i++) {
        for (int j = 0; j < strings.size(); j++) {
          if (LEV.distance(strings.get(i), strings.get(j)) <= r) {
            checked++;
            Set<ProtectedToken> shared = new HashSet<>(tokens.get(i));
            shared.retainAll(tokens.get(j));
            assertFalse(
                shared.isEmpty(), "r=" + r + " missed " + strings.get(i) + " vs " + strings.get(j));
          }
        }
      }
      System.out.println("E2 deletion r=" + r + " pairs checked: " + checked);
    }
  }

  private EncryptedFuzzySearchService service(
      MemoryTokenIndex index,
      List<? extends ProtectedIndexStrategy> strategies,
      SearchPolicy policy) {
    byte[] raw = new byte[32];
    new SecureRandom().nextBytes(raw);
    return new EncryptedFuzzySearchService(
        new ScopedKeyDeriver(ignored -> new SecretKeySpec(raw, "HmacSHA256")),
        new AuthenticatedFieldCipher(),
        new CanonicalTextNormalizer(),
        strategies,
        index,
        policy);
  }

  /** C2: the service never claims completeness for n-gram retrieval and refuses BOUNDED_FUZZY. */
  @Test
  public void ngramServiceDoesNotClaimCompleteness() throws Exception {
    MemoryTokenIndex index = new MemoryTokenIndex();
    EncryptedFuzzySearchService svc =
        service(
            index,
            List.of(
                new ProtectedExactStrategy(new ExactBlindIndexer()),
                new ProtectedNgramStrategy(2, new NgramBlindIndexer()),
                new ProtectedNgramStrategy(3, new NgramBlindIndexer())),
            SearchPolicy.productionDefault());
    svc.indexValue("t", "name", "r1", "k1", "lee");
    svc.indexValue("t", "name", "r2", "k1", "li");
    SearchOutcome outcome =
        svc.search(SearchRequest.approximate("t", "name", "k1", "lxe", 100, 0.0));
    assertTrue(outcome.matches().isEmpty(), "lxe must not retrieve lee under n-gram retrieval");
    assertFalse(outcome.candidateRetrievalComplete());
    expectThrows(
        IllegalArgumentException.class,
        () -> svc.search(SearchRequest.boundedFuzzy("t", "name", "k1", "lxe", 1, 100, 0.0)));
  }

  /** Deletion retrieval finds the pair that n-gram retrieval cannot, and states completeness. */
  @Test
  public void deletionServiceFindsShortEdits() throws Exception {
    MemoryTokenIndex index = new MemoryTokenIndex();
    EncryptedFuzzySearchService svc =
        service(
            index,
            List.of(
                new ProtectedExactStrategy(new ExactBlindIndexer()),
                new ProtectedDeletionStrategy(new ExactBlindIndexer(), 1, 128, 4096)),
            new SearchPolicy(
                Set.of("efs-exact", "efs-delete-r1"),
                Set.of(IndexLeakage.EQUALITY, IndexLeakage.FREQUENCY, IndexLeakage.TOKEN_OVERLAP)));
    svc.indexValue("t", "name", "r1", "k1", "lee");
    svc.indexValue("t", "name", "r2", "k1", "li");
    SearchOutcome outcome =
        svc.search(SearchRequest.boundedFuzzy("t", "name", "k1", "lxe", 1, 100, 0.0));
    assertEquals(outcome.matches().size(), 1);
    assertEquals(outcome.matches().get(0).value(), "lee");
    assertTrue(outcome.candidateRetrievalComplete());
  }

  /** Candidate cap is a rank limit: a true match can be cut and the outcome says so. */
  @Test
  public void candidateCapCutsTrueMatchesAndIsReported() throws Exception {
    MemoryTokenIndex index = new MemoryTokenIndex();
    EncryptedFuzzySearchService svc =
        service(
            index,
            List.of(
                new ProtectedExactStrategy(new ExactBlindIndexer()),
                new ProtectedNgramStrategy(2, new NgramBlindIndexer()),
                new ProtectedNgramStrategy(3, new NgramBlindIndexer())),
            SearchPolicy.productionDefault());
    // Decoys share more bigrams with the query than the true match, so they outrank it.
    svc.indexValue("t", "name", "r0000", "k1", "abcdefgh");
    for (int i = 1; i <= 20; i++) {
      svc.indexValue(
          "t", "name", String.format("r%04d", i), "k1", "abcdefg" + (char) ('i' + i % 7));
    }
    SearchOutcome capped =
        svc.search(SearchRequest.approximate("t", "name", "k1", "abcdefgx", 5, 0.0));
    assertTrue(capped.candidateLimitExceeded());
    assertFalse(capped.candidateRetrievalComplete());
  }
}
