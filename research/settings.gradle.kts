rootProject.name = "efs-research"

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

includeBuild("..") {
    dependencySubstitution {
        substitute(module("efs:crypto-core")).using(project(":crypto-core"))
        substitute(module("efs:language-core")).using(project(":language-core"))
        substitute(module("efs:search-core")).using(project(":search-core"))
        substitute(module("efs:postgres-adapter")).using(project(":postgres-adapter"))
    }
}
