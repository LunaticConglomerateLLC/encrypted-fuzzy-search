plugins {
    kotlin("jvm") version "2.5.0"
}

kotlin {
    jvmToolchain(21)
    compilerOptions {
        allWarningsAsErrors = true
    }
}

dependencies {
    implementation("com.wearelunatic:efs-search-core")
    testImplementation("org.testng:testng:7.12.0")
    testImplementation(kotlin("test-testng"))
}

tasks.test {
    useTestNG()
    testLogging { events("passed", "failed", "skipped"); showStandardStreams = true }
}
