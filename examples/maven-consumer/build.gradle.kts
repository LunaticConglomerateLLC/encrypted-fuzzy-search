plugins {
    application
}

repositories {
    mavenLocal {
        metadataSources {
            mavenPom()
            artifact()
        }
    }
    mavenCentral()
}

val efsVersion = providers.gradleProperty("efsVersion").orElse("4.0.0")

dependencies {
    implementation(
        "com.wealunatic:encrypted-fuzzy-search-postgres-adapter:${efsVersion.get()}"
    )
}

application {
    mainClass.set("io.github.lunaticconglomeratellc.encryptedfuzzysearch.example.PublishedCoordinatesSmoke")
}
