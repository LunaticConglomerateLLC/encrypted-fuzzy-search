package io.github.lunaticconglomeratellc.encryptedfuzzysearch.example;

import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.AuthenticatedFieldCipher;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ExactBlindIndexer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.MasterKeyProvider;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.NgramBlindIndexer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.crypto.ScopedKeyDeriver;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.language.CanonicalTextNormalizer;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.language.Icu4jTransliterationProvider;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.language.KuromojiJapaneseVariantProvider;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.postgres.PostgresTokenIndexRepository;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.EncryptedFuzzySearchService;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedExactStrategy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.search.ProtectedNgramStrategy;
import io.github.lunaticconglomeratellc.encryptedfuzzysearch.spring.EfsAutoConfiguration;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.List;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import javax.sql.DataSource;

/** Runnable POM-only consumer smoke; no database connection or production keys are used. */
public final class PublishedCoordinatesSmoke {
  private PublishedCoordinatesSmoke() {}

  public static void main(String[] args) throws Exception {
    byte[] keyBytes = new byte[32];
    new SecureRandom().nextBytes(keyBytes);
    SecretKey rootKey = new SecretKeySpec(keyBytes, "HmacSHA256");
    AuthenticatedFieldCipher cipher = new AuthenticatedFieldCipher();
    SecretKey aesKey = new SecretKeySpec(keyBytes, "AES");
    byte[] plaintext = "synthetic consumer fixture".getBytes(StandardCharsets.UTF_8);
    byte[] context = "consumer-smoke".getBytes(StandardCharsets.UTF_8);
    if (!Arrays.equals(
        plaintext, cipher.decrypt(aesKey, cipher.encrypt(aesKey, plaintext, context), context))) {
      throw new AssertionError("Published crypto round-trip failed");
    }
    if (new Icu4jTransliterationProvider().variantsForLanguage("中文", "zh-Hans").size() < 2
        || new KuromojiJapaneseVariantProvider().variants("東京").size() < 2) {
      throw new AssertionError("Published language providers failed");
    }
    Class.forName("org.postgresql.Driver");
    DataSource dataSource =
        (DataSource)
            Proxy.newProxyInstance(
                DataSource.class.getClassLoader(),
                new Class<?>[] {DataSource.class},
                (proxy, method, arguments) -> {
                  throw new AssertionError("Consumer smoke must not access a database");
                });
    if (create(dataSource, rootKey) == null) {
      throw new AssertionError("Published adapter construction failed");
    }
    // Spring is intentionally a runtime POM dependency of the starter, not a direct
    // consumer dependency. Reflection keeps this smoke from masking missing transitives.
    Class<?> springType =
        Class.forName("org.springframework.context.annotation.AnnotationConfigApplicationContext");
    try (AutoCloseable spring = (AutoCloseable) springType.getConstructor().newInstance()) {
      Object customizers =
          java.lang.reflect.Array.newInstance(
              Class.forName("org.springframework.beans.factory.config.BeanDefinitionCustomizer"),
              0);
      var registerBean =
          springType.getMethod(
              "registerBean",
              Class.class,
              java.util.function.Supplier.class,
              customizers.getClass());
      registerBean.invoke(
          spring,
          DataSource.class,
          (java.util.function.Supplier<DataSource>) () -> dataSource,
          customizers);
      registerBean.invoke(
          spring,
          MasterKeyProvider.class,
          (java.util.function.Supplier<MasterKeyProvider>) () -> ignored -> rootKey,
          customizers);
      springType
          .getMethod("register", Class[].class)
          .invoke(spring, (Object) new Class<?>[] {EfsAutoConfiguration.class});
      springType.getMethod("refresh").invoke(spring);
      springType
          .getMethod("getBean", Class.class)
          .invoke(spring, PostgresTokenIndexRepository.class);
      springType
          .getMethod("getBean", Class.class)
          .invoke(spring, EncryptedFuzzySearchService.class);
    }
    System.out.println(
        "Published POM consumer smoke passed: crypto, language, adapter, starter and runtime dependencies.");
  }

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
