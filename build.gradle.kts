plugins {
    base
    jacoco
    id("com.diffplug.spotless") version "8.12.0"
    id("org.owasp.dependencycheck") version "13.0.0"
    id("org.cyclonedx.bom") version "3.5.1"
}
group = "com.wearelunatic"
version = "1.0.0-SNAPSHOT"

spotless {
    java {
        target("**/src/**/*.java")
        googleJavaFormat("1.34.1")
    }
    format("misc") {
        target(
            fileTree(rootDir) {
                include("*.gradle.kts", "*.md", "docs/**/*.md", ".github/**/*.yml", ".github/**/*.yaml")
                exclude("**/build/**", "**/.gradle/**")
            })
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

    group = rootProject.group
    version = rootProject.version

    extensions.configure<BasePluginExtension> {
        archivesName.set("efs-${project.name}")
    }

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
