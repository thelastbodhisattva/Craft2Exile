"""Read-only SQLite + FTS5 query interface for Craft2Exile's PoE 2 database."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Literal, Optional

from craft2exile.ingest.manifest import DEFAULT_DB_PATH as _REPO_DB_PATH


def _resolve_default_db_path() -> Path:
    env_path = os.environ.get("CRAFT2EXILE_DB_PATH")
    if env_path:
        return Path(env_path)
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            frozen_db = Path(meipass) / "data" / "craft2exile.db"
            if frozen_db.exists():
                return frozen_db
        exe_db = Path(sys.executable).resolve().parent / "data" / "craft2exile.db"
        if exe_db.exists():
            return exe_db
    return _REPO_DB_PATH


DEFAULT_DB_PATH = _resolve_default_db_path()


def _fts_query(raw: str) -> str:
    """Convert arbitrary user search text into a safe FTS5 MATCH expression."""
    tokens = re.findall(r"[A-Za-z0-9_]+", raw.strip())
    if not tokens:
        return ""
    return " ".join(f'"{t}"*' for t in tokens)


def _decode_json_fields(row: dict[str, Any], fields: tuple[str, ...]) -> dict[str, Any]:
    out = dict(row)
    for f in fields:
        if f in out and isinstance(out[f], str):
            try:
                out[f[:-5] if f.endswith("_json") else f] = json.loads(out[f])
            except json.JSONDecodeError:
                out[f[:-5] if f.endswith("_json") else f] = []
    return out


class Craft2ExileDB:
    """Read-only query API over data/craft2exile.db."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else _resolve_default_db_path()
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Craft2Exile DB not found at {self.db_path}. "
                "Run `python -m craft2exile.ingest.build_db` first."
            )
        self._conn = sqlite3.connect(
            f"file:{self.db_path.resolve()}?mode=ro", uri=True, check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Craft2ExileDB":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def get_meta(self) -> dict[str, str]:
        rows = self._conn.execute("SELECT key, value FROM meta").fetchall()
        return {str(r["key"]): str(r["value"]) for r in rows}

    def table_counts(self) -> dict[str, int]:
        tables = (
            "base_items",
            "uniques",
            "mods",
            "gems",
            "classes",
            "ascendancies",
            "passive_nodes",
            "passive_edges",
            "atlas_nodes",
            "atlas_edges",
            "essences",
            "augments",
            "verisium_crafts",
            "liquid_emotions",
            "crafting_omens",
            "desecration_mods",
        )
        existing = {
            str(r[0])
            for r in self._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        return {
            t: int(self._conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
            for t in tables
            if t in existing
        }

    # --- Point lookups ---

    def get_gem(self, gem_id_or_name: str) -> Optional[dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM gems WHERE id = ? OR lower(name) = lower(?) LIMIT 1",
            (gem_id_or_name, gem_id_or_name),
        ).fetchone()
        if not row:
            return None
        return _decode_json_fields(
            dict(row), ("weapon_types_json", "tags_json", "raw_json")
        )

    def get_base_item(self, name: str) -> Optional[dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM base_items WHERE name = ? OR lower(name) = lower(?) LIMIT 1",
            (name, name),
        ).fetchone()
        if not row:
            return None
        return _decode_json_fields(dict(row), ("tags_json", "raw_json"))

    def get_unique(self, id_or_name: str) -> Optional[dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM uniques WHERE id = ? OR lower(name) = lower(?) LIMIT 1",
            (id_or_name, id_or_name),
        ).fetchone()
        if not row:
            return None
        return _decode_json_fields(dict(row), ("mods_json",))

    def get_mod(self, mod_id: str) -> Optional[dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM mods WHERE id = ? LIMIT 1",
            (mod_id,),
        ).fetchone()
        if not row:
            return None
        return _decode_json_fields(
            dict(row), ("weight_keys_json", "weight_vals_json", "tags_json")
        )

    # --- FTS5 searches ---

    def search_gems(
        self,
        query: str,
        kind: Optional[str] = None,
        is_lineage: Optional[bool] = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        match = _fts_query(query)
        clauses: list[str] = []
        params: list[Any] = []
        if match:
            sql = """
                SELECT g.*
                FROM gems_fts f
                JOIN gems g ON g.id = f.id
                WHERE gems_fts MATCH ?
            """
            params.append(match)
        else:
            sql = "SELECT g.* FROM gems g WHERE 1=1"

        if kind is not None:
            clauses.append("g.kind = ?")
            params.append(kind)
        if is_lineage is not None:
            clauses.append("g.is_lineage = ?")
            params.append(1 if is_lineage else 0)

        if clauses:
            sql += " AND " + " AND ".join(clauses)
        if match:
            sql += " ORDER BY bm25(gems_fts), g.name LIMIT ?"
        else:
            sql += " ORDER BY g.name LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [
            _decode_json_fields(dict(r), ("weapon_types_json", "tags_json", "raw_json"))
            for r in rows
        ]

    def search_uniques(
        self,
        query: str,
        item_type: Optional[str] = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        match = _fts_query(query)
        params: list[Any] = []
        if match:
            sql = """
                SELECT u.*
                FROM uniques_fts f
                JOIN uniques u ON u.id = f.id
                WHERE uniques_fts MATCH ?
            """
            params.append(match)
        else:
            sql = "SELECT u.* FROM uniques u WHERE 1=1"

        if item_type is not None:
            sql += " AND lower(u.item_type) = lower(?)"
            params.append(item_type)
        if match:
            sql += " ORDER BY bm25(uniques_fts), u.name LIMIT ?"
        else:
            sql += " ORDER BY u.name LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [_decode_json_fields(dict(r), ("mods_json",)) for r in rows]

    def search_mods(
        self,
        query: str,
        mod_type: Optional[str] = None,
        mod_group: Optional[str] = None,
        mod_family: Optional[str] = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        match = _fts_query(query)
        params: list[Any] = []
        if match:
            sql = """
                SELECT m.*
                FROM mods_fts f
                JOIN mods m ON m.id = f.id
                WHERE mods_fts MATCH ?
            """
            params.append(match)
        else:
            sql = "SELECT m.* FROM mods m WHERE 1=1"

        if mod_type is not None:
            sql += " AND lower(m.mod_type) = lower(?)"
            params.append(mod_type)
        if mod_group is not None:
            sql += " AND m.mod_group = ?"
            params.append(mod_group)
        if mod_family is not None:
            sql += " AND m.mod_family = ?"
            params.append(mod_family)

        if match:
            sql += " ORDER BY bm25(mods_fts), m.req_level DESC LIMIT ?"
        else:
            sql += " ORDER BY m.req_level DESC, m.id LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [
            _decode_json_fields(
                dict(r), ("weight_keys_json", "weight_vals_json", "tags_json")
            )
            for r in rows
        ]

    def search_passives(
        self,
        query: str,
        node_type: Optional[str] = None,
        ascendancy_name: Optional[str] = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        match = _fts_query(query)
        params: list[Any] = []
        if match:
            sql = """
                SELECT p.*
                FROM passive_nodes_fts f
                JOIN passive_nodes p ON p.id = f.id
                WHERE passive_nodes_fts MATCH ?
            """
            params.append(match)
        else:
            sql = "SELECT p.* FROM passive_nodes p WHERE 1=1"

        if node_type is not None:
            sql += " AND lower(p.node_type) = lower(?)"
            params.append(node_type)
        if ascendancy_name is not None:
            sql += " AND lower(p.ascendancy_name) = lower(?)"
            params.append(ascendancy_name)

        if match:
            sql += " ORDER BY bm25(passive_nodes_fts), p.name LIMIT ?"
        else:
            sql += " ORDER BY p.name LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [_decode_json_fields(dict(r), ("stats_json", "raw_json")) for r in rows]

    def search_base_items(
        self,
        query: str,
        item_type: Optional[str] = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        match = _fts_query(query)
        params: list[Any] = []
        if match:
            sql = """
                SELECT b.*
                FROM base_items_fts f
                JOIN base_items b ON b.name = f.name
                WHERE base_items_fts MATCH ?
            """
            params.append(match)
        else:
            sql = "SELECT b.* FROM base_items b WHERE 1=1"

        if item_type is not None:
            sql += " AND lower(b.item_type) = lower(?)"
            params.append(item_type)

        if match:
            sql += " ORDER BY bm25(base_items_fts), b.req_level DESC LIMIT ?"
        else:
            sql += " ORDER BY b.req_level DESC, b.name LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [_decode_json_fields(dict(r), ("tags_json", "raw_json")) for r in rows]

    def search_atlas(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        match = _fts_query(query)
        params: list[Any] = []
        if match:
            sql = """
                SELECT a.*
                FROM atlas_nodes_fts f
                JOIN atlas_nodes a ON a.id = f.id
                WHERE atlas_nodes_fts MATCH ?
            """
            params.append(match)
        else:
            sql = "SELECT a.* FROM atlas_nodes a WHERE 1=1"

        if category is not None:
            sql += " AND lower(a.category) = lower(?)"
            params.append(category)

        if match:
            sql += " ORDER BY bm25(atlas_nodes_fts), a.name LIMIT ?"
        else:
            sql += " ORDER BY a.name LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [_decode_json_fields(dict(r), ("stats_json",)) for r in rows]

    # --- Graph data loaders ---

    def get_passive_graph_data(self) -> dict[str, Any]:
        """Return classes, ascendancies, passive nodes, and edges for graph solvers."""
        classes = [
            dict(r)
            for r in self._conn.execute(
                "SELECT id, name, start_node_id FROM classes ORDER BY id"
            ).fetchall()
        ]
        ascendancies = [
            dict(r)
            for r in self._conn.execute(
                "SELECT id, class_id, class_name, name, start_node_id FROM ascendancies ORDER BY class_id, name"
            ).fetchall()
        ]
        nodes = {
            int(r["id"]): _decode_json_fields(dict(r), ("stats_json", "raw_json"))
            for r in self._conn.execute("SELECT * FROM passive_nodes").fetchall()
        }
        edges = [
            (int(r["src_id"]), int(r["dst_id"]))
            for r in self._conn.execute("SELECT src_id, dst_id FROM passive_edges").fetchall()
        ]
        return {
            "classes": classes,
            "ascendancies": ascendancies,
            "nodes": nodes,
            "edges": edges,
        }

    def get_atlas_graph_data(self) -> dict[str, Any]:
        """Return Atlas Skill Tree nodes and edges (isolated from character combat)."""
        nodes = {
            int(r["id"]): _decode_json_fields(dict(r), ("stats_json",))
            for r in self._conn.execute("SELECT * FROM atlas_nodes").fetchall()
        }
        edges = [
            (int(r["src_id"]), int(r["dst_id"]))
            for r in self._conn.execute("SELECT src_id, dst_id FROM atlas_edges").fetchall()
        ]
        return {
            "nodes": nodes,
            "edges": edges,
        }

    # --- Crafting & Spawn-Weight Pool Queries ---

    @staticmethod
    def _eval_spawn_weight(
        base_tags: set[str], weight_keys: list[str], weight_vals: list[int]
    ) -> int:
        """PoE ordered first-match tag spawn-weight lookup."""
        for k, v in zip(weight_keys, weight_vals):
            if str(k) in base_tags:
                try:
                    return int(v)
                except (TypeError, ValueError):
                    return 0
        return 0

    def get_legal_mod_pool(
        self,
        base_name: str,
        affix_side: Literal["Prefix", "Suffix"],
        item_level: int,
        min_mod_level: int = 1,
        excluded_groups: Optional[set[str]] = None,
    ) -> list[dict[str, Any]]:
        """Return legal craftable Prefix/Suffix mods with positive integer weights."""
        base = self.get_base_item(base_name)
        if not base:
            return []
        base_tags = set(str(t) for t in (base.get("tags") or []))
        base_tags.add("default")
        excl = excluded_groups or set()

        rows = self._conn.execute(
            """
            SELECT id, mod_group, req_level, stat_text, affix,
                   weight_keys_json, weight_vals_json, tags_json
            FROM mods
            WHERE mod_family = 'Item'
              AND mod_type = ?
              AND req_level >= ?
              AND req_level <= ?
            ORDER BY mod_group, req_level, id
            """,
            (affix_side, int(min_mod_level), int(item_level)),
        ).fetchall()

        pool: list[dict[str, Any]] = []
        for r in rows:
            mgroup = str(r["mod_group"] or "")
            if mgroup and mgroup in excl:
                continue
            try:
                wkeys = json.loads(r["weight_keys_json"] or "[]")
                wvals = json.loads(r["weight_vals_json"] or "[]")
            except json.JSONDecodeError:
                continue
            w = self._eval_spawn_weight(base_tags, wkeys, wvals)
            if w > 0:
                pool.append(
                    {
                        "id": str(r["id"]),
                        "mod_group": mgroup,
                        "req_level": int(r["req_level"] or 0),
                        "weight": int(w),
                        "stat_text": str(r["stat_text"] or ""),
                        "affix": str(r["affix"] or ""),
                        "tags": json.loads(r["tags_json"] or "[]"),
                    }
                )
        return pool

    def get_essences(
        self,
        item_type: Optional[str] = None,
        tier_kind: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM essences WHERE 1=1"
        params: list[Any] = []
        if tier_kind is not None:
            sql += " AND lower(tier_kind) = lower(?)"
            params.append(tier_kind)
        sql += " ORDER BY tier_level DESC, name"
        rows = self._conn.execute(sql, params).fetchall()
        out = []
        for r in rows:
            item = _decode_json_fields(dict(r), ("mods_by_slot_json",))
            mods_by_slot = item.get("mods_by_slot") or {}
            if item_type is not None:
                if item_type not in mods_by_slot:
                    continue
            out.append(item)
        return out

    def get_augments(
        self,
        category: Optional[str] = None,
        type_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM augments WHERE 1=1"
        params: list[Any] = []
        if type_id is not None:
            sql += " AND lower(type_id) = lower(?)"
            params.append(type_id)
        sql += " ORDER BY req_level DESC, name"
        rows = self._conn.execute(sql, params).fetchall()
        out = []
        cat_lower = category.lower() if category else None
        for r in rows:
            item = _decode_json_fields(dict(r), ("categories_json",))
            cats = item.get("categories") or {}
            if cat_lower is not None:
                matched = False
                for k, v in cats.items():
                    if k.lower() == cat_lower or cat_lower in k.lower():
                        matched = True
                        break
                    targets = v.get("target") or [] if isinstance(v, dict) else []
                    if any(cat_lower in str(t).lower() for t in targets):
                        matched = True
                        break
                if not matched:
                    continue
            out.append(item)
        return out

    def get_verisium_crafts(self, base_name: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT base_name, target_id, result_name FROM verisium_crafts WHERE lower(base_name) = lower(?) ORDER BY result_name",
            (base_name,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_liquid_emotions(
        self, radius_jewel: Optional[bool] = None
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM liquid_emotions WHERE 1=1"
        params: list[Any] = []
        if radius_jewel is not None:
            sql += " AND radius_jewel = ?"
            params.append(1 if radius_jewel else 0)
        sql += " ORDER BY tier_level DESC, name"
        rows = self._conn.execute(sql, params).fetchall()
        return [_decode_json_fields(dict(r), ("mods_json",)) for r in rows]

    def get_crafting_omens(self, active_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM crafting_omens"
        if active_only:
            sql += " WHERE is_active_055 = 1"
        sql += " ORDER BY target_currency, name"
        return [dict(r) for r in self._conn.execute(sql).fetchall()]

    def get_desecration_mods(
        self,
        base_name: Optional[str] = None,
        item_level: int = 100,
        excluded_groups: Optional[set[str]] = None,
    ) -> list[dict[str, Any]]:
        base_tags: Optional[set[str]] = None
        if base_name is not None:
            base = self.get_base_item(base_name)
            if not base:
                return []
            base_tags = set(str(t) for t in (base.get("tags") or []))
            base_tags.add("default")
        excl = excluded_groups or set()
        rows = self._conn.execute(
            """
            SELECT id, mod_group, req_level, stat_text,
                   weight_keys_json, weight_vals_json, tags_json
            FROM desecration_mods
            WHERE req_level <= ?
            ORDER BY mod_group, req_level, id
            """,
            (int(item_level),),
        ).fetchall()
        out = []
        for r in rows:
            mgroup = str(r["mod_group"] or "")
            if mgroup and mgroup in excl:
                continue
            wkeys = json.loads(r["weight_keys_json"] or "[]")
            wvals = json.loads(r["weight_vals_json"] or "[]")
            if base_tags is not None:
                w = self._eval_spawn_weight(base_tags, wkeys, wvals)
                if w <= 0:
                    continue
            else:
                w = max([int(v) for v in wvals if int(v) > 0], default=1)
            out.append(
                {
                    "id": str(r["id"]),
                    "mod_group": mgroup,
                    "req_level": int(r["req_level"] or 0),
                    "weight": int(w),
                    "stat_text": str(r["stat_text"] or ""),
                    "tags": json.loads(r["tags_json"] or "[]"),
                }
            )
        return out
