// Optional Spring Boot integration; framework support stays outside the core.

plugins {
    id("org.jetbrains.kotlin.jvm")
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_21)
    }
}

// KGP 2.4.21 otherwise resolves its ABI compatibility compiler at 2.4.0 and
// compiler-side kotlin-reflect at 1.6.10. Align only these tool classpaths;
// published compile/runtime dependencies and audit coverage stay unchanged.
val kotlinToolConfigurations = setOf(
    "kotlinAbiValidationCompatClasspath",
    "kotlinBuildToolsApiClasspath",
    "kotlinCompilerClasspath",
    "kotlinKlibCommonizerClasspath",
)
configurations.matching { it.name in kotlinToolConfigurations }.configureEach {
    resolutionStrategy.eachDependency {
        if (requested.group == "org.jetbrains.kotlin") {
            useVersion(kotlin.coreLibrariesVersion)
            because("Use the patched Kotlin toolchain instead of older compiler/ABI tool dependencies.")
        }
    }
}

dependencies {
    api(project(":search-core"))
    api(project(":postgres-adapter"))
    implementation("org.springframework.boot:spring-boot-autoconfigure:4.1.1")

    testImplementation("org.springframework.boot:spring-boot-test:4.1.1")
    testImplementation("org.assertj:assertj-core:3.27.7")
    testImplementation("org.jetbrains.kotlin:kotlin-stdlib:2.4.21")
}

val verifyKotlinBuildToolDependencies = tasks.register("verifyKotlinBuildToolDependencies") {
    group = "verification"
    description = "Verify that Kotlin build-tool classpaths use the configured Kotlin version."
    doLast {
        val expectedVersion = kotlin.coreLibrariesVersion
        val toolConfigurations = configurations.filter {
            it.isCanBeResolved && it.name.startsWith("kotlin")
        }
        check(toolConfigurations.isNotEmpty()) { "No Kotlin build-tool configurations were checked." }
        val mismatches = toolConfigurations.flatMap { configuration ->
            val result = configuration.incoming.resolutionResult
            val unresolved = result.allDependencies.filterIsInstance<
                org.gradle.api.artifacts.result.UnresolvedDependencyResult
            >()
            check(unresolved.isEmpty()) {
                "Unresolved Kotlin build-tool dependencies in ${configuration.name}: " +
                    unresolved.joinToString { it.attempted.displayName }
            }
            result.allComponents.mapNotNull { component ->
                component.moduleVersion?.takeIf {
                    it.group == "org.jetbrains.kotlin" && it.version != expectedVersion
                }?.let { "${configuration.name}: $it" }
            }
        }
        check(mismatches.isEmpty()) {
            "Kotlin build tools must use $expectedVersion:\n${mismatches.joinToString("\n")}"
        }
        println("Verified ${toolConfigurations.size} Kotlin build-tool configurations at $expectedVersion.")
    }
}

tasks.named("check") {
    dependsOn(verifyKotlinBuildToolDependencies)
}
