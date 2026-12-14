import com.vanniktech.maven.publish.MavenPublishBaseExtension

plugins {
    base
    jacoco
    id("com.diffplug.spotless") version "8.10.4"
    id("org.owasp.dependencycheck") version "13.0.0"
    id("org.cyclonedx.bom") version "3.5.1"
    id("com.vanniktech.maven.publish") version "0.37.0" apply false
    id("org.jetbrains.kotlin.jvm") version "2.4.21" apply false
}
version = "4.1.0" // x-release-please-version

spotless {
    java {
        target("**/src/**/*.java")
        googleJavaFormat("1.34.1")
    }
    format("misc") {
        target("*.gradle.kts", "*.md", ".github/**/*.yml", ".github/**/*.yaml")
        targetExclude("build/**", "**/build/**")
        trimTrailingWhitespace()
        endWithNewline()
    }
}

dependencyCheck {
    failBuildOnCVSS = 7.0F
    skipTestGroups = false
    formats = listOf("HTML", "JSON")
    nvd {
        apiKey = providers.gradleProperty("nvdApiKey").orNull ?: System.getenv("NVD_API_KEY") ?: ""
    }
}

subprojects {
    apply(plugin = "java-library")
    apply(plugin = "jacoco")

    version = rootProject.version

    extensions.configure<JavaPluginExtension> {
        withSourcesJar()
    }

    tasks.withType<JavaCompile>().configureEach {
        options.release = 21
        options.encoding = "UTF-8"
        options.compilerArgs.addAll(listOf("-Xlint:all", "-Werror"))
    }

    dependencies {
        "testImplementation"("org.testng:testng:7.12.0")
    }

    tasks.withType<Test>().configureEach {
        useTestNG()
        testLogging {
            events("failed", "skipped")
        }
        finalizedBy("jacocoTestReport")
    }

    tasks.named<JacocoReport>("jacocoTestReport") {
        reports {
            xml.required = true
            html.required = true
        }
    }

    tasks.named<JacocoCoverageVerification>("jacocoTestCoverageVerification") {
        dependsOn(tasks.named("test"))
        violationRules {
            rule {
                limit {
                    counter = "LINE"
                    value = "COVEREDRATIO"
                    minimum = "0.90".toBigDecimal()
                }
            }
        }
        onlyIf {
            project.extensions.getByType<SourceSetContainer>()
                .getByName("main").allSource.files.any { it.isFile }
        }
    }

    tasks.named("check") {
        dependsOn("jacocoTestCoverageVerification")
    }
}

tasks.named("check") {
    dependsOn(subprojects.map { it.tasks.named("check") })
}

val publicationModules = mapOf(
    "crypto-core" to (
        "encrypted-fuzzy-search-crypto-core" to
            "Authenticated field encryption, key derivation, and protected search-index primitives."
    ),
    "language-core" to (
        "encrypted-fuzzy-search-language-core" to
            "Canonical text normalization and opt-in language transforms for encrypted fuzzy search."
    ),
    "search-core" to (
        "encrypted-fuzzy-search-search-core" to
            "Framework-independent candidate retrieval, search modes, scoring, and leakage policy."
    ),
    "postgres-adapter" to (
        "encrypted-fuzzy-search-postgres-adapter" to
            "PostgreSQL storage and retrieval adapter for encrypted fuzzy search."
    ),
    "spring-boot-starter" to (
        "encrypted-fuzzy-search-spring-boot-starter" to
            "Optional Spring Boot integration for encrypted fuzzy search."
    ),
)

subprojects {
    val publication = publicationModules[name] ?: return@subprojects
    val (artifactId, moduleDescription) = publication

    apply(plugin = "com.vanniktech.maven.publish")

    configure<MavenPublishBaseExtension> {
        coordinates(
            groupId = "com.wearelunatic",
            artifactId = artifactId,
            version = project.version.toString(),
        )
        publishToMavenCentral(automaticRelease = false)
        if (providers.gradleProperty("signingInMemoryKey").isPresent) {
            signAllPublications()
        }
        pom {
            name.set("Encrypted Fuzzy Search - ${project.name}")
            description.set(moduleDescription)
            url.set("https://wearelunatic.com/encrypted-fuzzy-search/")
            licenses {
                license {
                    name.set("Apache License, Version 2.0")
                    url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    distribution.set("repo")
                }
            }
            developers {
                developer {
                    id.set("stefano")
                    name.set("Stefano Cislaghi")
                    url.set("https://github.com/LunaticConglomerateLLC")
                }
            }
            scm {
                url.set("https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search")
                connection.set(
                    "scm:git:git://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search.git"
                )
                developerConnection.set(
                    "scm:git:ssh://git@github.com/LunaticConglomerateLLC/encrypted-fuzzy-search.git"
                )
            }
        }
    }
}
