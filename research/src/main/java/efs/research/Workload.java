package efs.research;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.SplittableRandom;

/** Deterministic record and query generation. */
public final class Workload {
  public record Query(String text, int sourceIndex, int appliedEdits, String kind) {}

  private static final String ALPHABET = "abcdefghijklmnopqrstuvwxyz";

  private Workload() {}

  /** Uniform sample of distinct values, shuffled deterministically. */
  public static List<String> sampleDistinct(List<Names.Entry> names, int n, long seed) {
    List<String> all = new ArrayList<>(names.stream().map(Names.Entry::name).toList());
    Collections.shuffle(all, new java.util.Random(seed));
    return List.copyOf(all.subList(0, Math.min(n, all.size())));
  }

  /**
   * Synthetic full names "given surname": given and surname drawn independently, weighted by
   * observed frequency, until {@code n} distinct values exist. The independence is an explicit
   * simplification; the real joint distribution is unknown to this study.
   */
  public static List<String> fullNames(
      List<Names.Entry> given, List<Names.Entry> surnames, int n, long seed) {
    long[] givenCumulative = cumulative(given);
    long[] surnameCumulative = cumulative(surnames);
    SplittableRandom random = new SplittableRandom(seed);
    java.util.LinkedHashSet<String> distinct = new java.util.LinkedHashSet<>();
    long attempts = 0;
    while (distinct.size() < n) {
      if (++attempts > 200L * n) {
        throw new IllegalStateException("cannot draw " + n + " distinct full names");
      }
      String first = given.get(draw(givenCumulative, random)).name();
      String last = surnames.get(draw(surnameCumulative, random)).name();
      distinct.add(first + " " + last);
    }
    List<String> all = new ArrayList<>(distinct);
    Collections.shuffle(all, new java.util.Random(seed + 7));
    return List.copyOf(all);
  }

  private static long[] cumulative(List<Names.Entry> entries) {
    long[] cumulative = new long[entries.size()];
    long total = 0;
    for (int i = 0; i < cumulative.length; i++) {
      total += Math.max(1, entries.get(i).count());
      cumulative[i] = total;
    }
    return cumulative;
  }

  private static int draw(long[] cumulative, SplittableRandom random) {
    long target = random.nextLong(cumulative[cumulative.length - 1]);
    int index = java.util.Arrays.binarySearch(cumulative, target);
    return index >= 0 ? index + 1 : -index - 1;
  }

  /** Queries derived from stored values by exactly {@code edits} random Levenshtein edits. */
  public static List<Query> editedQueries(
      List<String> values, int count, int edits, long seed, String kind) {
    SplittableRandom random = new SplittableRandom(seed);
    List<Query> queries = new ArrayList<>(count);
    for (int i = 0; i < count; i++) {
      int source = random.nextInt(values.size());
      String text = values.get(source);
      for (int e = 0; e < edits; e++) {
        text = applyEdit(text, random);
      }
      queries.add(new Query(text, source, edits, kind));
    }
    return queries;
  }

  /** Queries that are random lowercase strings (expected to have few or no true matches). */
  public static List<Query> randomQueries(int count, int minLength, int maxLength, long seed) {
    SplittableRandom random = new SplittableRandom(seed);
    List<Query> queries = new ArrayList<>(count);
    for (int i = 0; i < count; i++) {
      int length = minLength + random.nextInt(maxLength - minLength + 1);
      StringBuilder text = new StringBuilder();
      for (int j = 0; j < length; j++) {
        text.append(ALPHABET.charAt(random.nextInt(ALPHABET.length())));
      }
      queries.add(new Query(text.toString(), -1, -1, "random"));
    }
    return queries;
  }

  static String applyEdit(String text, SplittableRandom random) {
    int type = text.length() <= 1 ? random.nextInt(2) + 1 : random.nextInt(3);
    StringBuilder builder = new StringBuilder(text);
    switch (type) {
      case 0 -> builder.deleteCharAt(random.nextInt(builder.length()));
      case 1 -> builder.insert(random.nextInt(builder.length() + 1), randomChar(random));
      default -> {
        int position = random.nextInt(builder.length());
        char replacement;
        do {
          replacement = randomChar(random);
        } while (replacement == builder.charAt(position));
        builder.setCharAt(position, replacement);
      }
    }
    return builder.toString();
  }

  private static char randomChar(SplittableRandom random) {
    return ALPHABET.charAt(random.nextInt(ALPHABET.length()));
  }
}
