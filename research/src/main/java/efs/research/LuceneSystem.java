package efs.research;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.CodePointLevenshteinScorer;
import java.io.IOException;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import org.apache.lucene.document.Document;
import org.apache.lucene.document.Field;
import org.apache.lucene.document.StoredField;
import org.apache.lucene.document.StringField;
import org.apache.lucene.index.DirectoryReader;
import org.apache.lucene.index.IndexWriter;
import org.apache.lucene.index.IndexWriterConfig;
import org.apache.lucene.index.StoredFields;
import org.apache.lucene.index.Term;
import org.apache.lucene.search.FuzzyQuery;
import org.apache.lucene.search.IndexSearcher;
import org.apache.lucene.search.MultiTermQuery;
import org.apache.lucene.search.ScoreDoc;
import org.apache.lucene.search.TopDocs;
import org.apache.lucene.store.ByteBuffersDirectory;

/** In-process Lucene FuzzyQuery over plaintext terms (heap-resident), Levenshtein mode. */
public final class LuceneSystem implements SearchSystem {
  private static final CodePointLevenshteinScorer SCORER = new CodePointLevenshteinScorer();

  public enum Rewrite {
    DEFAULT_TOP_TERMS,
    CONSTANT_SCORE
  }

  private final int maxExpansions;
  private final Rewrite rewrite;
  private ByteBuffersDirectory directory;
  private DirectoryReader reader;
  private IndexSearcher searcher;
  private List<String> values;
  private IndexWriter writer;
  private final java.util.Map<Integer, String> extra = new java.util.HashMap<>();

  public LuceneSystem(int maxExpansions, Rewrite rewrite) {
    this.maxExpansions = maxExpansions;
    this.rewrite = rewrite;
  }

  @Override
  public String id() {
    return "lucene-fuzzy-lev-maxExp" + maxExpansions + "-" + rewrite.name().toLowerCase();
  }

  @Override
  public void build(List<String> values) throws IOException {
    this.values = values;
    directory = new ByteBuffersDirectory();
    writer = new IndexWriter(directory, new IndexWriterConfig());
    for (int i = 0; i < values.size(); i++) {
      writer.addDocument(document(i, values.get(i)));
    }
    writer.commit();
    reader = DirectoryReader.open(writer);
    searcher = new IndexSearcher(reader);
  }

  private static Document document(int id, String value) {
    Document doc = new Document();
    doc.add(new StringField("name", value, Field.Store.NO));
    doc.add(new StoredField("id", id));
    return doc;
  }

  @Override
  public String placement() {
    return "plaintext-heap-index(in-process, no confidentiality at rest in memory)";
  }

  /** Add plus near-real-time reader refresh, so the record is searchable when this returns. */
  @Override
  public void insert(int id, String value) throws IOException {
    extra.put(id, value);
    writer.addDocument(document(id, value));
    refresh();
  }

  @Override
  public void remove(int id, String value) throws IOException {
    extra.remove(id);
    writer.deleteDocuments(new Term("name", value));
    refresh();
  }

  private void refresh() throws IOException {
    DirectoryReader fresh = DirectoryReader.openIfChanged(reader, writer);
    if (fresh != null) {
      reader.close();
      reader = fresh;
      searcher = new IndexSearcher(reader);
    }
  }

  private String valueOf(int id) {
    return id < values.size() ? values.get(id) : extra.get(id);
  }

  @Override
  public QueryResult query(String text, int k) throws IOException {
    int maxEdits = Math.min(k, 2);
    FuzzyQuery query =
        rewrite == Rewrite.CONSTANT_SCORE
            ? new FuzzyQuery(
                new Term("name", text),
                maxEdits,
                0,
                maxExpansions,
                false,
                MultiTermQuery.CONSTANT_SCORE_REWRITE)
            : new FuzzyQuery(new Term("name", text), maxEdits, 0, maxExpansions, false);
    TopDocs top = searcher.search(query, Math.max(1, reader.maxDoc()));
    StoredFields stored = reader.storedFields();
    Set<Integer> candidates = new TreeSet<>();
    Set<Integer> matches = new TreeSet<>();
    for (ScoreDoc hit : top.scoreDocs) {
      int id = stored.document(hit.doc).getField("id").numericValue().intValue();
      candidates.add(id);
      if (SCORER.distance(text, valueOf(id)) <= k) {
        matches.add(id);
      }
    }
    return new QueryResult(candidates, matches, false, true, candidates.size());
  }

  @Override
  public void close() throws IOException {
    if (reader != null) {
      reader.close();
    }
    if (writer != null) {
      writer.close();
    }
    if (directory != null) {
      directory.close();
    }
  }
}
