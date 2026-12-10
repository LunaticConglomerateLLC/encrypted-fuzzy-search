package efs.research;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.AuthenticatedFieldCipher;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.CodePointLevenshteinScorer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentSkipListSet;
import java.util.stream.IntStream;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

/** Scan baselines: decrypt every record per query, or scan plaintext held in the heap. */
public final class ScanSystems {
  private static final CodePointLevenshteinScorer SCORER = new CodePointLevenshteinScorer();

  private ScanSystems() {}

  /** Decrypts every AES-256-GCM record for each query, then verifies with the shipped scorer. */
  public static final class DecryptScan implements SearchSystem {
    private final boolean parallel;
    private final AuthenticatedFieldCipher cipher = new AuthenticatedFieldCipher();
    private SecretKey key;
    private byte[][] ciphertexts;
    private byte[][] aad;
    private int count;

    public DecryptScan(boolean parallel) {
      this.parallel = parallel;
    }

    @Override
    public String id() {
      return parallel ? "decrypt-scan-parallel" : "decrypt-scan-1thread";
    }

    @Override
    public void build(List<String> values) throws Exception {
      byte[] raw = new byte[32];
      new SecureRandom().nextBytes(raw);
      key = new SecretKeySpec(raw, "AES");
      ciphertexts = new byte[values.size() + 4096][];
      aad = new byte[values.size() + 4096][];
      count = values.size();
      for (int i = 0; i < values.size(); i++) {
        aad[i] = ("r" + i).getBytes(StandardCharsets.UTF_8);
        ciphertexts[i] =
            cipher.encrypt(key, values.get(i).getBytes(StandardCharsets.UTF_8), aad[i]);
      }
    }

    @Override
    public String placement() {
      return "ciphertext-per-query(decrypts every record on every query)";
    }

    @Override
    public void insert(int id, String value) throws Exception {
      aad[id] = ("r" + id).getBytes(StandardCharsets.UTF_8);
      ciphertexts[id] = cipher.encrypt(key, value.getBytes(StandardCharsets.UTF_8), aad[id]);
      count = Math.max(count, id + 1);
    }

    @Override
    public void remove(int id, String value) {
      ciphertexts[id] = null;
    }

    @Override
    public QueryResult query(String text, int k) {
      IntStream stream = IntStream.range(0, count);
      if (parallel) {
        stream = stream.parallel();
      }
      Set<Integer> matches = new ConcurrentSkipListSet<>();
      stream.forEach(
          i -> {
            if (ciphertexts[i] == null) {
              return;
            }
            try {
              String value =
                  new String(cipher.decrypt(key, ciphertexts[i], aad[i]), StandardCharsets.UTF_8);
              if (SCORER.distance(text, value) <= k) {
                matches.add(i);
              }
            } catch (java.security.GeneralSecurityException failure) {
              throw new IllegalStateException(failure);
            }
          });
      return new QueryResult(matches, matches, false, true, count);
    }

    @Override
    public long footprintBytes() {
      long total = 0;
      for (int i = 0; i < count; i++) {
        if (ciphertexts[i] != null) {
          total += ciphertexts[i].length;
        }
      }
      return total;
    }
  }

  /** Control: plaintext in heap, brute-force verified. Lower bound for scan cost, no protection. */
  public static final class PlaintextScan implements SearchSystem {
    private List<String> values;

    @Override
    public String id() {
      return "plaintext-scan-1thread";
    }

    @Override
    public void build(List<String> values) {
      this.values = values;
    }

    @Override
    public QueryResult query(String text, int k) {
      Set<Integer> matches = new TreeSet<>();
      for (int i = 0; i < values.size(); i++) {
        if (SCORER.distance(text, values.get(i)) <= k) {
          matches.add(i);
        }
      }
      return new QueryResult(matches, matches, false, true, values.size());
    }
  }
}
