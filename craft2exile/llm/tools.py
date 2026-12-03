"""Strict OpenAI-format tool schemas and deterministic SQLite/PoB2 handlers for Craft2Exile."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Optional

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.planner.planner import (
    Craft2ExilePlanner,
    _mod_spawns_on_base,
    _render_mod_range,
)
from craft2exile.pob.client import Pob2Client
from craft2exile.schemas import (
    AtlasProfile,
    BuildSpec,
    GemGroupSpec,
    GemSelection,
    ItemSpec,
    ModSelection,
    PassiveAllocation,
    ValidationViolation,
    VerifiedBuildReport,
)
from craft2exile.solver.poe1_guard import scan_text_for_hallucinations
from craft2exile.solver.tree_solver import (
    MAX_ASCENDANCY_POINTS,
    max_passive_points_for_level,
)
from craft2exile.solver.validator import validate_build

MANDATORY_ARMOUR_JEWELLERY_SLOTS = (
    "Body Armour",
    "Helmet",
    "Gloves",
    "Boots",
    "Amulet",
    "Ring 1",
    "Ring 2",
    "Belt",
)


def get_openai_tool_schemas() -> list[dict[str, Any]]:
    """Return strict OpenAI-compatible JSON Schema tool definitions."""
    return [
        {
            "type": "function",
            "function": {
                "name": "list_classes_and_ascendancies",
                "description": (
                    "List all valid Path of Exile 2 base classes and their canonical Ascendancy names."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_gems",
                "description": (
                    "Search canonical PoE 2 active skills, support gems, spirit gems, and Lineage Support gems "
                    "in the patch-stamped SQLite database."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search query (gem name, damage type, weapon, or mechanic).",
                        },
                        "kind": {
                            "type": "string",
                            "enum": ["skill", "support", "spirit", "lineage_support"],
                            "description": "Optional gem category filter.",
                        },
                        "is_lineage": {
                            "type": "boolean",
                            "description": "Optional filter for Lineage Support gems.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 30,
                            "default": 12,
                        },
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_uniques",
                "description": "Search canonical PoE 2 Unique items by name, stat text, or item type.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search query (unique name, base type, or stat phrase).",
                        },
                        "item_type": {
                            "type": "string",
                            "description": "Optional item category filter (e.g. 'staff', 'gloves', 'amulet').",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 25,
                            "default": 10,
                        },
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_base_items",
                "description": "Search canonical PoE 2 equipment base items by name, item type, or sub-type.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search query (base name, weapon/armour type, or tag).",
                        },
                        "item_type": {
                            "type": "string",
                            "description": "Optional item type (e.g. 'Staff', 'Crossbow', 'Bow', 'Body Armour', 'Ring').",
                        },
                        "sub_type": {
                            "type": "string",
                            "description": "Optional sub-type (e.g. 'Warstaff', 'Evasion/Energy Shield').",
                        },
                        "max_req_level": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 100,
                            "default": 80,
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 25,
                            "default": 10,
                        },
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_mods",
                "description": (
                    "Search legal PoE 2 crafting affixes (Prefix or Suffix) filtered to a base item's tags "
                    "and item level."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Stat text or affix keyword (e.g. 'physical damage', 'maximum life', 'spirit').",
                        },
                        "mod_type": {
                            "type": "string",
                            "enum": ["Prefix", "Suffix"],
                            "description": "Affix slot type: Prefix or Suffix.",
                        },
                        "base_name": {
                            "type": "string",
                            "description": "Optional canonical base item name to filter to legal spawn weights.",
                        },
                        "item_level": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 100,
                            "default": 82,
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 30,
                            "default": 12,
                        },
                    },
                    "required": ["query", "mod_type"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_passives",
                "description": "Search canonical PoE 2 Passive Skill Tree and Ascendancy nodes.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Stat or node name search query (empty string lists all matching filters).",
                        },
                        "node_type": {
                            "type": "string",
                            "enum": ["Notable", "Keystone", "Normal"],
                            "default": "Notable",
                        },
                        "ascendancy_name": {
                            "type": "string",
                            "description": "Optional Ascendancy name to list Ascendancy nodes.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 30,
                            "default": 12,
                        },
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_atlas",
                "description": "Search PoE 2 Endgame Atlas Skill Tree nodes (isolated from character combat math).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Endgame mechanic or reward keyword (e.g. 'boss', 'breach', 'delirium', 'waystone').",
                        },
                        "category": {
                            "type": "string",
                            "description": "Optional Atlas subtree category filter.",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 25,
                            "default": 10,
                        },
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "propose_and_verify_build",
                "description": (
                    "Submit a complete structured build hypothesis using canonical IDs from the database tools. "
                    "Solves connected passive/ascendancy trees, validates all PoE 2 crafting/gem/Lineage rules, "
                    "evaluates in headless PathOfBuilding-PoE2, verifies 0.0% round-trip stat drift, and runs "
                    "live single-slot ablations. If violations occur, returns structured errors for self-correction."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "Concise build title.",
                        },
                        "class_name": {
                            "type": "string",
                            "description": "Canonical PoE 2 base class name.",
                        },
                        "ascendancy_name": {
                            "type": "string",
                            "description": "Canonical PoE 2 Ascendancy name matching class_name.",
                        },
                        "target_notable_ids": {
                            "type": "array",
                            "items": {"type": "integer"},
                            "description": "Main passive tree Notable/Keystone node IDs to connect.",
                        },
                        "ascendancy_notable_ids": {
                            "type": "array",
                            "items": {"type": "integer"},
                            "description": "Ascendancy Notable node IDs to allocate (within 8-point cap).",
                        },
                        "weapon_set_swap": {
                            "type": "boolean",
                            "default": False,
                            "description": "Whether the build uses Weapon Set I/II swap nodes and swap weapons.",
                        },
                        "items": {
                            "type": "array",
                            "description": (
                                "Equipped items using canonical Unique names or Rare base names + legal mod IDs. "
                                "Include Weapon 1 and key Uniques/Rares; omitted armour/jewellery slots are "
                                "safely filled with legal craftable Rares."
                            ),
                            "items": {
                                "type": "object",
                                "properties": {
                                    "slot": {
                                        "type": "string",
                                        "enum": [
                                            "Weapon 1",
                                            "Weapon 2",
                                            "Weapon 1 Swap",
                                            "Weapon 2 Swap",
                                            "Helmet",
                                            "Body Armour",
                                            "Gloves",
                                            "Boots",
                                            "Amulet",
                                            "Ring 1",
                                            "Ring 2",
                                            "Belt",
                                        ],
                                    },
                                    "rarity": {
                                        "type": "string",
                                        "enum": ["UNIQUE", "RARE", "MAGIC", "NORMAL"],
                                    },
                                    "unique_name": {
                                        "type": "string",
                                        "description": "Required when rarity is UNIQUE.",
                                    },
                                    "base_name": {
                                        "type": "string",
                                        "description": "Canonical base item name (required for RARE/MAGIC/NORMAL).",
                                    },
                                    "prefix_mod_ids": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "Up to 3 legal Prefix mod IDs with distinct ModGroups.",
                                    },
                                    "suffix_mod_ids": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "Up to 3 legal Suffix mod IDs with distinct ModGroups.",
                                    },
                                },
                                "required": ["slot", "rarity"],
                                "additionalProperties": False,
                            },
                        },
                        "gem_groups": {
                            "type": "array",
                            "description": "Skill and Spirit gem groups using canonical gem IDs (first group is main skill).",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "label": {"type": "string"},
                                    "active_gem_id": {"type": "string"},
                                    "support_gem_ids": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                    },
                                    "weapon_set": {
                                        "type": "integer",
                                        "enum": [1, 2],
                                    },
                                },
                                "required": ["label", "active_gem_id", "support_gem_ids"],
                                "additionalProperties": False,
                            },
                        },
                        "atlas_strategy_name": {
                            "type": "string",
                            "description": "Endgame Atlas farming strategy title.",
                        },
                        "atlas_rationale": {
                            "type": "string",
                            "description": "Short rationale pairing Atlas strategy to build strengths.",
                        },
                        "atlas_node_ids": {
                            "type": "array",
                            "items": {"type": "integer"},
                            "description": "Canonical Atlas node IDs from search_atlas.",
                        },
                    },
                    "required": [
                        "title",
                        "class_name",
                        "ascendancy_name",
                        "target_notable_ids",
                        "ascendancy_notable_ids",
                        "items",
                        "gem_groups",
                    ],
                    "additionalProperties": False,
                },
            },
        },
    ]


class Craft2ExileToolExecutor:
    """Executes schema-locked LLM tool calls against Craft2ExileDB, PassiveTreeSolver, and Pob2Client."""

    def __init__(
        self,
        db: Craft2ExileDB,
        pob: Pob2Client,
        planner: Optional[Craft2ExilePlanner] = None,
    ) -> None:
        self.db = db
        self.pob = pob
        self.planner = planner or Craft2ExilePlanner(db, pob)
        self.last_verified_report: Optional[VerifiedBuildReport] = None

    def reset(self) -> None:
        self.last_verified_report = None

    def dispatch(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        handlers = {
            "list_classes_and_ascendancies": self.list_classes_and_ascendancies,
            "search_gems": self.search_gems,
            "search_uniques": self.search_uniques,
            "search_base_items": self.search_base_items,
            "search_mods": self.search_mods,
            "search_passives": self.search_passives,
            "search_atlas": self.search_atlas,
            "propose_and_verify_build": self.propose_and_verify_build,
        }
        handler = handlers.get(tool_name)
        if handler is None:
            return {"error": f"Unknown tool '{tool_name}'."}
        return handler(**arguments)

    # ------------------------------------------------------------------
    # Read-only DB query tools
    # ------------------------------------------------------------------

    def list_classes_and_ascendancies(self) -> dict[str, Any]:
        classes = []
        for cls_name in sorted(self.planner.classes_by_name.keys()):
            classes.append(
                {
                    "class_name": cls_name,
                    "ascendancies": sorted(self.planner.asc_by_class.get(cls_name, [])),
                }
            )
        return {"classes": classes}

    def search_gems(
        self,
        query: str,
        kind: Optional[str] = None,
        is_lineage: Optional[bool] = None,
        limit: int = 12,
    ) -> dict[str, Any]:
        rows = self.db.search_gems(
            query=query,
            kind=kind,
            is_lineage=is_lineage,
            limit=max(1, min(int(limit), 30)),
        )
        results = [
            {
                "id": str(r["id"]),
                "name": str(r["name"]),
                "kind": str(r["kind"]),
                "spirit_cost": int(r.get("spirit_cost") or 0),
                "is_lineage": bool(int(r.get("is_lineage") or 0)),
                "req_str": int(r.get("req_str") or 0),
                "req_dex": int(r.get("req_dex") or 0),
                "req_int": int(r.get("req_int") or 0),
                "weapon_types": list(r.get("weapon_types") or []),
            }
            for r in rows
        ]
        return {"gems": results, "count": len(results)}

    def search_uniques(
        self,
        query: str,
        item_type: Optional[str] = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        rows = self.db.search_uniques(
            query=query,
            item_type=item_type,
            limit=max(1, min(int(limit), 25)),
        )
        results = [
            {
                "name": str(r["name"]),
                "base_name": str(r["base_name"]),
                "item_type": str(r["item_type"]),
                "mods": list(r.get("mods") or [])[:10],
            }
            for r in rows
        ]
        return {"uniques": results, "count": len(results)}

    def search_base_items(
        self,
        query: str,
        item_type: Optional[str] = None,
        sub_type: Optional[str] = None,
        max_req_level: int = 80,
        limit: int = 10,
    ) -> dict[str, Any]:
        lim = max(1, min(int(limit), 25))
        rows = self.db.search_base_items(
            query=query,
            item_type=item_type,
            limit=max(lim * 4, 40),
        )
        filtered = []
        sub_lower = sub_type.lower() if sub_type else None
        for r in rows:
            req_lvl = int(r.get("req_level") or 0)
            if req_lvl > int(max_req_level):
                continue
            r_sub = str(r.get("sub_type") or "")
            if sub_lower and sub_lower not in r_sub.lower():
                continue
            filtered.append(
                {
                    "name": str(r["name"]),
                    "item_type": str(r["item_type"]),
                    "sub_type": r_sub,
                    "req_level": req_lvl,
                    "socket_limit": int(r.get("socket_limit") or 0),
                    "tags": list(r.get("tags") or []),
                }
            )
            if len(filtered) >= lim:
                break
        return {"base_items": filtered, "count": len(filtered)}

    def search_mods(
        self,
        query: str,
        mod_type: str,
        base_name: Optional[str] = None,
        item_level: int = 82,
        limit: int = 12,
    ) -> dict[str, Any]:
        lim = max(1, min(int(limit), 30))
        base_tags: Optional[set[str]] = None
        if base_name:
            base = self.db.get_base_item(base_name)
            if base is None:
                return {
                    "mods": [],
                    "count": 0,
                    "warning": f"Unknown base_name '{base_name}'. Call search_base_items first.",
                }
            base_tags = set(base.get("tags") or [])

        rows = self.db.search_mods(
            query=query,
            mod_type=mod_type,
            limit=max(lim * 6, 80),
        )
        filtered = []
        for m in rows:
            req_lvl = int(m.get("req_level") or 0)
            if req_lvl > int(item_level):
                continue
            if base_tags is not None and not _mod_spawns_on_base(m, base_tags):
                continue
            stat_text = str(m.get("stat_text") or "").strip()
            if not stat_text:
                continue
            filtered.append(
                {
                    "id": str(m["id"]),
                    "mod_type": str(m["mod_type"]),
                    "mod_group": str(m.get("mod_group") or ""),
                    "req_level": req_lvl,
                    "stat_text": stat_text,
                }
            )
            if len(filtered) >= lim:
                break
        return {"mods": filtered, "count": len(filtered)}

    def search_passives(
        self,
        query: str,
        node_type: str = "Notable",
        ascendancy_name: Optional[str] = None,
        limit: int = 12,
    ) -> dict[str, Any]:
        rows = self.db.search_passives(
            query=query,
            node_type=node_type,
            ascendancy_name=ascendancy_name,
            limit=max(1, min(int(limit), 30)),
        )
        results = [
            {
                "id": int(r["id"]),
                "name": str(r["name"]),
                "node_type": str(r["node_type"]),
                "ascendancy_name": str(r.get("ascendancy_name") or ""),
                "stats": list(r.get("stats") or []),
            }
            for r in rows
        ]
        return {"passives": results, "count": len(results)}

    def search_atlas(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        rows = self.db.search_atlas(
            query=query,
            category=category,
            limit=max(1, min(int(limit), 25)),
        )
        results = [
            {
                "id": int(r["id"]),
                "name": str(r["name"]),
                "category": str(r.get("category") or ""),
                "stats": list(r.get("stats") or []),
            }
            for r in rows
        ]
        return {"atlas_nodes": results, "count": len(results)}

    # ------------------------------------------------------------------
    # Closed-loop build assembly & verification tool
    # ------------------------------------------------------------------

    def _fill_missing_armour_and_jewellery(
        self,
        items: list[ItemSpec],
        class_name: str,
    ) -> list[ItemSpec]:
        """Fill omitted mandatory armour/jewellery slots with legal craftable Rare items."""
        present_slots = {it.slot for it in items}
        armour_sub = "Evasion/Energy Shield"
        if class_name == "Warrior":
            armour_sub = "Armour"
        elif class_name in ("Witch", "Sorceress"):
            armour_sub = "Energy Shield"

        defaults: dict[str, tuple[str, str, str, list[str], list[str]]] = {
            "Body Armour": (
                "Bastion Regalia",
                "Body Armour",
                armour_sub,
                ["maximum life", "energy shield", "evasion"],
                ["fire resistance", "cold resistance", "lightning resistance"],
            ),
            "Helmet": (
                "Crown of Resolve",
                "Helmet",
                armour_sub,
                ["maximum life", "energy shield", "rarity"],
                ["lightning resistance", "intelligence", "chaos resistance"],
            ),
            "Gloves": (
                "Brawler Grips",
                "Gloves",
                armour_sub,
                ["maximum life", "lightning damage", "physical damage"],
                ["attack speed", "dexterity", "fire resistance"],
            ),
            "Boots": (
                "Stride Treads",
                "Boots",
                armour_sub,
                ["movement speed", "maximum life", "energy shield"],
                ["cold resistance", "chaos resistance", "strength"],
            ),
            "Amulet": (
                "Sovereign Talisman",
                "Amulet",
                "",
                ["spirit", "maximum life", "energy shield"],
                ["all attributes", "strength", "fire resistance"],
            ),
            "Ring 1": (
                "Storm Loop",
                "Ring",
                "",
                ["maximum life", "lightning damage", "physical damage"],
                ["all attributes", "fire resistance", "cold resistance"],
            ),
            "Ring 2": (
                "Aegis Band",
                "Ring",
                "",
                ["maximum life", "cold damage", "mana"],
                ["intelligence", "lightning resistance", "chaos resistance"],
            ),
            "Belt": (
                "Girdle of Endurance",
                "Belt",
                "",
                ["maximum life", "armour", "mana"],
                ["strength", "fire resistance", "cold resistance"],
            ),
        }

        out = list(items)
        for slot in MANDATORY_ARMOUR_JEWELLERY_SLOTS:
            if slot not in present_slots:
                name, itype, sub, p_q, s_q = defaults[slot]
                out.append(
                    self.planner._craft_rare_item(
                        slot,
                        name,
                        itype,
                        sub,
                        p_q,
                        s_q,
                        item_level=82,
                        roll_fraction=0.75,
                    )
                )
        return out

    @staticmethod
    def _build_fix_instructions(violations: list[ValidationViolation]) -> str:
        errors = [v for v in violations if v.severity == "error"]
        if not errors:
            return "No error violations remain."
        hints: list[str] = []
        cats = {v.category for v in errors}
        if "mod_group" in cats or "item_affix" in cats:
            hints.append(
                "Call search_mods(query, mod_type, base_name=...) and ensure every mod_id exists, "
                "matches Prefix/Suffix, spawns on base_name, and has a distinct mod_group."
            )
        if "lineage_limit" in cats or "gem_legality" in cats:
            hints.append(
                "Call search_gems(...) to verify canonical gem IDs, weapon-type compatibility, "
                "and enforce at most 1 copy of each Lineage Support across the build (unless Solus Ipse is equipped)."
            )
        if "passive_tree" in cats or "ascendancy" in cats:
            hints.append(
                "Call list_classes_and_ascendancies() and search_passives(...) to use valid class/ascendancy names and node IDs."
            )
        if "spirit_budget" in cats:
            hints.append(
                "Reduce Spirit gem reservations or add a Spirit prefix on Body Armour / Amulet / Sceptre."
            )
        if "attributes" in cats:
            hints.append(
                "Add attribute suffixes (Strength/Dexterity/Intelligence/All Attributes) or Astramentis to meet gem/item requirements."
            )
        if "poe1_leakage" in cats:
            hints.append("Remove any PoE 1 terminology or entities; use strictly PoE 2 mechanics.")
        return " ".join(hints) if hints else "Fix the listed error violations and call propose_and_verify_build again."

    @staticmethod
    def _tokenize_for_fts(raw: str) -> str:
        """Split camelCase / slash / underscore identifiers into FTS5-friendly search tokens."""
        spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw)
        tokens = [t for t in re.findall(r"[A-Za-z0-9]+", spaced) if len(t) >= 3]
        return " ".join(tokens[:4]) if tokens else raw.strip()

    def _suggest_gems(self, query: str, kind: Optional[str] = None) -> list[str]:
        q = self._tokenize_for_fts(query)
        hits = self.db.search_gems(q, kind=kind, limit=5) if q else []
        if not hits:
            hits = self.db.search_gems("", kind=kind, limit=5)
        return [f"{h['id']} ({h['name']})" for h in hits]

    def _suggest_mods(self, query: str, mod_type: str) -> list[str]:
        q = self._tokenize_for_fts(query)
        hits = self.db.search_mods(q, mod_type=mod_type, limit=5) if q else []
        if not hits:
            hits = self.db.search_mods("", mod_type=mod_type, limit=5)
        return [f"{h['id']} ({h.get('stat_text', '')[:50]})" for h in hits]

    def _suggest_uniques(self, query: str) -> list[str]:
        q = self._tokenize_for_fts(query)
        hits = self.db.search_uniques(q, limit=5) if q else []
        if not hits:
            hits = self.db.search_uniques("", limit=5)
        return [f"{h['name']} ({h['base_name']})" for h in hits]

    def _suggest_base_items(self, query: str) -> list[str]:
        q = self._tokenize_for_fts(query)
        hits = self.db.search_base_items(q, limit=5) if q else []
        if not hits:
            hits = self.db.search_base_items("", limit=5)
        return [f"{h['name']} ({h['item_type']})" for h in hits]

    def _suggest_passives(self, query: str, ascendancy_name: Optional[str] = None) -> list[str]:
        hits = self.db.search_passives(query, node_type="Notable", ascendancy_name=ascendancy_name, limit=5)
        if not hits:
            hits = self.db.search_passives("", node_type="Notable", ascendancy_name=ascendancy_name, limit=5)
        return [f"{h['id']} ({h['name']})" for h in hits]

    def _suggest_atlas(self, query: str = "") -> list[str]:
        hits = self.db.search_atlas(query, limit=5)
        if not hits:
            hits = self.db.search_atlas("", limit=5)
        return [f"{h['id']} ({h['name']})" for h in hits]

    def propose_and_verify_build(
        self,
        title: str,
        class_name: str,
        ascendancy_name: str,
        target_notable_ids: list[int],
        ascendancy_notable_ids: list[int],
        items: list[dict[str, Any]],
        gem_groups: list[dict[str, Any]],
        weapon_set_swap: bool = False,
        atlas_strategy_name: str = "",
        atlas_rationale: str = "",
        atlas_node_ids: Optional[list[int]] = None,
    ) -> dict[str, Any]:
        level = 90
        firewall_violations: list[dict[str, Any]] = []

        def _add_firewall_error(
            code: str,
            category: str,
            message: str,
            suggestions: Optional[list[str]] = None,
        ) -> None:
            entry: dict[str, Any] = {
                "code": code,
                "category": category,
                "severity": "error",
                "message": message,
            }
            if suggestions:
                entry["suggestions"] = suggestions
            firewall_violations.append(entry)

        # 0. Scan LLM-authored text fields for PoE 1 carryover or obsolete pre-0.5 PoE 2 mechanics
        prose_to_scan = "\n".join(
            part for part in (title, atlas_strategy_name, atlas_rationale) if part
        )
        for v in scan_text_for_hallucinations(prose_to_scan):
            _add_firewall_error(
                code="OBSOLETE_OR_POE1_MECHANIC",
                category=v.category,
                message=v.message,
            )

        # 1. Strictly validate class & ascendancy against SQLite primary keys
        if class_name not in self.planner.classes_by_name:
            _add_firewall_error(
                code="HALLUCINATED_ENTITY_ID",
                category="passive_tree",
                message=f"Unknown PoE 2 class_name '{class_name}'.",
                suggestions=sorted(self.planner.classes_by_name.keys()),
            )
        asc_row = self.planner.asc_by_name.get(ascendancy_name)
        if asc_row is None:
            _add_firewall_error(
                code="HALLUCINATED_ENTITY_ID",
                category="ascendancy",
                message=f"Unknown PoE 2 ascendancy_name '{ascendancy_name}'.",
                suggestions=sorted(
                    self.planner.asc_by_class.get(class_name, list(self.planner.asc_by_name.keys())[:8])
                ),
            )
        elif class_name in self.planner.classes_by_name and asc_row.get("class_name") != class_name:
            _add_firewall_error(
                code="HALLUCINATED_ENTITY_ID",
                category="ascendancy",
                message=(
                    f"Ascendancy '{ascendancy_name}' belongs to class '{asc_row.get('class_name')}', "
                    f"not '{class_name}'."
                ),
                suggestions=sorted(self.planner.asc_by_class.get(class_name, [])),
            )

        # 2. Strictly validate EVERY passive_node_id, ascendancy_node_id, and atlas_node_id
        for raw_nid in target_notable_ids:
            try:
                nid = int(raw_nid)
            except (TypeError, ValueError):
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="passive_tree",
                    message=f"Invalid non-integer target_notable_id '{raw_nid}'.",
                    suggestions=self._suggest_passives(title),
                )
                continue
            node = self.planner.passive_nodes.get(nid)
            if node is None:
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="passive_tree",
                    message=f"Hallucinated passive node ID {nid}: not found in PoE 2 passive_nodes table.",
                    suggestions=self._suggest_passives(title),
                )
            elif node.get("ascendancy_name"):
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="passive_tree",
                    message=(
                        f"Passive node ID {nid} ({node.get('name')}) is an Ascendancy node "
                        f"({node.get('ascendancy_name')}), not a main passive tree node."
                    ),
                    suggestions=self._suggest_passives(title),
                )

        for raw_aid in ascendancy_notable_ids:
            try:
                aid = int(raw_aid)
            except (TypeError, ValueError):
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="ascendancy",
                    message=f"Invalid non-integer ascendancy_notable_id '{raw_aid}'.",
                    suggestions=self._suggest_passives("", ascendancy_name=ascendancy_name),
                )
                continue
            node = self.planner.passive_nodes.get(aid)
            if node is None:
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="ascendancy",
                    message=f"Hallucinated Ascendancy node ID {aid}: not found in PoE 2 passive_nodes table.",
                    suggestions=self._suggest_passives("", ascendancy_name=ascendancy_name),
                )
            elif asc_row is not None and str(node.get("ascendancy_name") or "") != ascendancy_name:
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="ascendancy",
                    message=(
                        f"Node ID {aid} ({node.get('name')}) does not belong to Ascendancy '{ascendancy_name}'."
                    ),
                    suggestions=self._suggest_passives("", ascendancy_name=ascendancy_name),
                )

        for raw_atlas_id in atlas_node_ids or []:
            try:
                atlas_id = int(raw_atlas_id)
            except (TypeError, ValueError):
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="passive_tree",
                    message=f"Invalid non-integer atlas_node_id '{raw_atlas_id}'.",
                    suggestions=self._suggest_atlas(atlas_strategy_name),
                )
                continue
            if atlas_id not in self.planner.atlas_nodes:
                _add_firewall_error(
                    code="HALLUCINATED_ENTITY_ID",
                    category="passive_tree",
                    message=f"Hallucinated Atlas node ID {atlas_id}: not found in PoE 2 atlas_nodes table.",
                    suggestions=self._suggest_atlas(atlas_strategy_name),
                )

        # 3. Strictly validate EVERY item unique_name, base_name, prefix_mod_id, suffix_mod_id
        for raw_item in items:
            slot = str(raw_item.get("slot", "")).strip()
            rarity = str(raw_item.get("rarity", "RARE")).upper()
            if rarity == "UNIQUE":
                u_query = str(raw_item.get("unique_name") or raw_item.get("name") or "").strip()
                if not u_query or self.db.get_unique(u_query) is None:
                    _add_firewall_error(
                        code="HALLUCINATED_ENTITY_ID",
                        category="item_affix",
                        message=f"Slot '{slot}': hallucinated or unknown Unique item '{u_query}'.",
                        suggestions=self._suggest_uniques(u_query),
                    )
            else:
                b_name = str(raw_item.get("base_name") or "").strip()
                if not b_name or self.db.get_base_item(b_name) is None:
                    _add_firewall_error(
                        code="HALLUCINATED_ENTITY_ID",
                        category="item_affix",
                        message=f"Slot '{slot}': hallucinated or unknown base item '{b_name}'.",
                        suggestions=self._suggest_base_items(b_name),
                    )
                for mid in raw_item.get("prefix_mod_ids") or []:
                    if self.db.get_mod(str(mid)) is None:
                        _add_firewall_error(
                            code="HALLUCINATED_ENTITY_ID",
                            category="item_affix",
                            message=f"Slot '{slot}': hallucinated Prefix mod_id '{mid}' not in mods table.",
                            suggestions=self._suggest_mods(str(mid), "Prefix"),
                        )
                for mid in raw_item.get("suffix_mod_ids") or []:
                    if self.db.get_mod(str(mid)) is None:
                        _add_firewall_error(
                            code="HALLUCINATED_ENTITY_ID",
                            category="item_affix",
                            message=f"Slot '{slot}': hallucinated Suffix mod_id '{mid}' not in mods table.",
                            suggestions=self._suggest_mods(str(mid), "Suffix"),
                        )

        # 4. Strictly validate EVERY active_gem_id and support_gem_id
        if not gem_groups:
            _add_firewall_error(
                code="HALLUCINATED_ENTITY_ID",
                category="gem_legality",
                message="gem_groups must contain at least one active skill group.",
                suggestions=self._suggest_gems(title, kind="skill"),
            )
        else:
            for grp in gem_groups:
                label = str(grp.get("label") or "Skill Group").strip()
                active_id = str(grp.get("active_gem_id") or "").strip()
                if not active_id or self.db.get_gem(active_id) is None:
                    _add_firewall_error(
                        code="HALLUCINATED_ENTITY_ID",
                        category="gem_legality",
                        message=f"Gem group '{label}': hallucinated active_gem_id '{active_id}' not in gems table.",
                        suggestions=self._suggest_gems(active_id, kind="skill"),
                    )
                for sup_id in grp.get("support_gem_ids") or []:
                    s_id = str(sup_id).strip()
                    if not s_id or self.db.get_gem(s_id) is None:
                        _add_firewall_error(
                            code="HALLUCINATED_ENTITY_ID",
                            category="gem_legality",
                            message=f"Gem group '{label}': hallucinated support_gem_id '{s_id}' not in gems table.",
                            suggestions=self._suggest_gems(s_id, kind="support"),
                        )

        if firewall_violations:
            v_models = [
                ValidationViolation(
                    category=v["category"],
                    severity="error",
                    message=v["message"],
                )
                for v in firewall_violations
            ]
            return {
                "passed_verification": False,
                "violations": firewall_violations,
                "fix_instructions": self._build_fix_instructions(v_models),
            }

        # 2. Solve connected passive & ascendancy trees
        clean_notables = [int(nid) for nid in target_notable_ids if int(nid) in self.planner.passive_nodes]
        clean_asc_notables = [
            int(nid) for nid in ascendancy_notable_ids if int(nid) in self.planner.passive_nodes
        ]
        if not clean_asc_notables:
            clean_asc_notables = [
                int(r["id"])
                for r in self.db.search_passives(
                    "", node_type="Notable", ascendancy_name=ascendancy_name, limit=8
                )
            ][:4]

        budget = min(92, max_passive_points_for_level(level) - (16 if weapon_set_swap else 0))
        main_nodes = self.planner.tree_solver.solve_connected_tree(
            class_name, clean_notables[:10], max_points=budget
        )
        asc_nodes = self.planner.tree_solver.solve_ascendancy_tree(
            ascendancy_name, clean_asc_notables[:4], max_points=MAX_ASCENDANCY_POINTS
        )

        ws1_nodes: list[int] = []
        ws2_nodes: list[int] = []
        if weapon_set_swap and main_nodes:
            main_set = set(main_nodes)
            frontier: list[int] = []
            for nid in main_nodes:
                if nid not in self.planner.tree_solver.main_graph:
                    continue
                for nbr in self.planner.tree_solver.main_graph.neighbors(nid):
                    if nbr not in main_set and self.planner.passive_nodes.get(nbr, {}).get(
                        "is_weapon_set_eligible", 1
                    ):
                        if self.planner.passive_nodes.get(nbr, {}).get("node_type") in (
                            "Normal",
                            "Notable",
                        ):
                            frontier.append(nbr)
            frontier = list(dict.fromkeys(frontier))
            if len(frontier) >= 4:
                ws1_nodes = frontier[:3]
                ws2_nodes = frontier[3:6]

        # 3. Assemble LLM-chosen items (preserving every LLM choice for strict validation)
        item_specs: list[ItemSpec] = []
        for idx, raw_item in enumerate(items):
            slot = str(raw_item.get("slot", "")).strip()
            rarity = str(raw_item.get("rarity", "RARE")).upper()
            if rarity not in ("UNIQUE", "RARE", "MAGIC", "NORMAL"):
                rarity = "RARE"

            if rarity == "UNIQUE":
                u_query = str(raw_item.get("unique_name") or raw_item.get("name") or "").strip()
                u_row = self.db.get_unique(u_query) if u_query else None
                if u_row is not None:
                    item_specs.append(
                        ItemSpec(
                            slot=slot,
                            rarity="UNIQUE",
                            name=str(u_row["name"]),
                            base_name=str(u_row["base_name"]),
                            item_level=82,
                            quality=20,
                            raw_pob_text=u_row.get("raw_text") or None,
                        )
                    )
                else:
                    item_specs.append(
                        ItemSpec(
                            slot=slot,
                            rarity="UNIQUE",
                            name=u_query or f"UnknownUnique_{idx}",
                            base_name=str(raw_item.get("base_name") or "Unknown Base"),
                            item_level=82,
                            quality=20,
                        )
                    )
            else:
                b_name = str(raw_item.get("base_name") or "").strip()
                b_row = self.db.get_base_item(b_name) if b_name else None
                canonical_base = str(b_row["name"]) if b_row is not None else (b_name or "Unknown Base")

                prefixes: list[ModSelection] = []
                for mid in raw_item.get("prefix_mod_ids") or []:
                    m_row = self.db.get_mod(str(mid))
                    rendered = (
                        _render_mod_range(str(m_row.get("stat_text") or ""), 0.75)
                        if m_row is not None
                        else None
                    )
                    prefixes.append(
                        ModSelection(
                            mod_id=str(mid),
                            roll_fraction=0.75,
                            rendered_text=rendered,
                        )
                    )

                suffixes: list[ModSelection] = []
                for mid in raw_item.get("suffix_mod_ids") or []:
                    m_row = self.db.get_mod(str(mid))
                    rendered = (
                        _render_mod_range(str(m_row.get("stat_text") or ""), 0.75)
                        if m_row is not None
                        else None
                    )
                    suffixes.append(
                        ModSelection(
                            mod_id=str(mid),
                            roll_fraction=0.75,
                            rendered_text=rendered,
                        )
                    )

                item_specs.append(
                    ItemSpec(
                        slot=slot,
                        rarity=rarity,  # type: ignore[arg-type]
                        name=f"Crafted {canonical_base}",
                        base_name=canonical_base,
                        item_level=82,
                        quality=20,
                        prefixes=prefixes,
                        suffixes=suffixes,
                    )
                )

        # Fill omitted mandatory armour/jewellery slots safely
        item_specs = self._fill_missing_armour_and_jewellery(item_specs, class_name)

        # 4. Assemble LLM-chosen gem groups (preserving every choice for strict validation)
        gem_group_specs: list[GemGroupSpec] = []
        for grp in gem_groups:
            label = str(grp.get("label") or "Skill Group").strip()
            active_id = str(grp.get("active_gem_id") or "").strip()
            active_row = self.db.get_gem(active_id)
            if active_row is not None:
                active_sel = GemSelection(
                    gem_id=str(active_row["id"]),
                    name=str(active_row["name"]),
                    kind=active_row["kind"],
                    level=20,
                    quality=20,
                )
            else:
                active_sel = GemSelection(
                    gem_id=active_id or "UnknownGem",
                    name=active_id or "UnknownGem",
                    kind="skill",
                    level=20,
                    quality=20,
                )

            sup_sels: list[GemSelection] = []
            for sup_id in grp.get("support_gem_ids") or []:
                s_id = str(sup_id).strip()
                s_row = self.db.get_gem(s_id)
                if s_row is not None:
                    sup_sels.append(
                        GemSelection(
                            gem_id=str(s_row["id"]),
                            name=str(s_row["name"]),
                            kind=s_row["kind"],
                            level=20,
                            quality=20,
                        )
                    )
                else:
                    sup_sels.append(
                        GemSelection(
                            gem_id=s_id or "UnknownSupport",
                            name=s_id or "UnknownSupport",
                            kind="support",
                            level=20,
                            quality=20,
                        )
                    )

            ws_val = grp.get("weapon_set")
            ws_clean = ws_val if ws_val in (1, 2) else None
            gem_group_specs.append(
                GemGroupSpec(
                    label=label,
                    active_gem=active_sel,
                    supports=sup_sels,
                    weapon_set=ws_clean,
                )
            )

        # 5. Assemble Atlas profile (isolated from character combat math)
        clean_atlas_ids = [
            int(aid) for aid in (atlas_node_ids or []) if int(aid) in self.planner.atlas_nodes
        ]
        if clean_atlas_ids:
            atlas_profile = AtlasProfile(
                strategy_name=atlas_strategy_name.strip() or "Endgame Atlas Strategy",
                rationale=(
                    atlas_rationale.strip()
                    or "Paired Atlas focus aligned with the build's clear and bossing strengths."
                ),
                atlas_node_ids=clean_atlas_ids[:10],
                atlas_node_names=[
                    str(self.planner.atlas_nodes[aid]["name"]) for aid in clean_atlas_ids[:10]
                ],
            )
        else:
            atlas_profile = self.planner._pick_atlas_profile(self.planner.parse_prompt(title))
            if atlas_strategy_name.strip():
                atlas_profile.strategy_name = atlas_strategy_name.strip()
            if atlas_rationale.strip():
                atlas_profile.rationale = atlas_rationale.strip()

        slug = hashlib.sha1(
            f"{title}:{class_name}:{ascendancy_name}:{gem_group_specs[0].active_gem.gem_id}".encode()
        ).hexdigest()[:8]

        spec = BuildSpec(
            build_id=f"c2e-llm-{slug}",
            title=title.strip() or f"{ascendancy_name} {gem_group_specs[0].active_gem.name}",
            patch_version=self.planner.patch_version,
            archetype_summary=f"PoE 2 {self.planner.patch_version} LLM-architected build: {title}",
            level=level,
            passives=PassiveAllocation(
                class_name=class_name,
                ascendancy_name=ascendancy_name,
                node_ids=main_nodes,
                ascendancy_node_ids=asc_nodes,
                weapon_set_1_node_ids=ws1_nodes,
                weapon_set_2_node_ids=ws2_nodes,
            ),
            items=item_specs,
            gem_groups=gem_group_specs,
            main_socket_group=1,
            atlas_profile=atlas_profile,
            scaling_vectors=[
                f"Primary skill: {gem_group_specs[0].active_gem.name}",
                f"Ascendancy: {ascendancy_name} ({class_name})",
                f"Weapon Set Swap: {'Enabled' if weapon_set_swap else 'Single Set'}",
            ],
            config_profile="pinnacle_boss_clean",
        )

        # 6. Pre-PoB2 symbolic legality gate (catches unknown IDs, ModGroup collisions, Lineage limits fast)
        pre_violations = validate_build(spec, self.db, self.planner.tree_solver)
        pre_error_list = [v for v in pre_violations if v.severity == "error"]
        if pre_error_list:
            return {
                "passed_verification": False,
                "violations": [v.model_dump() for v in pre_error_list],
                "fix_instructions": self._build_fix_instructions(pre_error_list),
            }

        # 7. Closed-loop headless PoB2 evaluation, minor attribute/Spirit repair, round-trip & ablations
        report = self.planner._repair_and_verify(spec)
        if not report.passed_verification or report.max_stat_drift_pct > 1e-4:
            return {
                "passed_verification": False,
                "violations": [v.model_dump() for v in report.violations],
                "fix_instructions": self._build_fix_instructions(report.violations),
            }

        self.last_verified_report = report
        e = report.eval_result
        return {
            "passed_verification": True,
            "build_id": report.spec.build_id,
            "title": report.spec.title,
            "combined_dps": round(e.combined_dps, 2),
            "total_ehp": round(e.total_ehp, 1),
            "spirit_unreserved": round(e.spirit_unreserved, 1),
            "max_stat_drift_pct": report.max_stat_drift_pct,
            "synergies": report.conflict_audit.synergies,
            "conflicts": report.conflict_audit.conflicts,
        }


def summarize_tool_arguments(arguments: dict[str, Any], max_len: int = 120) -> str:
    """Create a concise, secret-free summary of tool call arguments for live UI traces."""
    raw = json.dumps(arguments, ensure_ascii=False, separators=(",", ":"))
    return raw if len(raw) <= max_len else raw[: max_len - 3] + "..."


def summarize_tool_result(tool_name: str, result: dict[str, Any]) -> tuple[str, bool]:
    """Create a concise summary and ok flag for a tool call result."""
    if "error" in result:
        return f"error: {result['error']}", False
    if tool_name == "propose_and_verify_build":
        if result.get("passed_verification"):
            return (
                f"VERIFIED {result.get('title')} | DPS {result.get('combined_dps', 0):,.1f} | "
                f"EHP {result.get('total_ehp', 0):,.0f} | Drift {result.get('max_stat_drift_pct', 0):.4f}%",
                True,
            )
        viols = result.get("violations") or []
        first_msg = viols[0]["message"] if viols else "verification failed"
        return f"REJECTED ({len(viols)} violations): {first_msg[:90]}", False
    if "count" in result:
        return f"returned {result['count']} results", True
    if "classes" in result:
        return f"listed {len(result['classes'])} classes", True
    return "ok", True
