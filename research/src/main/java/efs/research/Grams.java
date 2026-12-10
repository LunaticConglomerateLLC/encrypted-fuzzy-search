package efs.research;

import java.util.LinkedHashSet;
import java.util.Set;

/** Plaintext model of the shipped n-gram token identity (validated against real tokens in E2). */
public final class Grams {
  private Grams() {}

  /** Distinct gram identities; strings shorter than q produce one partial gram. */
  public static Set<String> of(String text, int q) {
    int[] cps = text.codePoints().toArray();
    Set<String> grams = new LinkedHashSet<>();
    if (cps.length == 0) {
      return grams;
    }
    if (cps.length < q) {
      grams.add(q + ":" + text);
      return grams;
    }
    for (int start = 0; start <= cps.length - q; start++) {
      grams.add(q + ":" + new String(cps, start, q));
    }
    return grams;
  }

  /** Union over the production n-gram strategies (bigrams and trigrams). */
  public static Set<String> production(String text) {
    Set<String> all = new LinkedHashSet<>(of(text, 2));
    all.addAll(of(text, 3));
    return all;
  }

  public static boolean sharesAny(Set<String> a, Set<String> b) {
    Set<String> small = a.size() <= b.size() ? a : b;
    Set<String> large = small == a ? b : a;
    for (String g : small) {
      if (large.contains(g)) {
        return true;
      }
    }
    return false;
  }

  public static int sharedCount(Set<String> a, Set<String> b) {
    int n = 0;
    for (String g : a) {
      if (b.contains(g)) {
        n++;
      }
    }
    return n;
  }
}
