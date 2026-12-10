package efs.research;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/** Captures the execution environment for result files. */
public final class Env {
  private Env() {}

  public static Map<String, String> capture() {
    Map<String, String> env = new LinkedHashMap<>();
    env.put("os", System.getProperty("os.name") + " " + System.getProperty("os.version"));
    env.put("arch", System.getProperty("os.arch"));
    env.put("jvm", System.getProperty("java.vm.name") + " " + System.getProperty("java.version"));
    env.put("java.vendor", System.getProperty("java.vendor"));
    env.put("availableProcessors", String.valueOf(Runtime.getRuntime().availableProcessors()));
    env.put("maxHeapMiB", String.valueOf(Runtime.getRuntime().maxMemory() >> 20));
    env.put("cpu", sh("sysctl -n machdep.cpu.brand_string"));
    env.put("physicalMemoryBytes", sh("sysctl -n hw.memsize"));
    env.put("macos", sh("sw_vers -productVersion"));
    env.put("docker", sh("docker --version"));
    env.put("postgresImage", sh("grep -m1 'image:' ../compose.test.yaml"));
    String container =
        System.getenv().getOrDefault("EFS_PG_CONTAINER", "encrypted-fuzzy-search-test-postgres-1");
    env.put(
        "postgresSettings",
        sh(
            "docker exec "
                + container
                + " psql -U efs_test -d efs_test -Atc \"select 'shared_buffers='||current_setting('shared_buffers')"
                + "||' effective_cache_size='||current_setting('effective_cache_size')"
                + "||' max_connections='||current_setting('max_connections')\""));
    env.put(
        "postgresDockerResources",
        sh("docker info --format 'cpus={{.NCPU}} memBytes={{.MemTotal}}'"));
    env.put(
        "postgresClient", System.getenv("EFS_PG_UNPOOLED") != null ? "unpooled" : "HikariCP pool");
    env.put("gitCommit", sh("git rev-parse HEAD"));
    env.put("gitDirty", sh("git status --porcelain | wc -l"));
    return env;
  }

  static String sh(String command) {
    try {
      Process process = new ProcessBuilder("sh", "-c", command).redirectErrorStream(true).start();
      try (BufferedReader reader =
          new BufferedReader(
              new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
        String line = reader.readLine();
        process.waitFor();
        return line == null ? "" : line.trim();
      }
    } catch (Exception failure) {
      return "unavailable: " + failure.getClass().getSimpleName();
    }
  }
}
