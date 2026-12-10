package efs.research;

import java.util.List;
import java.util.Set;

/** A retrieval system under test; record ids are indexes into the build list. */
public interface SearchSystem extends java.io.Closeable {
  /**
   * Retrieval result. {@code candidates} is what verification saw; {@code matches} the final set.
   */
  record QueryResult(
      Set<Integer> candidates, Set<Integer> matches, boolean limitExceeded, int verified) {}

  String id();

  void build(List<String> values) throws Exception;

  QueryResult query(String text, int k) throws Exception;

  /** Index plus ciphertext footprint in bytes, or -1 when not measured. */
  default long footprintBytes() throws Exception {
    return -1;
  }

  @Override
  default void close() throws java.io.IOException {}
}
