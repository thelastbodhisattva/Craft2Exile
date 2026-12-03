"""Build Craft2Exile's patch-stamped PoE 2 SQLite + FTS5 database.

Runs craft2exile/ingest/export_pob_data.lua against the unmodified
vendor/PathOfBuilding-PoE2 checkout, ingests PoE 2 Atlas Skill Tree data from
vendor/poe2-repoe/data/passive_skill_trees/Atlas.json, cross-checks
vendor/dat-schema, and atomically writes data/craft2exile.db.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from craft2exile.ingest.manifest import (
    DAT_SCHEMA_DIR,
    DEFAULT_DB_PATH,
    POB_DIR,
    REPOE_DIR,
    WORKSPACE_ROOT,
    _git_head,
    fetch_latest_poe2_patch,
    get_pob_tree_version,
    get_repoe_version,
)

SCHEMA_VERSION = "1.1.0"
EXPORT_LUA_SCRIPT = WORKSPACE_ROOT / "craft2exile" / "ingest" / "export_pob_data.lua"

CANONICAL_CRAFTING_OMENS: list[tuple[str, str, str, str, str, int]] = [
    # Active PoE 2 Patch 0.5.5 Omens
    (
        "omen_sinistral_exaltation",
        "Omen of Sinistral Exaltation",
        "Exalted Orb",
        "Prefix",
        "Next Exalted Orb (Normal, Greater, or Perfect) adds only a Prefix modifier.",
        1,
    ),
    (
        "omen_dextral_exaltation",
        "Omen of Dextral Exaltation",
        "Exalted Orb",
        "Suffix",
        "Next Exalted Orb (Normal, Greater, or Perfect) adds only a Suffix modifier.",
        1,
    ),
    (
        "omen_greater_exaltation",
        "Omen of Greater Exaltation",
        "Exalted Orb",
        "Both",
        "Next Exalted Orb adds two modifiers instead of one (subject to open affix slots).",
        1,
    ),
    (
        "omen_whittling",
        "Omen of Whittling",
        "Chaos Orb",
        "LowestReqLevel",
        "Next Chaos Orb removes strictly the modifier with the lowest required item level (req_level), not lowest tier number, then adds one new modifier.",
        1,
    ),
    (
        "omen_sinistral_erasure",
        "Omen of Sinistral Erasure",
        "Chaos Orb",
        "Prefix",
        "Next Chaos Orb removes only a Prefix modifier before adding a new modifier.",
        1,
    ),
    (
        "omen_dextral_erasure",
        "Omen of Dextral Erasure",
        "Chaos Orb",
        "Suffix",
        "Next Chaos Orb removes only a Suffix modifier before adding a new modifier.",
        1,
    ),
    (
        "omen_sinistral_annulment",
        "Omen of Sinistral Annulment",
        "Orb of Annulment",
        "Prefix",
        "Next Orb of Annulment removes only a Prefix modifier.",
        1,
    ),
    (
        "omen_dextral_annulment",
        "Omen of Dextral Annulment",
        "Orb of Annulment",
        "Suffix",
        "Next Orb of Annulment removes only a Suffix modifier.",
        1,
    ),
    (
        "omen_sinistral_crystallisation",
        "Omen of Sinistral Crystallisation",
        "Perfect Essence",
        "Prefix",
        "Next Perfect Essence removes only a Prefix modifier before applying its guaranteed Essence modifier (consumes the single crafted-modifier slot).",
        1,
    ),
    (
        "omen_dextral_crystallisation",
        "Omen of Dextral Crystallisation",
        "Perfect Essence",
        "Suffix",
        "Next Perfect Essence removes only a Suffix modifier before applying its guaranteed Essence modifier (consumes the single crafted-modifier slot).",
        1,
    ),
    (
        "omen_light",
        "Omen of Light",
        "Orb of Annulment",
        "Desecrated",
        "Next Orb of Annulment removes only a Desecrated modifier, allowing a clean Abyssal Bone retry.",
        1,
    ),
    (
        "omen_abyssal_echoes",
        "Omen of Abyssal Echoes",
        "Abyssal Bone",
        "Desecrated",
        "Allows rerolling the 3-choice Desecration reveal once without consuming another bone.",
        1,
    ),
    (
        "omen_corruption",
        "Omen of Corruption",
        "Vaal Orb",
        "Corrupted",
        "Next Vaal Orb removes the 'nothing happens' outcome from corruption.",
        1,
    ),
    (
        "omen_sanctification",
        "Omen of Sanctification",
        "Vaal Orb",
        "Sanctified",
        "Next Vaal Orb sanctifies the item with divine-range roll rerolling and sanctification lock.",
        1,
    ),
    # Obsolete / removed pre-0.5 Omens (explicitly marked is_active_055 = 0)
    (
        "omen_homogenising_exaltation",
        "Omen of Homogenising Exaltation",
        "Exalted Orb",
        "None",
        "REMOVED in Patch 0.5: formerly restricted Exalted Orb to modifiers sharing tags with existing mods. Do not schedule.",
        0,
    ),
    (
        "omen_sinistral_alchemy",
        "Omen of Sinistral Alchemy",
        "Orb of Alchemy",
        "Prefix",
        "REMOVED/OBSOLETE in Patch 0.5: Sinistral Alchemy is inactive in 0.5.5.",
        0,
    ),
    (
        "omen_dextral_alchemy",
        "Omen of Dextral Alchemy",
        "Orb of Alchemy",
        "Suffix",
        "REMOVED/OBSOLETE in Patch 0.5: Dextral Alchemy is inactive in 0.5.5.",
        0,
    ),
    (
        "omen_sinistral_coronation",
        "Omen of Sinistral Coronation",
        "Regal Orb",
        "Prefix",
        "REMOVED/OBSOLETE in Patch 0.5: Sinistral Coronation is inactive in 0.5.5.",
        0,
    ),
    (
        "omen_dextral_coronation",
        "Omen of Dextral Coronation",
        "Regal Orb",
        "Suffix",
        "REMOVED/OBSOLETE in Patch 0.5: Dextral Coronation is inactive in 0.5.5.",
        0,
    ),
    (
        "omen_greater_annulment",
        "Omen of Greater Annulment",
        "Orb of Annulment",
        "Both",
        "REMOVED/OBSOLETE in Patch 0.5: Greater Annulment is inactive in 0.5.5.",
        0,
    ),
]

UNIQUE_META_PREFIXES = (
    "Rarity:",
    "Variant:",
    "Selected Variant:",
    "Has Alt Variant:",
    "Alt Variant",
    "League:",
    "Source:",
    "LevelReq:",
    "Requires ",
    "Implicits:",
    "Sockets:",
    "Quality:",
    "Armour:",
    "Evasion:",
    "Energy Shield:",
    "Ward:",
    "Radius:",
    "Limited to:",
    "Item Level:",
    "Unique ID:",
)

DDL_STATEMENTS = """
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE base_items (
    name TEXT PRIMARY KEY,
    item_type TEXT,
    sub_type TEXT,
    req_level INT,
    req_str INT,
    req_dex INT,
    req_int INT,
    tags_json TEXT,
    implicit TEXT,
    socket_limit INT,
    raw_json TEXT
);

