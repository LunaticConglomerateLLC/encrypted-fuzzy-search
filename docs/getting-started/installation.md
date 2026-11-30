# Availability and installation

EFS is not currently published as a released Java artifact in Maven Central or another package registry. There are no supported Gradle or Maven coordinates to add to an application, so this site does not provide a dependency declaration that would appear to install it.

Check the [GitHub releases](https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search/releases) for distribution updates before planning an integration. When an artifact is available, use its release notes and compatibility information to select a version.

The current API targets Java 21 and can also be called from Kotlin. PostgreSQL is the supported persistence adapter, and Spring Boot integration is optional. See the [first-search example](quickstart.md), [PostgreSQL guide](../guides/postgresql.md), and [Spring Boot guide](../guides/spring-boot.md) for the integration model.
