package efs.research;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.EncryptedSearchDocument;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedToken;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchCandidate;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.TokenIndexRepository;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * In-memory repository mirroring the PostgreSQL ANY_SHARED_TOKEN semantics: candidates are ranked
 * by the number of distinct shared tokens (descending) then record id, and the limit is a rank
 * limit.
 */
public final class MemoryTokenIndex implements TokenIndexRepository {
  private record Scope(String tenantId, String fieldId, String keyId) {}

  private final Map<Scope, Map<ProtectedToken, List<String>>> postings = new HashMap<>();
  private final Map<String, EncryptedSearchDocument> documents = new HashMap<>();

  @Override
  public void initializeSchema() {}

  @Override
  public void upsert(EncryptedSearchDocument document) {
    delete(document.tenantId(), document.fieldId(), document.recordId());
    documents.put(docKey(document.tenantId(), document.fieldId(), document.recordId()), document);
    Scope scope = new Scope(document.tenantId(), document.fieldId(), document.keyId());
    Map<ProtectedToken, List<String>> index = postings.computeIfAbsent(scope, s -> new HashMap<>());
    for (ProtectedToken token : document.protectedTokens()) {
      index.computeIfAbsent(token, t -> new ArrayList<>()).add(document.recordId());
    }
  }

  @Override
  public List<SearchCandidate> findCandidates(
      String tenantId, String fieldId, String keyId, List<ProtectedToken> queryTokens, int limit) {
    Map<ProtectedToken, List<String>> index = postings.get(new Scope(tenantId, fieldId, keyId));
    if (index == null) {
      return List.of();
    }
    Map<String, Integer> overlap = new HashMap<>();
    for (ProtectedToken token : new HashSet<>(queryTokens)) {
      for (String recordId : index.getOrDefault(token, List.of())) {
        overlap.merge(recordId, 1, Integer::sum);
      }
    }
    return overlap.entrySet().stream()
        .sorted(
            Map.Entry.<String, Integer>comparingByValue()
                .reversed()
                .thenComparing(Map.Entry.comparingByKey(Comparator.naturalOrder())))
        .limit(limit)
        .map(
            e -> {
              EncryptedSearchDocument d = documents.get(docKey(tenantId, fieldId, e.getKey()));
              return new SearchCandidate(
                  d.recordId(), d.keyId(), d.transformVersion(), d.ciphertext(), e.getValue());
            })
        .toList();
  }

  @Override
  public void delete(String tenantId, String fieldId, String recordId) {
    EncryptedSearchDocument old = documents.remove(docKey(tenantId, fieldId, recordId));
    if (old == null) {
      return;
    }
    Map<ProtectedToken, List<String>> index =
        postings.get(new Scope(tenantId, fieldId, old.keyId()));
    Set<ProtectedToken> tokens = new HashSet<>(old.protectedTokens());
    for (ProtectedToken token : tokens) {
      List<String> ids = index.get(token);
      if (ids != null) {
        ids.remove(recordId);
      }
    }
  }

  private static String docKey(String tenantId, String fieldId, String recordId) {
    return tenantId + "\u0000" + fieldId + "\u0000" + recordId;
  }
}
