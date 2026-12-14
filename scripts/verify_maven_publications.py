"""Check that Maven Local contains complete, correctly described EFS artifacts."""

import argparse
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET


GROUP_ID = "com.wearelunatic"
ARTIFACT_IDS = (
    "encrypted-fuzzy-search-crypto-core",
    "encrypted-fuzzy-search-language-core",
    "encrypted-fuzzy-search-search-core",
    "encrypted-fuzzy-search-postgres-adapter",
    "encrypted-fuzzy-search-spring-boot-starter",
)
POM_NS = {"m": "http://maven.apache.org/POM/4.0.0"}
PACKAGE = "io/github/lunaticconglomeratellc/encryptedfuzzysearch/"
PUBLIC_CLASSES = dict(zip(ARTIFACT_IDS, (
    "crypto/AuthenticatedFieldCipher", "language/CanonicalTextNormalizer",
    "search/EncryptedFuzzySearchService", "postgres/PostgresTokenIndexRepository",
    "spring/EfsAutoConfiguration",
)))
REQUIRED_DEPENDENCIES = dict(zip(ARTIFACT_IDS, (
    (),
    (("com.ibm.icu", "icu4j"), ("org.apache.lucene", "lucene-analysis-kuromoji")),
    ((GROUP_ID, ARTIFACT_IDS[0]), (GROUP_ID, ARTIFACT_IDS[1])),
    ((GROUP_ID, ARTIFACT_IDS[2]), ("org.postgresql", "postgresql")),
    ((GROUP_ID, ARTIFACT_IDS[2]), (GROUP_ID, ARTIFACT_IDS[3]),
     ("org.springframework.boot", "spring-boot-autoconfigure"),
     ("org.jetbrains.kotlin", "kotlin-stdlib")),
)))


def verify_archive(artifact: Path, suffix: str, artifact_id: str) -> list[str]:
    """Check archive integrity and representative public API contents, not just ZIP headers."""
    class_path = PACKAGE + PUBLIC_CLASSES[artifact_id]
    required = {".jar": class_path + ".class", "-sources.jar": class_path + ".java",
                "-javadoc.jar": "index.html"}[suffix]
    try:
        with zipfile.ZipFile(artifact) as archive:
            bad_member = archive.testzip()
            if bad_member:
                return [f"Corrupt archive member {bad_member} in {artifact}"]
            if (suffix == "-sources.jar" and artifact_id == ARTIFACT_IDS[4]
                    and required not in archive.namelist()):
                # KGP's source archive groups the starter's Java sources by source set.
                required = "main/" + required
            content = archive.read(required)
            if suffix == ".jar":
                usable = len(content) >= 10 and content.startswith(b"\xca\xfe\xba\xbe")
                if artifact_id == ARTIFACT_IDS[4]:
                    imports = archive.read(
                        "META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports"
                    ).decode("utf-8").splitlines()
                    usable = usable and class_path.replace("/", ".") in imports
            elif suffix == "-sources.jar":
                usable = b"class " + PUBLIC_CLASSES[artifact_id].split("/")[-1].encode() in content
            else:
                usable = b"<html" in content.lower()
            return [] if usable else [f"Unusable publication content {required} in {artifact}"]
    except (OSError, zipfile.BadZipFile, KeyError, UnicodeError) as error:
        return [f"Invalid archive {artifact}: {error}"]


def verify(repository: Path, version: str) -> list[str]:
    """Return validation errors for expected Maven repository artifacts."""
    errors = []
    group_dir = repository.joinpath(*GROUP_ID.split("."))
    expected_dirs = set(ARTIFACT_IDS)
    actual_dirs = {entry.name for entry in group_dir.iterdir() if entry.is_dir()} if group_dir.exists() else set()
    if actual_dirs != expected_dirs:
        errors.append(
            f"Expected only {sorted(expected_dirs)} under {group_dir}; found {sorted(actual_dirs)}"
        )

    for artifact_id in ARTIFACT_IDS:
        artifact_dir = group_dir / artifact_id / version
        stem = f"{artifact_id}-{version}"
        for suffix in (".jar", "-sources.jar", "-javadoc.jar", ".pom"):
            artifact = artifact_dir / f"{stem}{suffix}"
            if not artifact.is_file():
                errors.append(f"Missing publication file: {artifact}")
            elif suffix.endswith(".jar"):
                errors.extend(verify_archive(artifact, suffix, artifact_id))

        pom = artifact_dir / f"{stem}.pom"
        if not pom.is_file():
            continue
        try:
            root = ET.parse(pom).getroot()
        except ET.ParseError as error:
            errors.append(f"Invalid POM {pom}: {error}")
            continue

        for element, expected in (
            ("groupId", GROUP_ID),
            ("artifactId", artifact_id),
            ("version", version),
            ("name", None),
            ("description", None),
            ("url", "https://wearelunatic.com/encrypted-fuzzy-search/"),
        ):
            value = root.findtext(f"m:{element}", namespaces=POM_NS)
            if not value or (expected is not None and value != expected):
                errors.append(f"POM {pom} has invalid {element}: {value!r}")

        license_name = root.findtext("m:licenses/m:license/m:name", namespaces=POM_NS)
        developer_id = root.findtext("m:developers/m:developer/m:id", namespaces=POM_NS)
        scm_url = root.findtext("m:scm/m:url", namespaces=POM_NS)
        if license_name != "Apache License, Version 2.0":
            errors.append(f"POM {pom} is missing the Apache 2.0 license")
        if developer_id != "stefano":
            errors.append(f"POM {pom} has unexpected developer id: {developer_id!r}")
        if scm_url != "https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search":
            errors.append(f"POM {pom} has invalid SCM URL: {scm_url!r}")
        dependencies = root.findall("m:dependencies/m:dependency", POM_NS)
        for group, name in REQUIRED_DEPENDENCIES[artifact_id]:
            matching = [
                dependency for dependency in dependencies
                if dependency.findtext("m:groupId", namespaces=POM_NS) == group
                and dependency.findtext("m:artifactId", namespaces=POM_NS) == name
            ]
            valid = False
            if len(matching) == 1:
                dependency = matching[0]
                dependency_version = dependency.findtext("m:version", namespaces=POM_NS)
                valid = (
                    bool(dependency_version)
                    and (group != GROUP_ID or dependency_version == version)
                    and dependency.findtext("m:scope", "compile", POM_NS) in {"compile", "runtime"}
                    and dependency.findtext("m:optional", "false", POM_NS) == "false"
                    and dependency.findtext("m:type", "jar", POM_NS) == "jar"
                    and dependency.find("m:classifier", POM_NS) is None
                )
            if not valid:
                errors.append(f"POM {pom} has missing or invalid required dependency {group}:{name}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()

    errors = verify(args.repository, args.version)
    if errors:
        print("Maven publication verification failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Verified {len(ARTIFACT_IDS)} Maven publications at version {args.version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
