rootProject.name = "efs-research"

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

includeBuild("..") {
    dependencySubstitution {
        substitute(module("com.wearelunatic:efs-crypto-core")).using(project(":crypto-core"))
        substitute(module("com.wearelunatic:efs-language-core")).using(project(":language-core"))
        substitute(module("com.wearelunatic:efs-search-core")).using(project(":search-core"))
        substitute(module("com.wearelunatic:efs-postgres-adapter")).using(project(":postgres-adapter"))
    }
}