CREATE TABLE uniques (
    id TEXT PRIMARY KEY,
    name TEXT,
    base_name TEXT,
    item_type TEXT,
    raw_text TEXT,
    mods_json TEXT
);

CREATE TABLE mods (
    id TEXT PRIMARY KEY,
    mod_type TEXT,
    affix TEXT,
    mod_group TEXT,
    mod_family TEXT,
    req_level INT,
    stat_text TEXT,
    weight_keys_json TEXT,
    weight_vals_json TEXT,
    tags_json TEXT
);

CREATE TABLE gems (
    id TEXT PRIMARY KEY,
    name TEXT,
    kind TEXT,
    req_str INT,
    req_dex INT,
    req_int INT,
    spirit_cost INT,
    is_lineage INT,
    weapon_types_json TEXT,
    tags_json TEXT,
    raw_json TEXT
);

CREATE TABLE classes (
    id INT PRIMARY KEY,
    name TEXT,
    start_node_id INT
);

CREATE TABLE ascendancies (
    id TEXT PRIMARY KEY,
    class_id INT,
    class_name TEXT,
    name TEXT,
    start_node_id INT
);

CREATE TABLE passive_nodes (
    id INT PRIMARY KEY,
    name TEXT,
    node_type TEXT,
    ascendancy_name TEXT,
    is_weapon_set_eligible INT,
    stats_json TEXT,
    raw_json TEXT
);

CREATE TABLE passive_edges (
    src_id INT,
    dst_id INT,
    PRIMARY KEY (src_id, dst_id)
);

CREATE TABLE atlas_nodes (
    id INT PRIMARY KEY,
    name TEXT,
    node_type TEXT,
    category TEXT,
    stats_json TEXT
);

CREATE TABLE atlas_edges (
    src_id INT,
    dst_id INT,
    PRIMARY KEY (src_id, dst_id)
);

CREATE TABLE essences (
    id TEXT PRIMARY KEY,
    name TEXT,
    essence_type TEXT,
    tier_kind TEXT,
    tier_level INT,
    mods_by_slot_json TEXT
);

CREATE TABLE augments (
    id TEXT PRIMARY KEY,
    name TEXT,
    type_id TEXT,
    type_name TEXT,
    req_level INT,
    limit_text TEXT,
    categories_json TEXT
);

