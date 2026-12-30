"""Durchsetzung der Leitplanken aus ADR-0005 und CLAUDE.md, Regel 2 und 9.

Diese Tests schlagen fehl, sobald eine biometrische Bibliothek eingebunden
oder verbotene Begriffe in der Anwendung verwendet werden.
"""

import re
import tomllib
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

# Normalisierte Paketnamen (klein, Bindestriche). Siehe ADR-0005.
BLOCKED_PACKAGES = {
    "face-recognition",
    "face-recognition-models",
    "insightface",
    "deepface",
    "dlib",
    "facenet-pytorch",
}
BLOCKED_IMPORTS = re.compile(
    r"^\s*(?:import|from)\s+(face_recognition|insightface|deepface|dlib|facenet_pytorch)\b",
    re.MULTILINE,
)
# Begriffe aus CLAUDE.md, Regel 9. Im Produkt nicht verwenden.
BLOCKED_WORDS = re.compile(r"Überführung|Täter|Dieb\b")
DEPENDENCY_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
COMPOSE_FILE = BACKEND.parent / "infra" / "compose" / "docker-compose.yml"
# Container-Images mit AGPL-, GPL- oder SSPL-Lizenz (CLAUDE.md, Regel 7).
# Redis 7.4+ steht unter SSPL/RSAL, MinIO unter AGPL.
# Ersatz: Valkey (BSD-3-Clause) und SeaweedFS (Apache-2.0).
BLOCKED_IMAGES = re.compile(r"^\s*image:\s*\S*(minio|redis)\S*", re.MULTILINE | re.IGNORECASE)


def _normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _declared_packages() -> set[str]:
    data = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    specs: list[str] = list(data["project"]["dependencies"])
    specs += list(data.get("dependency-groups", {}).get("dev", []))
    names: set[str] = set()
    for spec in specs:
        match = DEPENDENCY_NAME.match(spec)
        if match:
            names.add(_normalize(match.group(1)))
    return names


def _app_sources() -> list[tuple[Path, str]]:
    return [(path, path.read_text(encoding="utf-8")) for path in (BACKEND / "app").rglob("*.py")]


def test_no_biometric_package_is_declared() -> None:
    assert _declared_packages().isdisjoint(BLOCKED_PACKAGES)


def test_no_biometric_module_is_imported() -> None:
    for path, source in _app_sources():
        assert not BLOCKED_IMPORTS.search(source), f"Biometrie-Import in {path}"


def test_no_forbidden_wording_in_application_code() -> None:
    for path, source in _app_sources():
        assert not BLOCKED_WORDS.search(source), f"Verbotener Begriff in {path}"


def test_compose_images_avoid_copyleft_and_source_available_licenses() -> None:
    source = COMPOSE_FILE.read_text(encoding="utf-8")
    assert not BLOCKED_IMAGES.search(source), "AGPL-, GPL- oder SSPL-Image in infra/compose"
