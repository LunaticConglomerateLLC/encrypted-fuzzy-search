package efs.research;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/** Minimal JSON emitter for result files. */
final class Json {
  private Json() {}

  static String str(String s) {
    return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
  }

  static String num(double d) {
    return Double.isNaN(d) ? "null" : Double.toString(d);
  }

  static String num(long l) {
    return Long.toString(l);
  }

  static String arr(List<String> items) {
    return "[" + String.join(",", items) + "]";
  }

  static String map(Map<String, String> m) {
    return "{"
        + m.entrySet().stream()
            .map(e -> str(e.getKey()) + ":" + str(e.getValue()))
            .collect(Collectors.joining(","))
        + "}";
  }

  static String obj(String... kv) {
    StringBuilder b = new StringBuilder("{");
    for (int i = 0; i < kv.length; i += 2) {
      if (i > 0) {
        b.append(',');
      }
      b.append(str(kv[i])).append(':').append(kv[i + 1]);
    }
    return b.append('}').toString();
  }
}