CREATE TABLE verisium_crafts (
    base_name TEXT,
    target_id TEXT,
    result_name TEXT,
    PRIMARY KEY (base_name, target_id)
);

CREATE TABLE liquid_emotions (
    id TEXT PRIMARY KEY,
    name TEXT,
    radius_jewel INT,
    tier_level INT,
    mods_json TEXT
);

CREATE TABLE crafting_omens (
    id TEXT PRIMARY KEY,
    name TEXT,
    target_currency TEXT,
    side_restriction TEXT,
    mechanics_rule TEXT,
    is_active_055 INT
);

CREATE TABLE desecration_mods (
    id TEXT PRIMARY KEY,
    mod_group TEXT,
    req_level INT,
    stat_text TEXT,
    weight_keys_json TEXT,
    weight_vals_json TEXT,
    tags_json TEXT
);

-- Secondary indexes for fast filtered lookups
CREATE INDEX idx_base_items_type ON base_items(item_type);
CREATE INDEX idx_uniques_name ON uniques(name);
CREATE INDEX idx_uniques_type ON uniques(item_type);
CREATE INDEX idx_mods_type_group ON mods(mod_type, mod_group);
CREATE INDEX idx_mods_family ON mods(mod_family);
CREATE INDEX idx_gems_kind_lineage ON gems(kind, is_lineage);
CREATE INDEX idx_gems_name ON gems(name);
CREATE INDEX idx_passive_nodes_asc_type ON passive_nodes(ascendancy_name, node_type);
CREATE INDEX idx_atlas_nodes_category ON atlas_nodes(category);
CREATE INDEX idx_essences_tier ON essences(tier_kind, tier_level);
CREATE INDEX idx_augments_type ON augments(type_id);
CREATE INDEX idx_verisium_base ON verisium_crafts(base_name);
CREATE INDEX idx_omens_active ON crafting_omens(is_active_055, target_currency);

-- FTS5 virtual tables for exact ID retrieval
CREATE VIRTUAL TABLE gems_fts USING fts5(
    id UNINDEXED,
    name,
    kind,
    tags,
    description
);

CREATE VIRTUAL TABLE mods_fts USING fts5(
    id UNINDEXED,
    mod_type,
    affix,
    mod_group,
    stat_text,
    tags
);

CREATE VIRTUAL TABLE uniques_fts USING fts5(
    id UNINDEXED,
    name,
    base_name,
    item_type,
    mods_text
);

CREATE VIRTUAL TABLE passive_nodes_fts USING fts5(
    id UNINDEXED,
    name,
    node_type,
    ascendancy_name,
    stats_text
);

CREATE VIRTUAL TABLE base_items_fts USING fts5(
    name,
    item_type,
    sub_type,
    implicit,
    tags
);

