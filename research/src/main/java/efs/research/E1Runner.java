package efs.research;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.postgres.PostgresTokenIndexRepository;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.postgresql.ds.PGSimpleDataSource;

/** Runs one dataset/scale against selected systems and writes a JSON result file. */
public final class E1Runner {
  private static final int WARMUP = 30;

  record Group(String kind, int edits, int k, List<Workload.Query> queries) {}

  private E1Runner() {}

  /**
   * Pooled by default. The unpooled {@link PGSimpleDataSource} opens a new TCP connection for every
   * repository call, which dominates latency for sub-millisecond queries; set EFS_PG_UNPOOLED=1 to
   * reproduce that earlier configuration.
   */
  static javax.sql.DataSource pooled(PGSimpleDataSource plain) {
    if (System.getenv("EFS_PG_UNPOOLED") != null) {
      return plain;
    }
    com.zaxxer.hikari.HikariConfig config = new com.zaxxer.hikari.HikariConfig();
    config.setDataSource(plain);
    config.setMaximumPoolSize(Integer.parseInt(System.getenv().getOrDefault("EFS_PG_POOL", "16")));
    config.setMinimumIdle(config.getMaximumPoolSize());
    return new com.zaxxer.hikari.HikariDataSource(config);
  }

  static PGSimpleDataSource dataSource() {
    PGSimpleDataSource ds = new PGSimpleDataSource();
    ds.setUrl(
        System.getenv()
            .getOrDefault("EFS_TEST_JDBC_URL", "jdbc:postgresql://localhost:54329/efs_test"));
    ds.setUser(System.getenv().getOrDefault("EFS_TEST_DB_USER", "efs_test"));
    ds.setPassword(System.getenv().getOrDefault("EFS_TEST_DB_PASSWORD", "efs_test_only"));
    // Build-time only: avoids one fsync per indexed record; read latency is unaffected.
    ds.setOptions("-c synchronous_commit=off");
    return ds;
  }

  static SearchSystem create(String name, javax.sql.DataSource ds) {
    PostgresTokenIndexRepository pg = new PostgresTokenIndexRepository(ds);
    Runnable truncate =
        () -> {
          try (Connection c = ds.getConnection();
              Statement s = c.createStatement()) {
            pg.initializeSchema();
            s.execute("TRUNCATE efs_encrypted_records, efs_protected_tokens");
          } catch (SQLException failure) {
            throw new IllegalStateException(failure);
          }
        };
    java.util.function.Supplier<Long> pgSize =
        () -> {
          try (Connection c = ds.getConnection();
              Statement s = c.createStatement()) {
            s.execute("VACUUM ANALYZE efs_encrypted_records, efs_protected_tokens");
            try (ResultSet r =
                s.executeQuery(
                    "SELECT pg_total_relation_size('efs_encrypted_records')"
                        + " + pg_total_relation_size('efs_protected_tokens')")) {
              r.next();
              return r.getLong(1);
            }
          } catch (SQLException failure) {
            throw new IllegalStateException(failure);
          }
        };
    return switch (name) {
      case "decrypt-1t" -> new ScanSystems.DecryptScan(false);
      case "decrypt-par" -> new ScanSystems.DecryptScan(true);
      case "plain-scan" -> new ScanSystems.PlaintextScan();
      case "lucene-50" -> new LuceneSystem(50, LuceneSystem.Rewrite.DEFAULT_TOP_TERMS);
      case "lucene-1024" -> new LuceneSystem(1024, LuceneSystem.Rewrite.DEFAULT_TOP_TERMS);
      case "lucene-const" -> new LuceneSystem(50, LuceneSystem.Rewrite.CONSTANT_SCORE);
      case "ngram-pg" ->
          new EfsSystem("ngram-pg", EfsSystem.Kind.NGRAM_2_3, 0, 1000, pg, truncate, pgSize);
      case "ngram-mem" ->
          new EfsSystem(
              "ngram-mem",
              EfsSystem.Kind.NGRAM_2_3,
              0,
              1000,
              new MemoryTokenIndex(),
              () -> {},
              () -> -1L);
      case "cf2-mem" ->
          new EfsSystem(
              "cf2-mem",
              EfsSystem.Kind.NGRAM_2_COUNT_FILTER,
              0,
              1000,
              new CountFilterTokenIndex(2),
              () -> {},
              () -> -1L);
      case "del1-pg" ->
          new EfsSystem("del1-pg", EfsSystem.Kind.DELETION, 1, 1000, pg, truncate, pgSize);
      case "del1-mem" ->
          new EfsSystem(
              "del1-mem",
              EfsSystem.Kind.DELETION,
              1,
              1000,
              new MemoryTokenIndex(),
              () -> {},
              () -> -1L);
      case "del2-mem" ->
          new EfsSystem(
              "del2-mem",
              EfsSystem.Kind.DELETION,
              2,
              1000,
              new MemoryTokenIndex(),
              () -> {},
              () -> -1L);
      case "del2-pg" ->
          new EfsSystem("del2-pg", EfsSystem.Kind.DELETION, 2, 1000, pg, truncate, pgSize);
      default -> throw new IllegalArgumentException("unknown system " + name);
    };
  }

