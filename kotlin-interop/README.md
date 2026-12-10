# Kotlin interoperability check

A standalone Gradle build that compiles and runs Kotlin code against the Java library
(`search-core`, `crypto-core`, `language-core`) through an included build. It is not part of the
library build and is not published.

```
cd kotlin-interop
../gradlew test
```

Toolchain used: Kotlin 2.5.0, Gradle 9.8.1, JDK 21 toolchain (Gradle itself ran on JDK 25), warnings as errors.

## What the tests exercise

- Implementing the Java `TokenIndexRepository` interface in Kotlin.
- SAM conversion of `MasterKeyProvider` with a Kotlin lambda.
- Constructing `EncryptedFuzzySearchService` with n-gram strategies and with exact + deletion strategies
  and a custom `SearchPolicy` built from Kotlin sets.
- `indexValue`, `search(SearchRequest.approximate(...))`, `search(SearchRequest.boundedFuzzy(...))`, `delete`.
- Reading Java record components as Kotlin properties (`outcome.matches`, `it.value`).
- Defensive copies of `byte[]` record components.

## Findings

Works as is: all four tests pass without any change to the library.

Issues to consider before 1.0.0 (none blocks use from Kotlin):

1. No nullability annotations. Every Java type is a Kotlin platform type, so a `String?` holding null compiles and
   fails at runtime (`NullPointerException: text` in the test). Adding `@NullMarked` (JSpecify) to the packages
   would give Kotlin consumers compile-time null checks and does not change the Java API.
2. Checked `SQLException` and `GeneralSecurityException` on the service and repository contracts. Kotlin ignores
   checked exceptions, so this is harmless to Kotlin callers, but the SQL exception on the core repository
   interface is a coupling concern independent of Kotlin.
3. Positional parameters only. `SearchRequest` has ten components; Kotlin callers cannot use named arguments
   against Java records, so factories (`approximate`, `boundedFuzzy`, `exact`) are the practical entry points.
4. Blocking API with no coroutine or async variant. Kotlin callers must wrap calls in a dispatcher.
5. A runtime warning from SLF4J ("No SLF4J providers were found") appears when the tests run.
6. `search-core` pulls in ICU4J transitively (`language-core` is an `api` dependency), which Kotlin consumers
   inherit.
