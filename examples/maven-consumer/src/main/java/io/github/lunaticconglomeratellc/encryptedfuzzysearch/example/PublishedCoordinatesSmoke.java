package io.github.lunaticconglomeratellc.encryptedfuzzysearch.example;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.AuthenticatedFieldCipher;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ExactBlindIndexer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.MasterKeyProvider;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.NgramBlindIndexer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ScopedKeyDeriver;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.language.CanonicalTextNormalizer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.postgres.PostgresTokenIndexRepository;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.EncryptedFuzzySearchService;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedExactStrategy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedNgramStrategy;
import java.util.List;
import javax.crypto.SecretKey;
import javax.sql.DataSource;

/** Compile-time smoke test for consuming the PostgreSQL adapter from Maven coordinates. */
public final class PublishedCoordinatesSmoke {
  private PublishedCoordinatesSmoke() {}

  public static EncryptedFuzzySearchService create(DataSource dataSource, SecretKey rootKey) {
    MasterKeyProvider masterKeys = keyId -> rootKey;
    return new EncryptedFuzzySearchService(
        new ScopedKeyDeriver(masterKeys),
        new AuthenticatedFieldCipher(),
        new CanonicalTextNormalizer(),
        List.of(
            new ProtectedExactStrategy(new ExactBlindIndexer()),
            new ProtectedNgramStrategy(2, new NgramBlindIndexer()),
            new ProtectedNgramStrategy(3, new NgramBlindIndexer())),
        new PostgresTokenIndexRepository(dataSource));
  }
}
