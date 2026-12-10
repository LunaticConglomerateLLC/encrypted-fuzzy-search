package efs.research;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.CodePointLevenshteinScorer;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

/** Brute-force Levenshtein reference over plaintext values using the shipped scorer. */
public final class Oracle {
  private static final CodePointLevenshteinScorer SCORER = new CodePointLevenshteinScorer();

  private Oracle() {}

  public static Set<Integer> within(String query, List<String> values, int k) {
    Set<Integer> result = new TreeSet<>();
    for (int i = 0; i < values.size(); i++) {
      if (SCORER.distance(query, values.get(i)) <= k) {
        result.add(i);
      }
    }
    return result;
  }
}