  static int maxK(String name) {
    return switch (name) {
      case "del1-pg", "del1-mem" -> 1;
      default -> 2;
    };
  }

  public static void run(String dataset, int n, long seed, int perGroup, List<String> systems)
      throws Exception {
    List<String> values =
        switch (dataset) {
          case "surnames" -> Workload.sampleDistinct(Names.surnames(), n, seed);
          case "given" -> Workload.sampleDistinct(Names.givenNames(), n, seed);
          case "fullnames" -> Workload.fullNames(Names.givenNames(), Names.surnames(), n, seed);
          default -> throw new IllegalArgumentException("unknown dataset " + dataset);
        };
    List<Group> groups = new ArrayList<>();
    groups.add(
        new Group("edit1", 1, 1, Workload.editedQueries(values, perGroup, 1, seed + 1, "edit1")));
    groups.add(
        new Group("edit2", 2, 2, Workload.editedQueries(values, perGroup, 2, seed + 2, "edit2")));
    groups.add(new Group("random", -1, 1, Workload.randomQueries(perGroup / 4, 4, 10, seed + 3)));

    // Oracle (brute force) once per query.
    Map<String, List<Set<Integer>>> oracle = new java.util.LinkedHashMap<>();
    for (Group g : groups) {
      List<Set<Integer>> sets = new ArrayList<>();
      for (Workload.Query q : g.queries()) {
        sets.add(Oracle.within(q.text(), values, g.k()));
      }
      oracle.put(g.kind(), sets);
    }

    javax.sql.DataSource ds = pooled(dataSource());
    List<String> systemJson = new ArrayList<>();
    for (String systemName : systems) {
      try (SearchSystem system = create(systemName, ds)) {
        long heapBefore = usedHeap();
        long b0 = System.nanoTime();
        system.build(values);
        double buildSeconds = (System.nanoTime() - b0) / 1e9;
        long heapRetained = usedHeap() - heapBefore;
        long footprint = system.footprintBytes();
        int[] caps = systemName.startsWith("ngram") ? new int[] {100, 1000} : new int[] {0};
        for (int cap : caps) {
          if (cap > 0) {
            ((EfsSystem) system).useCandidateLimit(cap);
          }
          // warmup
          for (int i = 0; i < WARMUP; i++) {
            system.query(groups.get(0).queries().get(i % perGroup).text(), 1);
          }
          List<String> groupJson = new ArrayList<>();
          for (Group g : groups) {
            if (g.k() > maxK(systemName)) {
              continue;
            }
            List<Double> latencies = new ArrayList<>();
            int queriesWithOracle = 0;
            int candidateMissQueries = 0;
            int finalMissQueries = 0;
            double candRecallSum = 0;
            double finalRecallSum = 0;
            long candidatesSum = 0;
            int limitExceeded = 0;
            int falsePositives = 0;
            int silentMiss = 0;
            int missNotCapFlagged = 0;
            List<Workload.Query> queries = g.queries();
            for (int i = 0; i < queries.size(); i++) {
              Workload.Query q = queries.get(i);
              long t0 = System.nanoTime();
              SearchSystem.QueryResult result = system.query(q.text(), g.k());
              latencies.add((System.nanoTime() - t0) / 1e6);
              Set<Integer> truth = oracle.get(g.kind()).get(i);
              candidatesSum += result.candidates().size();
              if (result.limitExceeded()) {
                limitExceeded++;
              }
              for (Integer m : result.matches()) {
                if (!truth.contains(m)) {
                  falsePositives++;
                }
              }
              if (!truth.isEmpty()) {
                queriesWithOracle++;
                long candHit = truth.stream().filter(result.candidates()::contains).count();
                long finalHit = truth.stream().filter(result.matches()::contains).count();
                candRecallSum += (double) candHit / truth.size();
                finalRecallSum += (double) finalHit / truth.size();
                if (candHit < truth.size()) {
                  candidateMissQueries++;
                }
                if (finalHit < truth.size()) {
                  finalMissQueries++;
                  if (result.completenessClaimed()) {
                    silentMiss++;
                  }
                  if (!result.limitExceeded()) {
                    missNotCapFlagged++;
                  }
                }
              }
            }
            latencies.sort(Double::compare);
            groupJson.add(
                Json.obj(
                    "kind",
                    Json.str(g.kind()),
                    "k",
                    Json.num(g.k()),
                    "queries",
                    Json.num(queries.size()),
                    "queriesWithTruth",
                    Json.num(queriesWithOracle),
                    "meanCandidateRecall",
                    Json.num(
                        queriesWithOracle == 0 ? Double.NaN : candRecallSum / queriesWithOracle),
                    "meanFinalRecall",
                    Json.num(
                        queriesWithOracle == 0 ? Double.NaN : finalRecallSum / queriesWithOracle),
                    "queriesWithCandidateMiss",
                    Json.num(candidateMissQueries),
                    "queriesWithFinalMiss",
                    Json.num(finalMissQueries),
                    "silentMissQueries",
                    Json.num(silentMiss),
                    "missQueriesNotCapFlagged",
                    Json.num(missNotCapFlagged),
                    "falsePositives",
                    Json.num(falsePositives),
                    "limitExceededQueries",
                    Json.num(limitExceeded),
                    "meanCandidates",
                    Json.num((double) candidatesSum / queries.size()),
                    "latencyMsP50",
                    Json.num(percentile(latencies, 0.50)),
                    "latencyMsP95",
                    Json.num(percentile(latencies, 0.95)),
                    "latencyMsP99",
                    Json.num(percentile(latencies, 0.99)),
                    "latencyMsMax",
                    Json.num(latencies.get(latencies.size() - 1))));
            System.out.printf(
                "%s n=%d %s k=%d: candRecall=%.4f finalRecall=%.4f finalMissQ=%d silentMiss=%d notCapFlagged=%d limitExc=%d meanCand=%.1f p50=%.2f p95=%.2f p99=%.2f ms%n",
                systemName,
                n,
                g.kind(),
                g.k(),
                queriesWithOracle == 0 ? Double.NaN : candRecallSum / queriesWithOracle,
                queriesWithOracle == 0 ? Double.NaN : finalRecallSum / queriesWithOracle,
                finalMissQueries,
                silentMiss,
                missNotCapFlagged,
                limitExceeded,
                (double) candidatesSum / queries.size(),
                percentile(latencies, 0.5),
                percentile(latencies, 0.95),
                percentile(latencies, 0.99));
          }
          String extras = "";
          if (cap == caps[0]) {
            extras = throughputAndUpdates(system, groups.get(0).queries(), n);
          }
          systemJson.add(
              Json.obj(
                  "system", Json.str(system.id()),
                  "placement", Json.str(system.placement()),
                  "buildSeconds", Json.num(buildSeconds),
                  "footprintBytes", Json.num(footprint),
                  "retainedHeapBytesAfterBuild", Json.num(heapRetained),
                  "throughputAndUpdates", extras.isEmpty() ? "null" : extras,
                  "groups", Json.arr(groupJson)));
        }
      }
    }
    String json =
        Json.obj(
            "experiment", Json.str("E1"),
            "dataset", Json.str(dataset),
            "records", Json.num(n),
            "seed", Json.num(seed),
            "queriesPerGroup", Json.num(perGroup),
            "environment", Json.map(Env.capture()),
            "systems", Json.arr(systemJson));
    Path out =
        Path.of("results", "E1-" + dataset + "-" + n + "-" + System.currentTimeMillis() + ".json");
    Files.createDirectories(out.getParent());
    Files.writeString(out, json + "\n");
    System.out.println("wrote " + out);
  }

