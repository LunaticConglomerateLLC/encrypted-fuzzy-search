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
    return new TreeSet<>(
        java.util.stream.IntStream.range(0, values.size())
            .parallel()
            .filter(i -> SCORER.distance(query, values.get(i)) <= k)
            .boxed()
            .toList());
  }
}
