package efs.research;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Stream;

/** Loads public name lists from research/data/raw; values are case-folded by this workspace. */
public final class Names {
  public record Entry(String name, long count) {}

  private Names() {}

  public static Path dataDir() {
    return Path.of(System.getProperty("efs.research.data", "data")).toAbsolutePath();
  }

  public static List<Entry> surnames() throws IOException {
    Path csv = dataDir().resolve("raw/Names_2010Census.csv");
    List<Entry> entries = new ArrayList<>();
    try (Stream<String> lines = Files.lines(csv)) {
      lines
          .skip(1)
          .forEach(
              line -> {
                String[] parts = line.split(",", -1);
                try {
                  long count = Long.parseLong(parts[2]);
                  entries.add(new Entry(parts[0].toLowerCase(Locale.ROOT), count));
                } catch (NumberFormatException suppressed) {
                  // Census suppresses small counts as "(S)"; those rows are skipped.
                }
              });
    }
    return sorted(entries);
  }

  public static List<Entry> givenNames() throws IOException {
    Map<String, Long> totals = new HashMap<>();
    try (Stream<Path> files = Files.list(dataDir().resolve("raw"))) {
      for (Path file : files.filter(p -> p.getFileName().toString().startsWith("yob")).toList()) {
        for (String line : Files.readAllLines(file)) {
          String[] parts = line.split(",");
          totals.merge(parts[0].toLowerCase(Locale.ROOT), Long.parseLong(parts[2]), Long::sum);
        }
      }
    }
    List<Entry> entries = new ArrayList<>();
    totals.forEach((name, count) -> entries.add(new Entry(name, count)));
    return sorted(entries);
  }

  private static List<Entry> sorted(List<Entry> entries) {
    entries.sort(Comparator.comparingLong(Entry::count).reversed().thenComparing(Entry::name));
    return entries;
  }
}