  static long usedHeap() {
    for (int i = 0; i < 3; i++) {
      System.gc();
    }
    Runtime runtime = Runtime.getRuntime();
    return runtime.totalMemory() - runtime.freeMemory();
  }

  /**
   * Optional measurements enabled by environment: EFS_THROUGHPUT_SECONDS (concurrent client threads
   * issuing k=1 queries) and EFS_UPDATE_OPS (insert then remove of that many records, each timed
   * individually).
   */
  static String throughputAndUpdates(SearchSystem system, List<Workload.Query> queries, int n)
      throws Exception {
    int seconds = Integer.parseInt(System.getenv().getOrDefault("EFS_THROUGHPUT_SECONDS", "0"));
    int ops = Integer.parseInt(System.getenv().getOrDefault("EFS_UPDATE_OPS", "0"));
    List<String> parts = new ArrayList<>();
    if (seconds > 0) {
      int threads = Runtime.getRuntime().availableProcessors();
      java.util.concurrent.atomic.AtomicLong done = new java.util.concurrent.atomic.AtomicLong();
      long end = System.nanoTime() + seconds * 1_000_000_000L;
      List<Thread> pool = new ArrayList<>();
      java.util.concurrent.atomic.AtomicReference<Throwable> failure =
          new java.util.concurrent.atomic.AtomicReference<>();
      long start = System.nanoTime();
      for (int t = 0; t < threads; t++) {
        int offset = t;
        Thread thread =
            new Thread(
                () -> {
                  try {
                    for (int i = offset; System.nanoTime() < end; i++) {
                      system.query(queries.get(i % queries.size()).text(), 1);
                      done.incrementAndGet();
                    }
                  } catch (Throwable e) {
                    failure.set(e);
                  }
                });
        pool.add(thread);
        thread.start();
      }
      for (Thread thread : pool) {
        thread.join();
      }
      double elapsed = (System.nanoTime() - start) / 1e9;
      if (failure.get() != null) {
        throw new IllegalStateException(failure.get());
      }
      parts.add("\"concurrentClientThreads\":" + threads);
      parts.add("\"queriesPerSecondK1\":" + Json.num(done.get() / elapsed));
    }
    if (ops > 0) {
      List<Double> insert = new ArrayList<>();
      List<Double> remove = new ArrayList<>();
      for (int i = 0; i < ops; i++) {
        long t0 = System.nanoTime();
        system.insert(n + i, "zq" + i + " updatecost");
        insert.add((System.nanoTime() - t0) / 1e6);
      }
      for (int i = 0; i < ops; i++) {
        long t0 = System.nanoTime();
        system.remove(n + i, "zq" + i + " updatecost");
        remove.add((System.nanoTime() - t0) / 1e6);
      }
      insert.sort(Double::compare);
      remove.sort(Double::compare);
      parts.add("\"updateOps\":" + ops);
      parts.add("\"insertMsP50\":" + Json.num(percentile(insert, 0.5)));
      parts.add("\"insertMsP95\":" + Json.num(percentile(insert, 0.95)));
      parts.add("\"removeMsP50\":" + Json.num(percentile(remove, 0.5)));
      parts.add("\"removeMsP95\":" + Json.num(percentile(remove, 0.95)));
    }
    return parts.isEmpty() ? "" : "{" + String.join(",", parts) + "}";
  }

  static double percentile(List<Double> sorted, double p) {
    int index = (int) Math.min(sorted.size() - 1, Math.ceil(p * sorted.size()) - 1);
    return sorted.get(Math.max(0, index));
  }

  static List<String> split(String csv) {
    return Arrays.asList(csv.split(","));
  }

  static void unused() throws IOException {}
}
