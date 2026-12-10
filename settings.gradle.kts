dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "encrypted-fuzzy-search"

include("crypto-core")
include("language-core")
include("search-core")
include("postgres-adapter")
