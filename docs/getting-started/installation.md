# Installation

Encrypted Fuzzy Search is configured to publish five library modules to Maven Central under the `com.wearelunatic` group. Releases use the same version as the GitHub tag. The first package release is planned as `4.1.0`; it becomes installable after its Central Portal deployment is published and finishes syncing to Maven Central. Package publication does not change the project's pre-production status or its [security boundaries](../security/index.md).

For a Java or Kotlin application using PostgreSQL, add the adapter. It brings the search, language, and cryptographic modules as transitive dependencies:

### Gradle with Kotlin DSL

```kotlin
dependencies {
    implementation("com.wearelunatic:encrypted-fuzzy-search-postgres-adapter:4.1.0")
}
```

### Gradle with Groovy DSL

```groovy
dependencies {
    implementation 'com.wearelunatic:encrypted-fuzzy-search-postgres-adapter:4.1.0'
}
```

### Maven

```xml
<dependency>
  <groupId>com.wearelunatic</groupId>
  <artifactId>encrypted-fuzzy-search-postgres-adapter</artifactId>
  <version>4.1.0</version>
</dependency>
```

For applications that provide their own persistence adapter, add `encrypted-fuzzy-search-search-core` instead. Add `encrypted-fuzzy-search-spring-boot-starter` only when using the optional Spring Boot integration. The project does not publish its JMH benchmark module.

Check the [GitHub releases](https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search/releases) for the current version and compatibility notes. A newly published version may take several minutes to appear in Maven Central. The API targets Java 21 and can also be called from Kotlin. See the [first-search example](quickstart.md), [PostgreSQL guide](../guides/postgresql.md), and [Spring Boot guide](../guides/spring-boot.md) for the integration model.
