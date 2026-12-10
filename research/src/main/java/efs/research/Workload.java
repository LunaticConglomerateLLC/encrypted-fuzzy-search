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
