package efs.research;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.EncryptedSearchDocument;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedToken;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.SearchCandidate;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.TokenIndexRepository;
import java.util.HashSet;
import java.util.List;

/**
 * Research variant of candidate retrieval with a minimum-overlap (count filter) threshold T =
 * |distinct query grams| - q*k. Returns no candidates and flags {@link #noGuarantee} when T &lt; 1,
 * because the bound gives no completeness there.
 */
public final class CountFilterTokenIndex implements TokenIndexRepository {
  private final MemoryTokenIndex delegate = new MemoryTokenIndex();
  private final int gramSize;
  private int editBudget = 1;
  private boolean noGuarantee;

  public CountFilterTokenIndex(int gramSize) {
    this.gramSize = gramSize;
  }

  public void setEditBudget(int k) {
    this.editBudget = k;
  }

  public boolean noGuarantee() {
    return noGuarantee;
  }

  @Override
  public void initializeSchema() {}

  @Override
  public void upsert(EncryptedSearchDocument document) {
    delegate.upsert(document);
  }

  @Override
  public List<SearchCandidate> findCandidates(
      String tenantId, String fieldId, String keyId, List<ProtectedToken> queryTokens, int limit) {
    int threshold = new HashSet<>(queryTokens).size() - gramSize * editBudget;
    noGuarantee = threshold < 1;
    if (noGuarantee) {
      return List.of();
    }
    return delegate
        .findCandidates(tenantId, fieldId, keyId, queryTokens, Integer.MAX_VALUE)
        .stream()
        .filter(c -> c.overlapCount() >= threshold)
        .limit(limit)
        .toList();
  }

  @Override
  public void delete(String tenantId, String fieldId, String recordId) {
    delegate.delete(tenantId, fieldId, recordId);
  }
}
