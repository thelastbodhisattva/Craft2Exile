"""Patch-manifest watcher for Craft2Exile's PoE 2 ground-truth database.

Inspects GGG's latest PoE 2 patch version (via poe-tool-dev/latest-patch-version
or local vendor/poe2-repoe fallback), vendor/PathOfBuilding-PoE2 git HEAD &
GameVersions.lua tree version, and compares against data/craft2exile.db's meta
table to determine whether re-ingestion is required.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional


def resolve_runtime_root() -> Path:
    """Resolve Craft2Exile's resource root in both source checkouts and frozen PyInstaller bundles."""
    env_root = os.environ.get("CRAFT2EXILE_RUNTIME_ROOT")
    if env_root:
        p = Path(env_root).expanduser().resolve()
        if p.exists():
            return p
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


WORKSPACE_ROOT = resolve_runtime_root()
DEFAULT_DB_PATH = Path(
    os.environ.get("CRAFT2EXILE_DB_PATH") or (WORKSPACE_ROOT / "data" / "craft2exile.db")
)
POB_DIR = WORKSPACE_ROOT / "vendor" / "PathOfBuilding-PoE2"
REPOE_DIR = WORKSPACE_ROOT / "vendor" / "poe2-repoe"
DAT_SCHEMA_DIR = WORKSPACE_ROOT / "vendor" / "dat-schema"

LATEST_PATCH_URLS = (
    "https://raw.githubusercontent.com/poe-tool-dev/latest-patch-version/main/latest-poe2.txt",
    "https://raw.githubusercontent.com/poe-tool-dev/latest-patch-version/main/poe2.txt",
)


@dataclass
class ManifestStatus:
    db_path: str
    db_exists: bool
    needs_rebuild: bool
    reasons: list[str] = field(default_factory=list)
    live_patch_version: Optional[str] = None
    live_patch_source: str = "offline"
    repoe_version: Optional[str] = None
    pob_commit: Optional[str] = None
    pob_tree_version: Optional[str] = None
    dat_schema_commit: Optional[str] = None
    db_meta: dict[str, str] = field(default_factory=dict)


def _git_head(repo_dir: Path) -> Optional[str]:
    if not (repo_dir / ".git").exists():
        return None
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        return res.stdout.strip() or None
    except (subprocess.SubprocessError, OSError):
        return None


def get_pob_tree_version(pob_dir: Path = POB_DIR) -> Optional[str]:
    gv_path = pob_dir / "src" / "GameVersions.lua"
    if not gv_path.exists():
        return None
    text = gv_path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"treeVersionList\s*=\s*\{([^}]+)\}", text)
    if m:
        versions = re.findall(r'"([^"]+)"', m.group(1))
        if versions:
            return versions[-1]
    return None


def get_repoe_version(repoe_dir: Path = REPOE_DIR) -> Optional[str]:
    for fname in ("version.txt", "exported-version.txt"):
        p = repoe_dir / fname
        if p.exists():
            val = p.read_text(encoding="utf-8", errors="replace").strip()
            if val:
                return val
    return None


def fetch_latest_poe2_patch(timeout: float = 3.0) -> tuple[Optional[str], str]:
    """Query poe-tool-dev/latest-patch-version for GGG's latest PoE 2 patch."""
    for url in LATEST_PATCH_URLS:
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Craft2Exile-ManifestWatcher/1.0"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    val = resp.read().decode("utf-8", errors="replace").strip()
                    if val and re.match(r"^\d+\.\d+", val):
                        return val, url
        except (urllib.error.URLError, TimeoutError, OSError):
            continue
    return None, "unavailable"


def read_db_meta(db_path: Path) -> dict[str, str]:
    if not db_path.exists():
        return {}
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            rows = conn.execute("SELECT key, value FROM meta").fetchall()
            return {str(k): str(v) for k, v in rows}
        finally:
            conn.close()
    except sqlite3.Error:
        return {}


def check_manifest(
    db_path: Path | str = DEFAULT_DB_PATH,
    offline: bool = False,
    timeout: float = 3.0,
) -> ManifestStatus:
    db_file = Path(db_path)
    pob_commit = _git_head(POB_DIR)
    pob_tree_version = get_pob_tree_version(POB_DIR)
    repoe_version = get_repoe_version(REPOE_DIR)
    dat_schema_commit = _git_head(DAT_SCHEMA_DIR)

    if offline:
        live_patch, live_source = None, "offline"
    else:
        live_patch, live_source = fetch_latest_poe2_patch(timeout=timeout)

    db_exists = db_file.exists()
    db_meta = read_db_meta(db_file) if db_exists else {}

    reasons: list[str] = []
    if not db_exists:
        reasons.append(f"Database does not exist at {db_file}")
    elif not db_meta:
        reasons.append("Database exists but meta table is missing or empty")
    else:
        if pob_commit and db_meta.get("pob_commit") != pob_commit:
            reasons.append(
                f"PoB2 commit changed: db={db_meta.get('pob_commit')} vs vendor={pob_commit}"
            )
        if pob_tree_version and db_meta.get("tree_version") != pob_tree_version:
            reasons.append(
                f"Tree version changed: db={db_meta.get('tree_version')} vs vendor={pob_tree_version}"
            )
        if repoe_version and db_meta.get("repoe_version") != repoe_version:
            reasons.append(
                f"poe2-repoe version changed: db={db_meta.get('repoe_version')} vs vendor={repoe_version}"
            )
        expected_patch = live_patch or repoe_version
        if expected_patch and db_meta.get("patch_version") != expected_patch:
            reasons.append(
                f"Patch version drift: db={db_meta.get('patch_version')} vs latest={expected_patch}"
            )

    return ManifestStatus(
        db_path=str(db_file),
        db_exists=db_exists,
        needs_rebuild=len(reasons) > 0,
        reasons=reasons,
        live_patch_version=live_patch,
        live_patch_source=live_source,
        repoe_version=repoe_version,
        pob_commit=pob_commit,
        pob_tree_version=pob_tree_version,
        dat_schema_commit=dat_schema_commit,
        db_meta=db_meta,
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check Craft2Exile PoE 2 patch manifest against SQLite DB."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether re-ingestion is required (exit 0 if up to date, 2 if rebuild needed).",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to craft2exile.db",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip remote GGG patch manifest query and compare local vendor repos only.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )
    args = parser.parse_args(argv)

    status = check_manifest(db_path=args.db_path, offline=args.offline)
    if args.as_json:
        print(json.dumps(asdict(status), indent=2))
    else:
        print(f"DB Path:            {status.db_path} (exists={status.db_exists})")
        print(
            f"Live PoE 2 Patch:   {status.live_patch_version or 'N/A'} "
            f"(source={status.live_patch_source})"
        )
        print(f"Vendor RePoE Ver:   {status.repoe_version or 'N/A'}")
        print(f"PoB2 Tree Version:  {status.pob_tree_version or 'N/A'}")
        print(f"PoB2 Git HEAD:      {status.pob_commit or 'N/A'}")
        print(f"DB Patch Version:   {status.db_meta.get('patch_version', 'N/A')}")
        print(f"DB Tree Version:    {status.db_meta.get('tree_version', 'N/A')}")
        print(f"DB PoB2 Commit:     {status.db_meta.get('pob_commit', 'N/A')}")
        print(f"Needs Rebuild:      {status.needs_rebuild}")
        if status.reasons:
            for r in status.reasons:
                print(f"  - {r}")

    if args.check and status.needs_rebuild:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