CREATE VIRTUAL TABLE atlas_nodes_fts USING fts5(
    id UNINDEXED,
    name,
    node_type,
    category,
    stats_text
);
"""


def run_pob_export(output_json: Path) -> dict[str, Any]:
    """Run export_pob_data.lua via headless LuaJIT and load the JSON payload."""
    pob_src = POB_DIR / "src"
    if not pob_src.exists():
        raise FileNotFoundError(f"PoB2 source directory not found: {pob_src}")

    env = os.environ.copy()
    env["LUA_PATH"] = "../runtime/lua/?.lua;../runtime/lua/?/init.lua;./?.lua;./?/init.lua;;"
    rel_script = os.path.relpath(EXPORT_LUA_SCRIPT, pob_src)

    cmd = ["luajit", rel_script, str(output_json.resolve())]
    res = subprocess.run(
        cmd,
        cwd=str(pob_src),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"export_pob_data.lua failed (exit {res.returncode}):\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    if res.stdout:
        for line in res.stdout.strip().splitlines()[-3:]:
            print(f"[pob-export] {line}")

    with output_json.open("r", encoding="utf-8") as f:
        return json.load(f)


def _clean_markup(text: str) -> str:
    """Clean PoE 2 tooltip bracket markup such as [Keyword|Display] -> Display."""
    cleaned = re.sub(r"\[[^|\]]+\|([^\]]+)\]", r"\1", text)
    cleaned = re.sub(r"\[([^\]]+)\]", r"\1", cleaned)
    return cleaned.strip()


def _parse_unique_block(category: str, raw_text: str) -> tuple[str, str, list[str]]:
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    idx = 0
    if idx < len(lines) and lines[idx].startswith("Rarity:"):
        idx += 1
    name = lines[idx] if idx < len(lines) else ""
    base_name = lines[idx + 1] if (idx + 1) < len(lines) else ""
    mods: list[str] = []
    for ln in lines[idx + 2 :]:
        if any(ln.startswith(p) for p in UNIQUE_META_PREFIXES):
            continue
        # Strip PoB2 inline metadata tags like {tags:life}{variant:3}
        mod_clean = re.sub(r"\{[^}]+\}", "", ln).strip()
        if mod_clean:
            mods.append(mod_clean)
    return name, base_name, mods


def _load_atlas_from_repoe(repoe_dir: Path) -> tuple[list[dict[str, Any]], list[tuple[int, int]], str]:
    atlas_path = repoe_dir / "data" / "passive_skill_trees" / "Atlas.json"
    if not atlas_path.exists():
        return [], [], "missing"

    with atlas_path.open("r", encoding="utf-8") as f:
        atlas = json.load(f)

    passives = atlas.get("passives", {})
    nodes: list[dict[str, Any]] = []
    valid_ids: set[int] = set()

    for key, p in passives.items():
        if not isinstance(p, dict):
            continue
        if p.get("is_icon_only"):
            continue
        nid = int(p.get("hash", key))
        valid_ids.add(nid)
        if p.get("is_atlas_root"):
            node_type = "Root"
        elif p.get("is_keystone"):
            node_type = "Keystone"
        elif p.get("is_notable"):
            node_type = "Notable"
        else:
            node_type = "Small"

        subtree = p.get("atlas_subtree")
        if isinstance(subtree, dict) and subtree.get("id"):
            category = str(subtree["id"])
        elif p.get("atlas_group"):
            category = str(p["atlas_group"])
        else:
            category = "Core"

        name = str(p.get("name") or p.get("id") or f"AtlasNode_{nid}")
        stat_text = [_clean_markup(str(s)) for s in (p.get("stat_text") or []) if str(s).strip()]

        nodes.append(
            {
                "id": nid,
                "name": name,
                "node_type": node_type,
                "category": category,
                "stats": stat_text,
            }
        )

    edge_set: set[tuple[int, int]] = set()
    for grp in atlas.get("groups", []):
        if not isinstance(grp, dict):
            continue
        for gp in grp.get("passives", []):
            if not isinstance(gp, dict) or "hash" not in gp:
                continue
            src = int(gp["hash"])
            if src not in valid_ids:
                continue
            for dst_raw in gp.get("connections", []):
                dst = int(dst_raw)
                if dst in valid_ids and dst != src:
                    a, b = (src, dst) if src < dst else (dst, src)
                    edge_set.add((a, b))

    return nodes, sorted(edge_set), f"poe2-repoe:{atlas_path.relative_to(WORKSPACE_ROOT)}"


def _load_augments_from_repoe_and_pob(
    repoe_dir: Path, pob_mods: list[dict[str, Any]]
) -> list[tuple[str, str, str, str, int, str, str]]:
    """Ingest vendor/poe2-repoe/data/augments.json + ModRunes.lua entries."""
    rows: list[tuple[str, str, str, str, int, str, str]] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()

    aug_path = repoe_dir / "data" / "augments.json"
    base_items_path = repoe_dir / "data" / "base_items.json"
    repoe_base_names: dict[str, str] = {}
    if base_items_path.exists():
        try:
            with base_items_path.open("r", encoding="utf-8") as f:
                bi = json.load(f)
            for k, v in bi.items():
                if isinstance(v, dict) and v.get("name"):
                    repoe_base_names[k] = str(v["name"])
        except (OSError, json.JSONDecodeError):
            pass

    if aug_path.exists():
        with aug_path.open("r", encoding="utf-8") as f:
            aug_data = json.load(f)
        for aug_id, entry in aug_data.items():
            if not isinstance(entry, dict):
                continue
            name = repoe_base_names.get(aug_id) or aug_id.rsplit("/", 1)[-1]
            type_id = str(entry.get("type_id") or "")
            type_name = _clean_markup(str(entry.get("type_name") or type_id))
            req_level = int(entry.get("required_level") or 0)
            limit_text = str(entry.get("limit") or "")
            raw_cats = entry.get("categories") or {}
            clean_cats: dict[str, Any] = {}
            for cat_name, cat_val in raw_cats.items():
                if isinstance(cat_val, dict):
                    st = [
                        _clean_markup(str(s))
                        for s in (cat_val.get("stat_text") or [])
                        if str(s).strip()
                    ]
                    clean_cats[str(cat_name)] = {
                        "stat_text": st,
                        "target": cat_val.get("target") or [],
                    }
            seen_ids.add(str(aug_id))
            seen_names.add(name.lower())
            rows.append(
                (
                    str(aug_id),
                    name,
                    type_id,
                    type_name,
                    req_level,
                    limit_text,
                    json.dumps(clean_cats, ensure_ascii=False),
                )
            )

    # Merge any Runes/SoulCores from PoB2 ModRunes.lua not already represented by name
    pob_runes_grouped: dict[str, dict[str, Any]] = {}
    for m in pob_mods:
        if m.get("mod_family") != "Runes":
            continue
        rname = str(m.get("mod_group") or "").strip()
        if not rname or rname.lower() in seen_names:
            continue
        slot = str(m.get("affix") or "All")
        g = pob_runes_grouped.setdefault(
            rname,
            {
                "type_id": str(m.get("mod_type") or "Rune"),
                "req_level": int(m.get("req_level") or 0),
                "categories": {},
            },
        )
        g["req_level"] = max(g["req_level"], int(m.get("req_level") or 0))
        g["categories"][slot] = {
            "stat_text": [str(s) for s in (m.get("stat_lines") or []) if str(s).strip()],
            "target": [slot],
        }

    for rname, info in sorted(pob_runes_grouped.items()):
        aid = f"pob_rune:{rname}"
        if aid in seen_ids:
            continue
        seen_ids.add(aid)
        rows.append(
            (
                aid,
                rname,
                info["type_id"],
                info["type_id"],
                info["req_level"],
                "",
                json.dumps(info["categories"], ensure_ascii=False),
            )
        )

    return rows


def _inspect_dat_schema(dat_schema_dir: Path) -> dict[str, str]:
    info: dict[str, str] = {}
    commit = _git_head(dat_schema_dir)
    if commit:
        info["dat_schema_commit"] = commit
    schema_min = dat_schema_dir / "schema.min.json"
    if schema_min.exists():
        try:
            with schema_min.open("r", encoding="utf-8") as f:
                s = json.load(f)
            info["dat_schema_tables"] = str(len(s.get("tables", [])))
        except (OSError, json.JSONDecodeError):
            pass
    poe2_gql_dir = dat_schema_dir / "dat-schema" / "poe2"
    if poe2_gql_dir.exists():
        gql_files = list(poe2_gql_dir.glob("*.gql"))
        info["dat_schema_poe2_gql_files"] = str(len(gql_files))
    return info


def build_database(
    db_path: Path | str = DEFAULT_DB_PATH,
    offline: bool = False,
    keep_export_json: Optional[Path] = None,
) -> dict[str, int]:
    """Export PoB2 + RePoE data and atomically build the SQLite + FTS5 database."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)

    if keep_export_json is not None:
        export_json_path = Path(keep_export_json)
        export_json_path.parent.mkdir(parents=True, exist_ok=True)
        pob_data = run_pob_export(export_json_path)
    else:
        with tempfile.TemporaryDirectory(prefix="craft2exile_pob_") as tmpdir:
            export_json_path = Path(tmpdir) / "pob_export.json"
            pob_data = run_pob_export(export_json_path)

    atlas_nodes, atlas_edges, atlas_source = _load_atlas_from_repoe(REPOE_DIR)
    dat_schema_info = _inspect_dat_schema(DAT_SCHEMA_DIR)

    pob_commit = _git_head(POB_DIR) or "unknown"
    repoe_version = get_repoe_version(REPOE_DIR) or "unknown"
    tree_version = pob_data.get("meta", {}).get("tree_version") or get_pob_tree_version(POB_DIR) or "0_5"
    live_patch = None if offline else fetch_latest_poe2_patch(timeout=3.0)[0]
    patch_version = live_patch or (repoe_version if repoe_version != "unknown" else tree_version)
    built_at = datetime.now(timezone.utc).isoformat()

    tmp_db = db_file.with_suffix(".db.tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    conn = sqlite3.connect(str(tmp_db))
    try:
        conn.execute("PRAGMA journal_mode=OFF;")
        conn.execute("PRAGMA synchronous=OFF;")
        conn.executescript(DDL_STATEMENTS)

        # 1. Meta
        meta_rows = {
            "patch_version": patch_version,
            "tree_version": tree_version,
            "pob_commit": pob_commit,
            "repoe_version": repoe_version,
            "atlas_source": atlas_source,
            "built_at": built_at,
            "schema_version": SCHEMA_VERSION,
            **dat_schema_info,
        }
        conn.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            sorted(meta_rows.items()),
        )

        # 2. Base items
        base_rows = []
        base_fts_rows = []
        seen_bases: set[str] = set()
        for b in pob_data.get("item_bases", []):
            name = str(b.get("name", "")).strip()
            if not name or name in seen_bases:
                continue
            seen_bases.add(name)
            tags = b.get("tags") or []
            base_rows.append(
                (
                    name,
                    str(b.get("item_type", "")),
                    str(b.get("sub_type", "")),
                    int(b.get("req_level", 0) or 0),
                    int(b.get("req_str", 0) or 0),
                    int(b.get("req_dex", 0) or 0),
                    int(b.get("req_int", 0) or 0),
                    json.dumps(tags, ensure_ascii=False),
                    str(b.get("implicit", "")),
                    int(b.get("socket_limit", 0) or 0),
                    json.dumps(b.get("raw", {}), ensure_ascii=False),
                )
            )
            base_fts_rows.append(
                (
                    name,
                    str(b.get("item_type", "")),
                    str(b.get("sub_type", "")),
                    str(b.get("implicit", "")),
                    " ".join(str(t) for t in tags),
                )
            )
        conn.executemany(
            """INSERT INTO base_items
               (name, item_type, sub_type, req_level, req_str, req_dex, req_int,
                tags_json, implicit, socket_limit, raw_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            base_rows,
        )
        conn.executemany(
            "INSERT INTO base_items_fts (name, item_type, sub_type, implicit, tags) VALUES (?, ?, ?, ?, ?)",
            base_fts_rows,
        )

        # 3. Uniques
        unique_rows = []
        unique_fts_rows = []
        seen_uniques: set[str] = set()
        for u in pob_data.get("uniques", []):
            cat = str(u.get("category", "other"))
            raw_text = str(u.get("raw_text", ""))
            uname, base_name, mods = _parse_unique_block(cat, raw_text)
            if not uname:
                continue
            uid = f"{cat}:{uname}"
            if uid in seen_uniques:
                uid = f"{cat}:{uname}:{u.get('index', len(seen_uniques))}"
            seen_uniques.add(uid)
            unique_rows.append(
                (
                    uid,
                    uname,
                    base_name,
                    cat,
                    raw_text,
                    json.dumps(mods, ensure_ascii=False),
                )
            )
            unique_fts_rows.append((uid, uname, base_name, cat, " ".join(mods)))
        conn.executemany(
            """INSERT INTO uniques (id, name, base_name, item_type, raw_text, mods_json)
               VALUES (?, ?, ?, ?, ?, ?)""",
            unique_rows,
        )
        conn.executemany(
            "INSERT INTO uniques_fts (id, name, base_name, item_type, mods_text) VALUES (?, ?, ?, ?, ?)",
            unique_fts_rows,
        )

        # 4. Mods
        mod_rows = []
        mod_fts_rows = []
        seen_mods: set[str] = set()
        for m in pob_data.get("mods", []):
            mid = str(m.get("id", "")).strip()
            family = str(m.get("mod_family", "Item"))
            if not mid:
                continue
            if mid in seen_mods:
                mid = f"{family}:{mid}"
                if mid in seen_mods:
                    continue
            seen_mods.add(mid)
            stat_lines = m.get("stat_lines") or []
            stat_text = "\n".join(str(s) for s in stat_lines if str(s).strip())
            wkeys = m.get("weight_keys") or []
            wvals = m.get("weight_vals") or []
            mtags = m.get("tags") or []
            mod_rows.append(
                (
                    mid,
                    str(m.get("mod_type", "")),
                    str(m.get("affix", "")),
                    str(m.get("mod_group", "")),
                    family,
                    int(m.get("req_level", 0) or 0),
                    stat_text,
                    json.dumps(wkeys, ensure_ascii=False),
                    json.dumps(wvals, ensure_ascii=False),
                    json.dumps(mtags, ensure_ascii=False),
                )
            )
            mod_fts_rows.append(
                (
                    mid,
                    str(m.get("mod_type", "")),
                    str(m.get("affix", "")),
                    str(m.get("mod_group", "")),
                    stat_text,
                    " ".join(str(t) for t in mtags),
                )
            )
        conn.executemany(
            """INSERT INTO mods
               (id, mod_type, affix, mod_group, mod_family, req_level, stat_text,
                weight_keys_json, weight_vals_json, tags_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            mod_rows,
        )
        conn.executemany(
            "INSERT INTO mods_fts (id, mod_type, affix, mod_group, stat_text, tags) VALUES (?, ?, ?, ?, ?, ?)",
            mod_fts_rows,
        )

        # 5. Gems
        gem_rows = []
        gem_fts_rows = []
        seen_gems: set[str] = set()
        for g in pob_data.get("gems", []):
            gid = str(g.get("id", "")).strip()
            if not gid or gid in seen_gems:
                continue
            seen_gems.add(gid)
            wtypes = g.get("weapon_types") or []
            gtags = g.get("tags") or []
            gem_rows.append(
                (
                    gid,
                    str(g.get("name", "")),
                    str(g.get("kind", "skill")),
                    int(g.get("req_str", 0) or 0),
                    int(g.get("req_dex", 0) or 0),
                    int(g.get("req_int", 0) or 0),
                    int(g.get("spirit_cost", 0) or 0),
                    int(g.get("is_lineage", 0) or 0),
                    json.dumps(wtypes, ensure_ascii=False),
                    json.dumps(gtags, ensure_ascii=False),
                    json.dumps(g, ensure_ascii=False),
                )
            )
            gem_fts_rows.append(
                (
                    gid,
                    str(g.get("name", "")),
                    str(g.get("kind", "skill")),
                    " ".join(str(t) for t in gtags),
                    str(g.get("description", "")),
                )
            )
        conn.executemany(
            """INSERT INTO gems
               (id, name, kind, req_str, req_dex, req_int, spirit_cost, is_lineage,
                weapon_types_json, tags_json, raw_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            gem_rows,
        )
        conn.executemany(
            "INSERT INTO gems_fts (id, name, kind, tags, description) VALUES (?, ?, ?, ?, ?)",
            gem_fts_rows,
        )

        # 6. Classes & Ascendancies
        class_rows = [
            (int(c["id"]), str(c["name"]), int(c.get("start_node_id", 0) or 0))
            for c in pob_data.get("classes", [])
        ]
        conn.executemany(
            "INSERT OR REPLACE INTO classes (id, name, start_node_id) VALUES (?, ?, ?)",
            class_rows,
        )

        asc_rows = [
            (
                str(a["id"]),
                int(a["class_id"]),
                str(a["class_name"]),
                str(a["name"]),
                int(a.get("start_node_id", 0) or 0),
            )
            for a in pob_data.get("ascendancies", [])
        ]
        conn.executemany(
            """INSERT OR REPLACE INTO ascendancies
               (id, class_id, class_name, name, start_node_id)
               VALUES (?, ?, ?, ?, ?)""",
            asc_rows,
        )

        # 7. Passive nodes & edges
        pnode_rows = []
        pnode_fts_rows = []
        valid_pnodes: set[int] = set()
        for n in pob_data.get("passive_nodes", []):
            nid = int(n["id"])
            if nid in valid_pnodes:
                continue
            valid_pnodes.add(nid)
            stats = n.get("stats") or []
            pnode_rows.append(
                (
                    nid,
                    str(n.get("name", "")),
                    str(n.get("node_type", "Normal")),
                    str(n.get("ascendancy_name", "")),
                    int(n.get("is_weapon_set_eligible", 0) or 0),
                    json.dumps(stats, ensure_ascii=False),
                    json.dumps(n.get("raw", {}), ensure_ascii=False),
                )
            )
            pnode_fts_rows.append(
                (
                    nid,
                    str(n.get("name", "")),
                    str(n.get("node_type", "Normal")),
                    str(n.get("ascendancy_name", "")),
                    " ".join(str(s) for s in stats),
                )
            )
        conn.executemany(
            """INSERT INTO passive_nodes
               (id, name, node_type, ascendancy_name, is_weapon_set_eligible, stats_json, raw_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            pnode_rows,
        )
        conn.executemany(
            """INSERT INTO passive_nodes_fts (id, name, node_type, ascendancy_name, stats_text)
               VALUES (?, ?, ?, ?, ?)""",
            pnode_fts_rows,
        )

        pedge_rows = []
        for e in pob_data.get("passive_edges", []):
            if len(e) == 2:
                a, b = int(e[0]), int(e[1])
                if a in valid_pnodes and b in valid_pnodes:
                    pedge_rows.append((a, b))
        conn.executemany(
            "INSERT OR IGNORE INTO passive_edges (src_id, dst_id) VALUES (?, ?)",
            pedge_rows,
        )

        # 8. Atlas nodes & edges (strictly separate from character combat passive tree)
        anode_rows = []
        anode_fts_rows = []
        for an in atlas_nodes:
            anode_rows.append(
                (
                    int(an["id"]),
                    str(an["name"]),
                    str(an["node_type"]),
                    str(an["category"]),
                    json.dumps(an["stats"], ensure_ascii=False),
                )
            )
            anode_fts_rows.append(
                (
                    int(an["id"]),
                    str(an["name"]),
                    str(an["node_type"]),
                    str(an["category"]),
                    " ".join(an["stats"]),
                )
            )
        conn.executemany(
            "INSERT INTO atlas_nodes (id, name, node_type, category, stats_json) VALUES (?, ?, ?, ?, ?)",
            anode_rows,
        )
        conn.executemany(
            "INSERT INTO atlas_nodes_fts (id, name, node_type, category, stats_text) VALUES (?, ?, ?, ?, ?)",
            anode_fts_rows,
        )
        conn.executemany(
            "INSERT OR IGNORE INTO atlas_edges (src_id, dst_id) VALUES (?, ?)",
            atlas_edges,
        )

        # 9. Crafting tables: essences, augments, verisium_crafts, liquid_emotions,
        #    crafting_omens, desecration_mods
        essence_rows = [
            (
                str(e["id"]),
                str(e.get("name", "")),
                str(e.get("essence_type", "")),
                str(e.get("tier_kind", "Normal")),
                int(e.get("tier_level", 0) or 0),
                json.dumps(e.get("mods_by_slot") or {}, ensure_ascii=False),
            )
            for e in pob_data.get("essences", [])
            if e.get("id")
        ]
        conn.executemany(
            """INSERT OR REPLACE INTO essences
               (id, name, essence_type, tier_kind, tier_level, mods_by_slot_json)
               VALUES (?, ?, ?, ?, ?, ?)""",
            essence_rows,
        )

        augment_rows = _load_augments_from_repoe_and_pob(
            REPOE_DIR, pob_data.get("mods", [])
        )
        conn.executemany(
            """INSERT OR REPLACE INTO augments
               (id, name, type_id, type_name, req_level, limit_text, categories_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            augment_rows,
        )

        verisium_rows = [
            (
                str(v["base_name"]),
                str(v["target_id"]),
                str(v.get("result_name", "")),
            )
            for v in pob_data.get("verisium_crafts", [])
            if v.get("base_name") and v.get("target_id")
        ]
        conn.executemany(
            """INSERT OR REPLACE INTO verisium_crafts (base_name, target_id, result_name)
               VALUES (?, ?, ?)""",
            verisium_rows,
        )

        emotion_rows = [
            (
                str(em["id"]),
                str(em.get("name", "")),
                int(em.get("radius_jewel", 0) or 0),
                int(em.get("tier_level", 0) or 0),
                json.dumps(em.get("mods") or {}, ensure_ascii=False),
            )
            for em in pob_data.get("liquid_emotions", [])
            if em.get("id")
        ]
        conn.executemany(
            """INSERT OR REPLACE INTO liquid_emotions
               (id, name, radius_jewel, tier_level, mods_json)
               VALUES (?, ?, ?, ?, ?)""",
            emotion_rows,
        )

        conn.executemany(
            """INSERT OR REPLACE INTO crafting_omens
               (id, name, target_currency, side_restriction, mechanics_rule, is_active_055)
               VALUES (?, ?, ?, ?, ?, ?)""",
            CANONICAL_CRAFTING_OMENS,
        )

        desecration_rows = []
        seen_desec: set[str] = set()
        for dm in pob_data.get("desecration_mods", []):
            dmid = str(dm.get("id", "")).strip()
            if not dmid or dmid in seen_desec:
                continue
            seen_desec.add(dmid)
            stat_text = "\n".join(
                str(s) for s in (dm.get("stat_lines") or []) if str(s).strip()
            )
            desecration_rows.append(
                (
                    dmid,
                    str(dm.get("mod_group", "")),
                    int(dm.get("req_level", 0) or 0),
                    stat_text,
                    json.dumps(dm.get("weight_keys") or [], ensure_ascii=False),
                    json.dumps(dm.get("weight_vals") or [], ensure_ascii=False),
                    json.dumps(dm.get("tags") or [], ensure_ascii=False),
                )
            )
        conn.executemany(
            """INSERT OR REPLACE INTO desecration_mods
               (id, mod_group, req_level, stat_text, weight_keys_json, weight_vals_json, tags_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            desecration_rows,
        )

        conn.commit()
        conn.execute("PRAGMA journal_mode=DELETE;")
        conn.execute("ANALYZE;")
        conn.commit()

        counts = {
            "base_items": len(base_rows),
            "uniques": len(unique_rows),
            "mods": len(mod_rows),
            "gems": len(gem_rows),
            "classes": len(class_rows),
            "ascendancies": len(asc_rows),
            "passive_nodes": len(pnode_rows),
            "passive_edges": len(pedge_rows),
            "atlas_nodes": len(anode_rows),
            "atlas_edges": len(atlas_edges),
            "essences": len(essence_rows),
            "augments": len(augment_rows),
            "verisium_crafts": len(verisium_rows),
            "liquid_emotions": len(emotion_rows),
            "crafting_omens": len(CANONICAL_CRAFTING_OMENS),
            "desecration_mods": len(desecration_rows),
        }
    finally:
        conn.close()

    tmp_db.replace(db_file)
    print(f"[build_db] Built {db_file} (patch={patch_version}, tree={tree_version}):")
    for k, v in counts.items():
        print(f"  {k:16s}: {v}")
    return counts


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build Craft2Exile PoE 2 SQLite + FTS5 database."
    )
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip remote GGG patch lookup and stamp from local vendor versions.",
    )
    parser.add_argument(
        "--keep-export-json",
        type=Path,
        default=None,
        help="Optional path to keep intermediate PoB2 JSON export.",
    )
    args = parser.parse_args(argv)
    build_database(
        db_path=args.db_path,
        offline=args.offline,
        keep_export_json=args.keep_export_json,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
