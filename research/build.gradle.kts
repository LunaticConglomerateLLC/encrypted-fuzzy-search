plugins {
    java
    application
}

java {
    toolchain.languageVersion = JavaLanguageVersion.of(21)
}

dependencies {
    implementation("com.wearelunatic:efs-search-core")
    implementation("com.wearelunatic:efs-postgres-adapter")
    implementation("org.apache.lucene:lucene-core:10.5.2")
    implementation("org.postgresql:postgresql:42.7.13")
    implementation("com.zaxxer:HikariCP:7.0.2")
    testImplementation("org.testng:testng:7.12.0")
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
    options.encoding = "UTF-8"
    options.compilerArgs.addAll(listOf("-Xlint:all", "-Werror"))
}

tasks.test {
    useTestNG()
    maxHeapSize = "4g"
    testLogging { events("failed", "skipped"); showStandardStreams = true }
}

application {
    mainClass = "efs.research.Main"
    applicationDefaultJvmArgs = listOf("-Xmx8g", "-XX:+UseG1GC")
}
