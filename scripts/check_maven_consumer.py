"""Run the POM-only consumer, then prove broken dependency metadata fails closed."""

import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from scripts.verify_maven_publications import ARTIFACT_IDS, GROUP_ID, POM_NS


ROOT = Path(__file__).resolve().parents[1]


def check(repository: Path, version: str) -> None:
    # A unique repository URL and project cache prevent pre-existing EFS metadata
    # from satisfying the positive or negative fixtures.
    with tempfile.TemporaryDirectory(prefix="efs-pom-consumer-") as directory:
        scratch = Path(directory)
        fixture = scratch / "repository"
        shutil.copytree(repository, fixture)
        for metadata in fixture.rglob("*.module"):
            metadata.write_text("Deliberately invalid: this consumer must use POM metadata only.\n")
        base = [
            str(ROOT / "gradlew"), "--no-daemon", "-p", str(ROOT / "examples/maven-consumer"),
            f"-PefsVersion={version}", f"-PefsRepository={fixture.as_uri()}",
        ]
        subprocess.run(base + ["--project-cache-dir", str(scratch / "positive-cache"),
                               "clean", "run"], cwd=ROOT, check=True)
        for index, (module, group, dependency) in enumerate((
            (ARTIFACT_IDS[2], GROUP_ID, ARTIFACT_IDS[1]),
            (ARTIFACT_IDS[1], "com.ibm.icu", "icu4j"),
            (ARTIFACT_IDS[3], "org.postgresql", "postgresql"),
            (ARTIFACT_IDS[4], "org.springframework.boot", "spring-boot-autoconfigure"),
        )):
            pom = fixture.joinpath(*GROUP_ID.split("."), module, version, f"{module}-{version}.pom")
            original = pom.read_bytes()
            try:
                tree = ET.parse(pom)
                dependencies = tree.getroot().find("m:dependencies", POM_NS)
                matching = [
                    node for node in dependencies
                    if node.findtext("m:groupId", namespaces=POM_NS) == group
                    and node.findtext("m:artifactId", namespaces=POM_NS) == dependency
                ]
                if len(matching) != 1:
                    raise RuntimeError(f"Expected one dependency {group}:{dependency} in {pom}")
                dependencies.remove(matching[0])
                # Maven's parser requires an unprefixed <project> root.
                ET.register_namespace("", POM_NS["m"])
                tree.write(pom, encoding="utf-8", xml_declaration=True)
                result = subprocess.run(
                    base + ["--refresh-dependencies", "--project-cache-dir",
                            str(scratch / f"negative-cache-{index}"), "verifyPomDependencies"],
                    cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                )
                print(result.stdout, flush=True)
                if result.returncode == 0 or "POM is missing runtime dependencies:" not in result.stdout:
                    raise RuntimeError(f"Consumer did not reject missing dependency {group}:{dependency}")
                print(f"Negative POM fixture rejected: {group}:{dependency}", flush=True)
            finally:
                pom.write_bytes(original)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--version", required=True)
    arguments = parser.parse_args()
    check(arguments.repository.resolve(), arguments.version)


if __name__ == "__main__":
    main()
