package efs.research;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;

/**
 * For real names, enumerates every single-edit query (over a-z) of a stored value and counts those
 * that share no bigram/trigram token with it, i.e. cannot be retrieved by ANY_SHARED_TOKEN even
 * with an unlimited candidate cap.
 */
public final class E2Population {
  private static final String ALPHABET = "abcdefghijklmnopqrstuvwxyz";

  private E2Population() {}

  public static void run(String dataset, long seed) throws Exception {
    List<Names.Entry> names = dataset.equals("surnames") ? Names.surnames() : Names.givenNames();
    List<Names.Entry> sample = new ArrayList<>();
    List<Names.Entry> longNames = new ArrayList<>();
    for (Names.Entry e : names) {
      if (e.name().length() <= 4) {
        sample.add(e);
      } else {
        longNames.add(e);
      }
    }
    java.util.Collections.shuffle(longNames, new Random(seed));
    sample.addAll(longNames.subList(0, Math.min(30_000, longNames.size())));

    TreeMap<Integer, long[]> buckets = new TreeMap<>();
    TreeMap<Integer, Long> population = new TreeMap<>();
    for (Names.Entry e : names) {
      population.merge(bucket(e.name().length()), 1L, Long::sum);
    }
    for (Names.Entry e : sample) {
      String s = e.name();
      Set<String> grams = Grams.production(s);
      Set<String> variants = oneEditVariants(s);
      long invisible = 0;
      for (String v : variants) {
        if (!Grams.sharesAny(grams, Grams.production(v))) {
          invisible++;
        }
      }
      long[] b = buckets.computeIfAbsent(bucket(s.length()), k -> new long[4]);
      b[0]++;
      b[1] += variants.size();
      b[2] += invisible;
      if (invisible > 0) {
        b[3]++;
      }
    }
    StringBuilder md = new StringBuilder();
    md.append(
        "| length | distinct names in list | names analysed | single-edit queries | queries sharing no bigram/trigram token | share | names with at least one such query |\n");
    md.append("|---|---|---|---|---|---|---|\n");
    double stratified = 0;
    long totalPopulation = population.values().stream().mapToLong(Long::longValue).sum();
    for (var entry : buckets.entrySet()) {
      long[] b = entry.getValue();
      double share = (double) b[2] / b[1];
      stratified += share * population.get(entry.getKey()) / totalPopulation;
      md.append(
          String.format(
              "| %s | %d | %d | %d | %d | %.2f%% | %.2f%% |%n",
              label(entry.getKey()),
              population.get(entry.getKey()),
              b[0],
              b[1],
              b[2],
              100 * share,
              100.0 * b[3] / b[0]));
    }
    md.append(
        String.format(
            "%nStratified over distinct names: %.2f%% of single-edit queries invisible.%n",
            100 * stratified));
    Path out = Path.of("results", "E2-population-" + dataset + ".md");
    Files.createDirectories(out.getParent());
    Files.writeString(out, md.toString());
    System.out.println(md);
  }

  static int bucket(int length) {
    return Math.min(length, 10);
  }

  static String label(int bucket) {
    return bucket >= 10 ? "10+" : Integer.toString(bucket);
  }

  static Set<String> oneEditVariants(String s) {
    Set<String> variants = new HashSet<>();
    for (int i = 0; i < s.length(); i++) {
      String deleted = s.substring(0, i) + s.substring(i + 1);
      if (!deleted.isEmpty()) {
        variants.add(deleted);
      }
      for (char c : ALPHABET.toCharArray()) {
        if (c != s.charAt(i)) {
          variants.add(s.substring(0, i) + c + s.substring(i + 1));
        }
      }
    }
    for (int i = 0; i <= s.length(); i++) {
      for (char c : ALPHABET.toCharArray()) {
        variants.add(s.substring(0, i) + c + s.substring(i));
      }
    }
    variants.remove(s);
    return variants;
  }
}
