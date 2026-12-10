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
    try (IndexWriter writer = new IndexWriter(directory, new IndexWriterConfig())) {
      for (int i = 0; i < values.size(); i++) {
        Document doc = new Document();
        doc.add(new StringField("name", values.get(i), Field.Store.NO));
        doc.add(new StoredField("id", i));
        writer.addDocument(doc);
      }
    }
    reader = DirectoryReader.open(directory);
    searcher = new IndexSearcher(reader);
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
    TopDocs top = searcher.search(query, values.size());
    StoredFields stored = reader.storedFields();
    Set<Integer> candidates = new TreeSet<>();
    Set<Integer> matches = new TreeSet<>();
    for (ScoreDoc hit : top.scoreDocs) {
      int id = stored.document(hit.doc).getField("id").numericValue().intValue();
      candidates.add(id);
      if (SCORER.distance(text, values.get(id)) <= k) {
        matches.add(id);
      }
    }
    return new QueryResult(candidates, matches, false, candidates.size());
  }

  @Override
  public void close() throws IOException {
    if (reader != null) {
      reader.close();
    }
    if (directory != null) {
      directory.close();
    }
  }
}
