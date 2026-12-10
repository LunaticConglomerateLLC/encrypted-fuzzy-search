package efs.research;

import java.util.List;
import java.util.Set;

/** A retrieval system under test; record ids are indexes into the build list. */
public interface SearchSystem extends java.io.Closeable {
  /**
   * Retrieval result. {@code candidates} is what verification saw; {@code matches} the final set.
   * {@code limitExceeded} is true when the system reported that retrieval was cut or gave no
   * guarantee. {@code completenessClaimed} is true when the result is presented without any
   * incompleteness signal, so a missing true match would be a silent false negative.
   */
  record QueryResult(
      Set<Integer> candidates,
      Set<Integer> matches,
      boolean limitExceeded,
      boolean completenessClaimed,
      int verified) {}

  String id();

  void build(List<String> values) throws Exception;

  QueryResult query(String text, int k) throws Exception;

  /** What the query path touches: ciphertext, plaintext heap index, or keyed-token heap index. */
  default String placement() {
    return "unspecified";
  }

  /** Adds one record after build; used to measure update cost. */
  default void insert(int id, String value) throws Exception {
    throw new UnsupportedOperationException("insert");
  }

  /** Removes a record added with {@link #insert}. */
  default void remove(int id, String value) throws Exception {
    throw new UnsupportedOperationException("remove");
  }

  /** Index plus ciphertext footprint in bytes, or -1 when not measured. */
  default long footprintBytes() throws Exception {
    return -1;
  }

  @Override
  default void close() throws java.io.IOException {}
}
