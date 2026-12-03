"""Automated SemVer 2.0.0 parity and architecture documentation test suite."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import craft2exile

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
CHANGELOG_PATH = WORKSPACE_ROOT / "CHANGELOG.md"
WORKFLOW_PATH = WORKSPACE_ROOT / "WORKFLOW.md"
PYPROJECT_PATH = WORKSPACE_ROOT / "pyproject.toml"
CARGO_TOML_PATH = WORKSPACE_ROOT / "crates" / "craft2exile-gpui" / "Cargo.toml"

# Official SemVer 2.0.0 grammar regex (https://semver.org/spec/v2.0.0.html)
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)

RELEASE_HEADING_RE = re.compile(r"^## \[([^\]]+)\] - (\d{4}-\d{2}-\d{2})$", re.MULTILINE)
SUBSECTION_RE = re.compile(r"^### (.+)$", re.MULTILINE)
KEEP_A_CHANGELOG_SECTIONS = {"Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"}

EXPECTED_VERSION = "0.3.0"


def _parse_changelog_releases() -> list[tuple[str, str]]:
    text = CHANGELOG_PATH.read_text(encoding="utf-8")
    return RELEASE_HEADING_RE.findall(text)


def _semver_tuple(ver: str) -> tuple[int, int, int]:
    m = SEMVER_RE.match(ver)
    assert m is not None, f"Invalid SemVer 2.0.0 string: {ver!r}"
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def test_semver_parity_across_all_manifests() -> None:
    """Latest CHANGELOG release, pyproject.toml, craft2exile.__version__, and Cargo.toml match 0.3.0."""
    releases = _parse_changelog_releases()
    assert releases, "CHANGELOG.md must contain at least one release heading."
    changelog_version = releases[0][0]

    pyproject_data = tomllib.loads(PYPROJECT_PATH.read_text(encoding="utf-8"))
    pyproject_version = str(pyproject_data["project"]["version"])

    cargo_data = tomllib.loads(CARGO_TOML_PATH.read_text(encoding="utf-8"))
    cargo_version = str(cargo_data["package"]["version"])

    package_version = str(craft2exile.__version__)

    for label, ver in (
        ("CHANGELOG.md", changelog_version),
        ("pyproject.toml", pyproject_version),
        ("craft2exile.__version__", package_version),
        ("crates/craft2exile-gpui/Cargo.toml", cargo_version),
    ):
        assert SEMVER_RE.match(ver), f"{label} version {ver!r} is not valid SemVer 2.0.0."
        assert ver == EXPECTED_VERSION, f"{label} version {ver!r} != {EXPECTED_VERSION!r}."


def test_changelog_keep_a_changelog_format() -> None:
    """CHANGELOG.md conforms to Keep a Changelog 1.1.0 release headings and standard sections."""
    text = CHANGELOG_PATH.read_text(encoding="utf-8")
    assert "Keep a Changelog" in text
    assert "Semantic Versioning" in text

    releases = _parse_changelog_releases()
    versions = [ver for ver, _ in releases]
    assert versions == ["0.3.0", "0.2.0", "0.1.0"], f"Unexpected release list: {versions}"

    tuples = [_semver_tuple(v) for v in versions]
    assert tuples == sorted(tuples, reverse=True), "Releases must be ordered newest-first."

    subsections = SUBSECTION_RE.findall(text)
    assert subsections, "CHANGELOG.md must include standard subsections."
    for sec in subsections:
        assert sec in KEEP_A_CHANGELOG_SECTIONS, f"Non-standard Keep a Changelog section: {sec!r}"


def test_workflow_covers_all_seven_stages_and_rpc_methods() -> None:
    """WORKFLOW.md documents all 7 pipeline stages and all JSON-RPC 2.0 methods."""
    text = WORKFLOW_PATH.read_text(encoding="utf-8")

    for stage_num in range(1, 8):
        assert f"## Stage {stage_num}:" in text, f"WORKFLOW.md missing Stage {stage_num} section."

    required_rpc_methods = (
        "ping",
        "get_graph_bundle",
        "generate_build",
        "branch_build",
        "get_llm_config",
        "set_llm_config",
        "tool_event",
    )
    for method in required_rpc_methods:
        assert f"`{method}`" in text, f"WORKFLOW.md missing JSON-RPC method {method!r}."

    required_llm_tools = (
        "list_classes_and_ascendancies",
        "search_gems",
        "search_uniques",
        "search_base_items",
        "search_mods",
        "search_passives",
        "search_atlas",
        "propose_and_verify_build",
    )
    for tool_name in required_llm_tools:
        assert f"`{tool_name}`" in text, f"WORKFLOW.md missing LLM tool {tool_name!r}."


def test_workflow_referenced_core_paths_exist() -> None:
    """Every core craft2exile/ and crates/craft2exile-gpui/ path cited in WORKFLOW.md exists on disk."""
    text = WORKFLOW_PATH.read_text(encoding="utf-8")
    # Match backtick-quoted paths under craft2exile/ or crates/craft2exile-gpui/
    path_re = re.compile(r"`((?:craft2exile|crates/craft2exile-gpui)/[A-Za-z0-9_./-]+)`")
    cited_paths = sorted(set(path_re.findall(text)))
    assert cited_paths, "Expected WORKFLOW.md to cite concrete repository paths."

    # craft2exile/crafting/ may be created concurrently by another task; verify all other paths strictly.
    concurrent_prefixes = ("craft2exile/crafting",)
    missing: list[str] = []
    for rel in cited_paths:
        if any(rel.startswith(prefix) for prefix in concurrent_prefixes):
            continue
        target = WORKSPACE_ROOT / rel
        if not target.exists():
            missing.append(rel)

    assert not missing, f"WORKFLOW.md references non-existent core paths: {missing}"


def test_docs_prose_hygiene() -> None:
    """WORKFLOW.md and CHANGELOG.md do not contain em dashes."""
    for path in (WORKFLOW_PATH, CHANGELOG_PATH):
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"{path.name} contains an em dash."
