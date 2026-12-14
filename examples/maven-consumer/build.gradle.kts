plugins {
    application
}

repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = "efsPublications"
                url = uri(providers.gradleProperty("efsRepository")
                    .orElse("https://repo.maven.apache.org/maven2").get())
                metadataSources {
                    mavenPom()
                    ignoreGradleMetadataRedirection()
                }
            }
        }
        filter { includeGroup("com.wearelunatic") }
    }
    mavenCentral {
        metadataSources {
            mavenPom()
            ignoreGradleMetadataRedirection()
        }
    }
}

val efsVersion = providers.gradleProperty("efsVersion").orElse("4.0.0")
val artifactPrefix = "encrypted-fuzzy-search-"
val requiredModules = mapOf(
    "crypto-core" to emptySet(),
    "language-core" to setOf("com.ibm.icu:icu4j", "org.apache.lucene:lucene-analysis-kuromoji"),
    "search-core" to setOf("com.wearelunatic:${artifactPrefix}crypto-core",
        "com.wearelunatic:${artifactPrefix}language-core", "com.ibm.icu:icu4j",
        "org.apache.lucene:lucene-analysis-kuromoji"),
    "postgres-adapter" to setOf("com.wearelunatic:${artifactPrefix}search-core",
        "com.wearelunatic:${artifactPrefix}crypto-core", "com.wearelunatic:${artifactPrefix}language-core",
        "com.ibm.icu:icu4j", "org.apache.lucene:lucene-analysis-kuromoji", "org.postgresql:postgresql"),
    "spring-boot-starter" to setOf("com.wearelunatic:${artifactPrefix}search-core",
        "com.wearelunatic:${artifactPrefix}postgres-adapter", "com.wearelunatic:${artifactPrefix}crypto-core",
        "com.wearelunatic:${artifactPrefix}language-core", "com.ibm.icu:icu4j",
        "org.apache.lucene:lucene-analysis-kuromoji", "org.postgresql:postgresql",
        "org.springframework.boot:spring-boot-autoconfigure", "org.springframework:spring-context",
        "org.jetbrains.kotlin:kotlin-stdlib"),
)

val entrypoints = requiredModules.mapValues { (module, _) ->
    configurations.create("published${module.split("-").joinToString("") { it.replaceFirstChar(Char::uppercase) }}") {
        isCanBeConsumed = false
        isCanBeResolved = true
        attributes {
            attribute(Usage.USAGE_ATTRIBUTE, objects.named(Usage.JAVA_RUNTIME))
        }
        dependencies.add(project.dependencies.create("com.wearelunatic:$artifactPrefix$module:${efsVersion.get()}"))
    }
}

dependencies {
    implementation("com.wearelunatic:${artifactPrefix}spring-boot-starter:${efsVersion.get()}")
}

tasks.register("verifyPomDependencies") {
    doLast {
        entrypoints.forEach { (module, configuration) ->
            val resolved = configuration.resolvedConfiguration.resolvedArtifacts
                .map { it.moduleVersion.id }.toSet()
            val coordinates = resolved.map { "${it.group}:${it.name}" }.toSet()
            val missing = requiredModules.getValue(module) - coordinates
            check(missing.isEmpty()) { "$module POM is missing runtime dependencies: $missing" }
            val expectedEfs = (requiredModules.getValue(module) + "com.wearelunatic:$artifactPrefix$module")
                .filter { it.startsWith("com.wearelunatic:") }.toSet()
            check(coordinates.filter { it.startsWith("com.wearelunatic:") }.toSet() == expectedEfs) {
                "$module resolved an unexpected EFS module set: $coordinates"
            }
            check(resolved.filter { it.group == "com.wearelunatic" }.all { it.version == efsVersion.get() })
            println("Verified POM runtime dependencies for $module")
        }
    }
}
tasks.named("run") { dependsOn("verifyPomDependencies") }

application {
    mainClass.set("io.github.lunaticconglomeratellc.encryptedfuzzysearch.example.PublishedCoordinatesSmoke")
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
    options.encoding = "UTF-8"
}
