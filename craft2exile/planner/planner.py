"""Neuro-symbolic Path of Exile 2 build planner backed by SQLite + FTS5 and headless PoB2.

Never invents modifiers, passives, gems, or stats in free text. Every entity is
retrieved by canonical ID from data/craft2exile.db, assembled by deterministic
graph/crafting solvers, evaluated in headless PathOfBuilding-PoE2, audited via
real single-slot ablations, and gated on 0.0% round-trip PoB2 import drift.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from craft2exile.crafting.solver import CraftingProbabilitySolver
from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.pob.client import Pob2Client
from craft2exile.planner.conflict_audit import build_conflict_audit
from craft2exile.schemas import (
    AtlasProfile,
    BuildSpec,
    GemGroupSpec,
    GemSelection,
    ItemSpec,
    ModSelection,
    PassiveAllocation,
    RejectionCritique,
    VerifiedBuildReport,
)
from craft2exile.solver.tree_solver import (
    MAX_ASCENDANCY_POINTS,
    PassiveTreeSolver,
    max_passive_points_for_level,
)
from craft2exile.solver.validator import validate_build


@dataclass
class BuildIntent:
    prompt: str
    class_name: str
    ascendancy_name: str
    weapon_theme: str  # quarterstaff, crossbow, bow, wand_staff, mace, spear
    scaling_theme: str  # stat_stacking, weapon_swap, spirit_meta, lineage_bossing, defensive_ehp, budget_rare
    wants_weapon_swap: bool = False
    wants_lineage: bool = False
    wants_spirit_heavy: bool = False
    budget_mode: bool = False
    defensive_focus: bool = False
    exclude_skills: set[str] = field(default_factory=set)
    exclude_ascendancies: set[str] = field(default_factory=set)
    exclude_uniques: set[str] = field(default_factory=set)


def _render_mod_range(stat_text: str, roll_fraction: float = 0.75) -> str:
    """Resolve PoE2 `(min-max)` stat ranges deterministically at `roll_fraction`."""
    def _repl(m: re.Match[str]) -> str:
        lo = float(m.group(1))
        hi = float(m.group(2))
        val = lo + (hi - lo) * roll_fraction
        if "." in m.group(1) or "." in m.group(2):
            return f"{val:.1f}"
        return str(int(round(val)))

    return re.sub(r"\((\d+(?:\.\d+)?)\-(\d+(?:\.\d+)?)\)", _repl, stat_text)


def _mod_spawns_on_base(mod: dict[str, Any], base_tags: set[str]) -> bool:
    """Check whether a mod has positive spawn weight for the given base item tags."""
    wk = mod.get("weight_keys") or []
    wv = mod.get("weight_vals") or []
    if not wk or not wv:
        return True
    for k, v in zip(wk, wv):
        if k in base_tags or k == "default":
            return int(v) > 0
    return False


class Craft2ExilePlanner:
    """End-to-end neuro-symbolic theorycrafting planner and verifier."""

    def __init__(self, db: Craft2ExileDB, pob: Pob2Client) -> None:
        self.db = db
        self.pob = pob
        self.meta = db.get_meta()
        self.patch_version = self.meta.get("patch_version", "0.5.5.10")

        pgraph = db.get_passive_graph_data()
        agraph = db.get_atlas_graph_data()
        self.classes_by_name = {c["name"]: c for c in pgraph["classes"]}
        self.asc_by_name = {a["name"]: a for a in pgraph["ascendancies"]}
        self.asc_by_class: dict[str, list[str]] = {}
        for a in pgraph["ascendancies"]:
            self.asc_by_class.setdefault(a["class_name"], []).append(a["name"])

        self.passive_nodes = pgraph["nodes"]
        self.atlas_nodes = agraph["nodes"]
        self.tree_solver = PassiveTreeSolver(
            nodes=pgraph["nodes"],
            edges=pgraph["edges"],
            classes=self.classes_by_name,
            ascendancies=self.asc_by_name,
            atlas_nodes=agraph["nodes"],
            atlas_edges=agraph["edges"],
        )
        self.crafting_solver = CraftingProbabilitySolver(self.db)

    # ------------------------------------------------------------------
    # Prompt interpretation -> structured intent
    # ------------------------------------------------------------------

    def parse_prompt(self, prompt: str) -> BuildIntent:
        p = prompt.lower()

        # Class & Ascendancy detection
        class_name = "Mercenary"
        asc_name = "Gemling Legionnaire"
        if "monk" in p or "invoker" in p or "chayula" in p or "martial artist" in p:
            class_name = "Monk"
            asc_name = "Invoker" if "invoker" in p else ("Acolyte of Chayula" if "chayula" in p else "Invoker")
        elif "witch" in p or "infernalist" in p or "lich" in p or "blood mage" in p or "minion" in p:
            class_name = "Witch"
            asc_name = "Infernalist" if "infernalist" in p or "spirit" in p or "minion" in p else "Lich"
        elif "ranger" in p or "deadeye" in p or "pathfinder" in p:
            class_name = "Ranger"
            asc_name = "Pathfinder" if "pathfinder" in p else "Deadeye"
        elif "warrior" in p or "titan" in p or "warbringer" in p or "kitava" in p:
            class_name = "Warrior"
            asc_name = "Warbringer" if "warbringer" in p else "Titan"
        elif "sorceress" in p or "stormweaver" in p or "chronomancer" in p:
            class_name = "Sorceress"
            asc_name = "Chronomancer" if "chronomancer" in p else "Stormweaver"
        elif "huntress" in p or "amazon" in p or "ritualist" in p:
            class_name = "Huntress"
            asc_name = "Ritualist" if "ritualist" in p else "Amazon"
        elif "druid" in p or "oracle" in p or "shaman" in p:
            class_name = "Druid"
            asc_name = "Shaman" if "shaman" in p else "Oracle"
        elif "mercenary" in p or "gemling" in p or "witchhunter" in p or "tactician" in p:
            class_name = "Mercenary"
            if "witchhunter" in p:
                asc_name = "Witchhunter"
            elif "tactician" in p:
                asc_name = "Tactician"
            else:
                asc_name = "Gemling Legionnaire"

        # Weapon theme detection
        weapon_theme = "quarterstaff"
        if "quartersta" in p or "warstaff" in p:
            weapon_theme = "quarterstaff"
        elif "crossbow" in p:
            weapon_theme = "crossbow"
        elif "bow" in p:
            weapon_theme = "bow"
        elif "spear" in p:
            weapon_theme = "spear"
        elif "mace" in p or "slam" in p:
            weapon_theme = "mace"
        elif "wand" in p or "staff" in p or "spell" in p or "minion" in p or "spirit" in p:
            weapon_theme = "wand_staff"
        elif class_name == "Mercenary" and "stat" not in p:
            weapon_theme = "crossbow"
        elif class_name == "Ranger":
            weapon_theme = "bow"
        elif class_name == "Warrior":
            weapon_theme = "mace"
        elif class_name in ("Witch", "Sorceress"):
            weapon_theme = "wand_staff"

        wants_weapon_swap = any(k in p for k in ("weapon set", "weapon swap", "dual weapon", "swap"))
        wants_lineage = "lineage" in p
        wants_spirit_heavy = any(k in p for k in ("spirit", "meta", "persistent", "aura", "herald", "minion"))
        budget_mode = any(k in p for k in ("budget", "league start", "starter", "ssf", "cheap"))
        defensive_focus = any(k in p for k in ("tank", "hc", "hardcore", "ehp", "defensive"))

        if "stat" in p or "attribute" in p:
            scaling_theme = "stat_stacking"
        elif wants_weapon_swap:
            scaling_theme = "weapon_swap"
        elif wants_lineage:
            scaling_theme = "lineage_bossing"
        elif wants_spirit_heavy:
            scaling_theme = "spirit_meta"
        elif defensive_focus:
            scaling_theme = "defensive_ehp"
        else:
            scaling_theme = "crit_elemental"

        return BuildIntent(
            prompt=prompt,
            class_name=class_name,
            ascendancy_name=asc_name,
            weapon_theme=weapon_theme,
            scaling_theme=scaling_theme,
            wants_weapon_swap=wants_weapon_swap,
            wants_lineage=wants_lineage,
            wants_spirit_heavy=wants_spirit_heavy,
            budget_mode=budget_mode,
            defensive_focus=defensive_focus,
        )

    # ------------------------------------------------------------------
    # Canonical entity pickers (100% SQLite-backed, zero hallucination)
    # ------------------------------------------------------------------

    def _pick_base_item(
        self,
        item_type: str,
        sub_type: str = "",
        max_req_level: int = 80,
    ) -> dict[str, Any]:
        sql = "SELECT * FROM base_items WHERE item_type = ? AND req_level <= ?"
        params: list[Any] = [item_type, max_req_level]
        if sub_type:
            sql += " AND sub_type = ?"
            params.append(sub_type)
        sql += " ORDER BY req_level DESC, name ASC LIMIT 1"
        row = self.db._conn.execute(sql, params).fetchone()
        if row is None:
            row = self.db._conn.execute(
                "SELECT * FROM base_items WHERE item_type = ? ORDER BY req_level DESC LIMIT 1",
                (item_type,),
            ).fetchone()
        assert row is not None, f"No base_item found for {item_type}/{sub_type}"
        return self.db.get_base_item(row["name"])  # type: ignore[return-value]

    def _pick_legal_mods(
        self,
        base: dict[str, Any],
        mod_type: str,
        queries: list[str],
        used_groups: set[str],
        item_level: int = 82,
        roll_fraction: float = 0.75,
        limit_count: int = 3,
    ) -> list[ModSelection]:
        base_tags = set(base.get("tags") or [])
        picked: list[ModSelection] = []
        for q in queries:
            if len(picked) >= limit_count:
                break
            candidates = self.db.search_mods(q, mod_type=mod_type, limit=40)
            for m in candidates:
                if int(m.get("req_level") or 1) > item_level:
                    continue
                grp = (m.get("mod_group") or "").strip()
                if grp and grp in used_groups:
                    continue
                if not _mod_spawns_on_base(m, base_tags):
                    continue
                stat_text = (m.get("stat_text") or "").strip()
                if not stat_text or "Bears the Mark" in stat_text:
                    continue
                if grp:
                    used_groups.add(grp)
                picked.append(
                    ModSelection(
                        mod_id=m["id"],
                        roll_fraction=roll_fraction,
                        rendered_text=_render_mod_range(stat_text, roll_fraction),
                    )
                )
                break
        return picked

    def _craft_rare_item(
        self,
        slot: str,
        name: str,
        item_type: str,
        sub_type: str,
        prefix_queries: list[str],
        suffix_queries: list[str],
        item_level: int = 82,
        roll_fraction: float = 0.75,
    ) -> ItemSpec:
        base = self._pick_base_item(item_type, sub_type=sub_type, max_req_level=min(item_level, 80))
        used_groups: set[str] = set()
        prefixes = self._pick_legal_mods(
            base, "Prefix", prefix_queries, used_groups, item_level=item_level, roll_fraction=roll_fraction
        )
        suffixes = self._pick_legal_mods(
            base, "Suffix", suffix_queries, used_groups, item_level=item_level, roll_fraction=roll_fraction
        )
        return ItemSpec(
            slot=slot,
            rarity="RARE",
            name=name,
            base_name=base["name"],
            item_level=item_level,
            quality=20,
            prefixes=prefixes,
            suffixes=suffixes,
        )

    def _pick_unique_spec(self, slot: str, name_query: str, exclude: set[str]) -> Optional[ItemSpec]:
        u = self.db.get_unique(name_query)
        if u is None:
            hits = self.db.search_uniques(name_query, limit=5)
            u = hits[0] if hits else None
        if u is None or u["name"] in exclude:
            return None
        base = self.db.get_base_item(u["base_name"])
        if base is None:
            return None
        return ItemSpec(
            slot=slot,
            rarity="UNIQUE",
            name=u["name"],
            base_name=u["base_name"],
            item_level=82,
            quality=20,
            raw_pob_text=u.get("raw_text") or None,
        )

    def _pick_gem(self, name_or_query: str, kind: Optional[str] = None, exclude: set[str] | None = None) -> Optional[GemSelection]:
        excl = exclude or set()
        row = self.db.get_gem(name_or_query)
        if row is not None and row["name"] not in excl and (kind is None or row["kind"] == kind):
            return GemSelection(
                gem_id=row["id"],
                name=row["name"],
                kind=row["kind"],
                level=20,
                quality=20,
            )
        hits = self.db.search_gems(name_or_query, kind=kind, limit=15)
        for h in hits:
            if h["name"] not in excl:
                return GemSelection(
                    gem_id=h["id"],
                    name=h["name"],
                    kind=h["kind"],
                    level=20,
                    quality=20,
                )
        return None

    def _pick_supports(
        self,
        queries: list[str],
        include_lineage_query: Optional[str] = None,
        max_supports: int = 5,
    ) -> list[GemSelection]:
        supports: list[GemSelection] = []
        seen: set[str] = set()
        if include_lineage_query:
            lin = self._pick_gem(include_lineage_query, kind="lineage_support")
            if lin is None:
                lin = self._pick_gem("", kind="lineage_support")
            if lin is not None:
                supports.append(lin)
                seen.add(lin.name)
        for q in queries:
            if len(supports) >= max_supports:
                break
            g = self._pick_gem(q, kind="support", exclude=seen)
            if g is not None:
                supports.append(g)
                seen.add(g.name)
        return supports

    def _pick_atlas_profile(self, intent: BuildIntent) -> AtlasProfile:
        """Select a paired endgame Atlas Skill Tree profile from atlas_nodes (isolated from character math)."""
        if intent.scaling_theme in ("stat_stacking", "lineage_bossing"):
            strategy = "Pinnacle Bossing & Breach Lineage Farming"
            query = "boss"
            rationale = (
                "High single-target DPS scales efficiently into Pinnacle Boss encounters and "
                "Lineage Support drop tables without relying on character-sheet map modifiers."
            )
        elif intent.scaling_theme == "spirit_meta":
            strategy = "Delirium & Ritual Pack Density"
            query = "delirium"
            rationale = (
                "Persistent Spirit buffs and automated meta triggers excel in dense monster encounters "
                "such as Delirium mirrors and Ritual altars."
            )
        else:
            strategy = "Expedition & Waystone Sustain"
            query = "waystone"
            rationale = (
                "Balanced clear and survivability maximize high-tier Waystone sustain and crafting currency."
            )
        hits = self.db.search_atlas(query, limit=12)
        if not hits:
            hits = self.db.search_atlas("", limit=10)
        ids = [int(h["id"]) for h in hits[:8]]
        names = [str(h["name"]) for h in hits[:8]]
        return AtlasProfile(
            strategy_name=strategy,
            rationale=rationale,
            atlas_node_ids=ids,
            atlas_node_names=names,
        )

    # ------------------------------------------------------------------
    # Full BuildSpec synthesis
    # ------------------------------------------------------------------

    def _assemble_spec(self, intent: BuildIntent, variant_tag: str = "v1") -> BuildSpec:
        level = 90
        roll_frac = 0.55 if intent.budget_mode else 0.78

        # 1. Equipment assembly
        items: list[ItemSpec] = []
        if intent.weapon_theme == "quarterstaff":
            w1 = None
            if intent.scaling_theme == "stat_stacking" and not intent.budget_mode:
                w1 = self._pick_unique_spec("Weapon 1", "Pillar of the Caged God", intent.exclude_uniques)
            if w1 is None:
                w1 = self._craft_rare_item(
                    "Weapon 1",
                    "Tempest Quarterstaff",
                    "Staff",
                    "Warstaff",
                    ["physical damage", "lightning damage", "elemental damage"],
                    ["attack speed", "critical", "strength"],
                    roll_fraction=roll_frac,
                )
            items.append(w1)
            if intent.wants_weapon_swap:
                w1_swap = self._craft_rare_item(
                    "Weapon 1 Swap",
                    "Stormcaller Quarterstaff",
                    "Staff",
                    "Warstaff",
                    ["lightning damage", "physical damage", "elemental damage"],
                    ["critical", "attack speed", "dexterity"],
                    roll_fraction=roll_frac,
                )
                items.append(w1_swap)
        elif intent.weapon_theme == "crossbow":
            items.append(
                self._craft_rare_item(
                    "Weapon 1",
                    "Viper Crossbow",
                    "Crossbow",
                    "",
                    ["physical damage", "lightning damage", "elemental damage"],
                    ["attack speed", "critical", "dexterity"],
                    roll_fraction=roll_frac,
                )
            )
            if intent.wants_weapon_swap:
                items.append(
                    self._craft_rare_item(
                        "Weapon 1 Swap",
                        "Siege Crossbow",
                        "Crossbow",
                        "",
                        ["fire damage", "physical damage", "elemental damage"],
                        ["critical", "attack speed", "strength"],
                        roll_fraction=roll_frac,
                    )
                )
        elif intent.weapon_theme == "bow":
            items.append(
                self._craft_rare_item(
                    "Weapon 1",
                    "Gale Bow",
                    "Bow",
                    "",
                    ["physical damage", "lightning damage", "cold damage"],
                    ["attack speed", "critical", "dexterity"],
                    roll_fraction=roll_frac,
                )
            )
            items.append(
                self._craft_rare_item(
                    "Weapon 2",
                    "Voltaic Quiver",
                    "Quiver",
                    "",
                    ["damage with bow", "lightning damage", "maximum life"],
                    ["attack speed", "dexterity", "critical"],
                    roll_fraction=roll_frac,
                )
            )
        elif intent.weapon_theme == "mace":
            items.append(
                self._craft_rare_item(
                    "Weapon 1",
                    "Colossus Maul",
                    "Two Hand Mace",
                    "",
                    ["physical damage", "fire damage", "accuracy"],
                    ["attack speed", "strength", "stun"],
                    roll_fraction=roll_frac,
                )
            )
        else:  # wand_staff / spell / spirit
            items.append(
                self._craft_rare_item(
                    "Weapon 1",
                    "Omen Sceptre",
                    "Sceptre",
                    "",
                    ["spirit", "allies", "mana"],
                    ["intelligence", "cast speed", "critical"],
                    roll_fraction=roll_frac,
                )
            )
            items.append(
                self._craft_rare_item(
                    "Weapon 2",
                    "Aether Focus",
                    "Focus",
                    "",
                    ["energy shield", "spell damage", "mana"],
                    ["intelligence", "fire resistance", "cold resistance"],
                    roll_fraction=roll_frac,
                )
            )

        # Armour & Jewellery tailored to scaling & defensive profile
        armour_sub = "Armour/Energy Shield" if intent.defensive_focus else "Evasion/Energy Shield"
        if intent.weapon_theme == "wand_staff":
            armour_sub = "Energy Shield"
        elif intent.weapon_theme == "mace":
            armour_sub = "Armour"

        body_prefixes = ["maximum life", "spirit" if intent.wants_spirit_heavy else "energy shield", "evasion"]
        body_suffixes = ["fire resistance", "cold resistance", "lightning resistance"]
        items.append(
            self._craft_rare_item(
                "Body Armour", "Bastion Regalia", "Body Armour", armour_sub,
                body_prefixes, body_suffixes, roll_fraction=roll_frac
            )
        )
        items.append(
            self._craft_rare_item(
                "Helmet", "Crown of Resolve", "Helmet", armour_sub,
                ["maximum life", "energy shield", "rarity"],
                ["lightning resistance", "intelligence", "chaos resistance"],
                roll_fraction=roll_frac,
            )
        )

        # Gloves: Hand of Wisdom and Action for stat-stacking when not budget/excluded
        gloves = None
        if intent.scaling_theme == "stat_stacking" and not intent.budget_mode:
            gloves = self._pick_unique_spec("Gloves", "Hand of Wisdom and Action", intent.exclude_uniques)
        if gloves is None:
            gloves = self._craft_rare_item(
                "Gloves", "Brawler Grips", "Gloves", armour_sub,
                ["maximum life", "lightning damage", "physical damage"],
                ["attack speed", "dexterity", "fire resistance"],
                roll_fraction=roll_frac,
            )
        items.append(gloves)

        items.append(
            self._craft_rare_item(
                "Boots", "Stride Treads", "Boots", armour_sub,
                ["movement speed", "maximum life", "energy shield"],
                ["cold resistance", "chaos resistance", "strength"],
                roll_fraction=roll_frac,
            )
        )

        # Amulet: Astramentis for stat-stacking when not budget/excluded, else crafted Spirit/Attr Amulet
        amulet = None
        if intent.scaling_theme == "stat_stacking" and not intent.budget_mode:
            amulet = self._pick_unique_spec("Amulet", "Astramentis", intent.exclude_uniques)
        if amulet is None:
            amulet = self._craft_rare_item(
                "Amulet", "Sovereign Talisman", "Amulet", "",
                ["spirit", "maximum life", "energy shield"],
                ["all attributes", "strength", "fire resistance"],
                roll_fraction=roll_frac,
            )
        items.append(amulet)

        items.append(
            self._craft_rare_item(
                "Ring 1", "Storm Loop", "Ring", "",
                ["maximum life", "lightning damage", "physical damage"],
                ["all attributes", "fire resistance", "cold resistance"],
                roll_fraction=roll_frac,
            )
        )
        items.append(
            self._craft_rare_item(
                "Ring 2", "Aegis Band", "Ring", "",
                ["maximum life", "cold damage", "mana"],
                ["intelligence", "lightning resistance", "chaos resistance"],
                roll_fraction=roll_frac,
            )
        )
        items.append(
            self._craft_rare_item(
                "Belt", "Girdle of Endurance", "Belt", "",
                ["maximum life", "armour", "mana"],
                ["strength", "fire resistance", "cold resistance"],
                roll_fraction=roll_frac,
            )
        )

        # 2. Gem Groups (Skill + Supports + Spirit + optional Lineage Support)
        gem_groups: list[GemGroupSpec] = []
        if intent.weapon_theme == "quarterstaff":
            skill_candidates = ["Storm Wave", "Tempest Flurry", "Falling Thunder", "Ice Strike", "Glacial Cascade"]
            active = next(
                (self._pick_gem(s, kind="skill", exclude=intent.exclude_skills) for s in skill_candidates if self._pick_gem(s, kind="skill", exclude=intent.exclude_skills)),
                None,
            ) or self._pick_gem("Storm Wave", kind="skill")
            assert active is not None
            lineage_q = "Breachlord's Amalgam" if intent.wants_lineage else None
            sups = self._pick_supports(
                ["Martial Tempo", "Primal Armament", "Lightning Infusion", "Elemental Focus", "Concentrated Effect", "Close Combat"],
                include_lineage_query=lineage_q,
                max_supports=5,
            )
            gem_groups.append(
                GemGroupSpec(
                    label="Main Quarterstaff Skill",
                    active_gem=active,
                    supports=sups,
                    weapon_set=1 if intent.wants_weapon_swap else None,
                )
            )
            if intent.wants_weapon_swap:
                swap_skill = self._pick_gem("Falling Thunder", kind="skill", exclude={active.name}) or self._pick_gem("Glacial Cascade", kind="skill", exclude={active.name})
                if swap_skill is not None:
                    gem_groups.append(
                        GemGroupSpec(
                            label="Weapon Set 2 Boss Finisher",
                            active_gem=swap_skill,
                            supports=self._pick_supports(["Concentrated Effect", "Heft", "Lightning Infusion"], max_supports=3),
                            weapon_set=2,
                        )
                    )
        elif intent.weapon_theme == "crossbow":
            skill_candidates = ["Galvanic Shards", "Shockburst Rounds", "Explosive Shot", "Permafrost Bolts"]
            active = next(
                (self._pick_gem(s, kind="skill", exclude=intent.exclude_skills) for s in skill_candidates if self._pick_gem(s, kind="skill", exclude=intent.exclude_skills)),
                None,
            ) or self._pick_gem("Explosive Shot", kind="skill")
            assert active is not None
            sups = self._pick_supports(
                ["Martial Tempo", "Primal Armament", "Lightning Infusion", "Elemental Focus", "Scattershot"],
                include_lineage_query="Breachlord's Amalgam" if intent.wants_lineage else None,
                max_supports=5,
            )
            gem_groups.append(
                GemGroupSpec(
                    label="Main Crossbow Skill",
                    active_gem=active,
                    supports=sups,
                    weapon_set=1 if intent.wants_weapon_swap else None,
                )
            )
        elif intent.weapon_theme == "bow":
            skill_candidates = ["Lightning Arrow", "Stormcaller Arrow", "Ice Shot", "Gas Arrow"]
            active = next(
                (self._pick_gem(s, kind="skill", exclude=intent.exclude_skills) for s in skill_candidates if self._pick_gem(s, kind="skill", exclude=intent.exclude_skills)),
                None,
            ) or self._pick_gem("Lightning Arrow", kind="skill")
            assert active is not None
            sups = self._pick_supports(
                ["Martial Tempo", "Primal Armament", "Lightning Infusion", "Fork", "Concentrated Effect"],
                include_lineage_query="Breachlord's Amalgam" if intent.wants_lineage else None,
                max_supports=5,
            )
            gem_groups.append(GemGroupSpec(label="Main Bow Skill", active_gem=active, supports=sups))
        elif intent.weapon_theme == "mace":
            skill_candidates = ["Rolling Slam", "Sunder", "Earthquake", "Hammer of the Gods"]
            active = next(
                (self._pick_gem(s, kind="skill", exclude=intent.exclude_skills) for s in skill_candidates if self._pick_gem(s, kind="skill", exclude=intent.exclude_skills)),
                None,
            ) or self._pick_gem("Rolling Slam", kind="skill")
            assert active is not None
            sups = self._pick_supports(
                ["Heft", "Brutality", "Martial Tempo", "Concentrated Effect", "Aftershock"],
                include_lineage_query="Arbiter's Reach" if intent.wants_lineage else None,
                max_supports=5,
            )
            gem_groups.append(GemGroupSpec(label="Main Slam Skill", active_gem=active, supports=sups))
        else:
            skill_candidates = ["Spark", "Arc", "Fireball", "Comet", "Essence Drain"]
            active = next(
                (self._pick_gem(s, kind="skill", exclude=intent.exclude_skills) for s in skill_candidates if self._pick_gem(s, kind="skill", exclude=intent.exclude_skills)),
                None,
            ) or self._pick_gem("Spark", kind="skill")
            assert active is not None
            sups = self._pick_supports(
                ["Arcane Tempo", "Controlled Destruction", "Lightning Mastery", "Concentrated Effect", "Consideration"],
                include_lineage_query="Atalui's Bloodletting" if intent.wants_lineage else None,
                max_supports=5,
            )
            gem_groups.append(GemGroupSpec(label="Main Spell Skill", active_gem=active, supports=sups))

        # Persistent Spirit Gem(s)
        spirit_candidates = (
            ["Herald of Thunder", "Wind Dancer", "Grim Feast", "Ghost Dance"]
            if intent.weapon_theme != "wand_staff"
            else ["Archmage", "Grim Feast", "Arctic Armour", "Blasphemy"]
        )
        spirit_count = 2 if intent.wants_spirit_heavy else 1
        added_spirits = 0
        for sq in spirit_candidates:
            if added_spirits >= spirit_count:
                break
            sg = self._pick_gem(sq, kind="spirit")
            if sg is not None:
                gem_groups.append(
                    GemGroupSpec(
                        label=f"Spirit Reservation: {sg.name}",
                        active_gem=sg,
                        supports=[],
                    )
                )
                added_spirits += 1

        # 3. Connected Passive Skill Tree + Ascendancy + optional Weapon Set I/II split
        notable_queries = {
            "stat_stacking": ["attribute", "strength", "intelligence", "quarterstaff", "maximum life"],
            "weapon_swap": ["weapon swap", "lightning", "quarterstaff", "critical", "maximum life"],
            "spirit_meta": ["spirit", "energy shield", "mana", "spell damage", "maximum life"],
            "lineage_bossing": ["critical", "attack damage", "elemental damage", "maximum life"],
            "defensive_ehp": ["maximum life", "armour", "evasion", "energy shield", "resistance"],
        }.get(intent.scaling_theme, ["attack damage", "critical", "maximum life", "evasion"])

        target_notables: list[int] = []
        for nq in notable_queries:
            for row in self.db.search_passives(nq, node_type="Notable", limit=6):
                if not row.get("ascendancy_name"):
                    target_notables.append(int(row["id"]))

        budget = min(92, max_passive_points_for_level(level) - (16 if intent.wants_weapon_swap else 0))
        main_nodes = self.tree_solver.solve_connected_tree(
            intent.class_name, target_notables[:8], max_points=budget
        )

        # Optional Weapon Set I/II split nodes branching directly off allocated main_nodes
        ws1_nodes: list[int] = []
        ws2_nodes: list[int] = []
        if intent.wants_weapon_swap and main_nodes:
            main_set = set(main_nodes)
            frontier = []
            for nid in main_nodes:
                if nid not in self.tree_solver.main_graph:
                    continue
                for nbr in self.tree_solver.main_graph.neighbors(nid):
                    if nbr not in main_set and self.passive_nodes.get(nbr, {}).get("is_weapon_set_eligible", 1):
                        if self.passive_nodes.get(nbr, {}).get("node_type") in ("Normal", "Notable"):
                            frontier.append(nbr)
            frontier = list(dict.fromkeys(frontier))
            if len(frontier) >= 4:
                ws1_nodes = frontier[:3]
                ws2_nodes = frontier[3:6]

        # Connected Ascendancy notables within 8-point cap
        asc_notables = [
            int(r["id"])
            for r in self.db.search_passives("", node_type="Notable", ascendancy_name=intent.ascendancy_name, limit=12)
        ]
        asc_nodes = self.tree_solver.solve_ascendancy_tree(
            intent.ascendancy_name, asc_notables[:4], max_points=MAX_ASCENDANCY_POINTS
        )

        # Atlas profile (strictly isolated)
        atlas = self._pick_atlas_profile(intent)

        slug = hashlib.sha1(f"{intent.prompt}:{intent.ascendancy_name}:{gem_groups[0].active_gem.name}:{variant_tag}".encode()).hexdigest()[:8]
        title = f"{intent.ascendancy_name} {gem_groups[0].active_gem.name} ({intent.scaling_theme.replace('_', ' ').title()})"
        scaling_vectors = [
            f"Primary skill: {gem_groups[0].active_gem.name}",
            f"Ascendancy: {intent.ascendancy_name} ({intent.class_name})",
            f"Scaling axis: {intent.scaling_theme.replace('_', ' ')}",
            f"Gear tier: {'Craftable Rare Budget' if intent.budget_mode else 'Endgame Unique + Rare'}",
        ]

        return BuildSpec(
            build_id=f"c2e-{slug}",
            title=title,
            patch_version=self.patch_version,
            archetype_summary=f"PoE 2 {self.patch_version} {title} built from prompt: {intent.prompt}",
            level=level,
            passives=PassiveAllocation(
                class_name=intent.class_name,
                ascendancy_name=intent.ascendancy_name,
                node_ids=main_nodes,
                ascendancy_node_ids=asc_nodes,
                weapon_set_1_node_ids=ws1_nodes,
                weapon_set_2_node_ids=ws2_nodes,
            ),
            items=items,
            gem_groups=gem_groups,
            main_socket_group=1,
            atlas_profile=atlas,
            scaling_vectors=scaling_vectors,
            config_profile="pinnacle_boss_clean",
        )

    # ------------------------------------------------------------------
    # Closed-loop PoB2 evaluation, symbolic repair, round-trip & ablation
    # ------------------------------------------------------------------

    def _repair_and_verify(self, spec: BuildSpec) -> VerifiedBuildReport:
        # 1. Initial headless PoB2 evaluation
        eval_res = self.pob.evaluate_build(spec)

        # 2. Symbolic repair loop if PoB2 flags attribute deficits or negative unreserved Spirit
        for _ in range(5):
            repaired = False
            # Trim Spirit reservation if negative
            if eval_res.spirit_unreserved < 0:
                for grp in reversed(spec.gem_groups):
                    if grp.active_gem.kind == "spirit" and grp.enabled:
                        grp.enabled = False
                        repaired = True
                        break

            # Identify exact missing attribute(s) reported by headless PoB2
            missing_attrs: list[str] = []
            if eval_res.str_total < eval_res.str_req:
                missing_attrs.append("strength")
            if eval_res.dex_total < eval_res.dex_req:
                missing_attrs.append("dexterity")
            if eval_res.int_total < eval_res.int_req:
                missing_attrs.append("intelligence")

            if missing_attrs:
                # Replace a non-attribute suffix on Rare jewellery/armour with a legal attribute suffix
                target_attr = missing_attrs[0]
                for item in spec.items:
                    if item.rarity != "RARE" or item.slot not in (
                        "Amulet", "Ring 1", "Ring 2", "Belt", "Gloves", "Helmet", "Boots"
                    ):
                        continue
                    base = self.db.get_base_item(item.base_name)
                    if not base:
                        continue
                    # Skip if this slot already carries a suffix for target_attr
                    if any(
                        target_attr in (s.rendered_text or "").lower()
                        for s in item.suffixes
                    ):
                        continue
                    used = {
                        (self.db.get_mod(m.mod_id) or {}).get("mod_group", "")
                        for m in item.prefixes
                    }
                    # Keep existing attribute suffixes; drop last non-attribute suffix if at 3-suffix cap
                    kept_suffixes = list(item.suffixes)
                    if len(kept_suffixes) >= 3:
                        drop_idx = next(
                            (
                                idx
                                for idx in range(len(kept_suffixes) - 1, -1, -1)
                                if not any(
                                    a in (kept_suffixes[idx].rendered_text or "").lower()
                                    for a in ("strength", "dexterity", "intelligence", "all attributes")
                                )
                            ),
                            len(kept_suffixes) - 1,
                        )
                        kept_suffixes.pop(drop_idx)
                    for s in kept_suffixes:
                        mg = (self.db.get_mod(s.mod_id) or {}).get("mod_group", "")
                        if mg:
                            used.add(mg)
                    extra = self._pick_legal_mods(
                        base,
                        "Suffix",
                        [f"to {target_attr}", target_attr, "all attributes"],
                        used,
                        item_level=item.item_level,
                        roll_fraction=0.85,
                        limit_count=1,
                    )
                    if extra:
                        item.suffixes = kept_suffixes + extra
                        repaired = True
                        break
            if not repaired:
                break
            eval_res = self.pob.evaluate_build(spec)

        # 3. Round-trip PoB2 build-code export -> decode -> fresh import verification
        first_eval, rt_eval, max_drift_pct = self.pob.round_trip_verify(spec)

        # 4. Run live single-slot ablations in headless PoB2 for conflict audit
        notable_names = {
            nid: str(self.passive_nodes[nid]["name"])
            for nid in (*spec.passives.node_ids, *spec.passives.ascendancy_node_ids)
            if nid in self.passive_nodes and self.passive_nodes[nid].get("node_type") in ("Notable", "Keystone")
        }
        ablations = self.pob.run_ablations(
            spec,
            passive_node_names=notable_names,
            max_passive_ablations=4,
            include_ascendancy=True,
            include_supports=True,
            include_items=True,
        )
        audit = build_conflict_audit(spec, first_eval, ablations)

        # 5. Populate deterministic PoE 2 Patch 0.5.5 crafting plans on equipped items
        for item in spec.items:
            if item.crafting_plan is None:
                item.crafting_plan = self.crafting_solver.plan_item(item)

        # 6. Full symbolic + PoB2 legality gate
        violations = validate_build(
            spec,
            self.db,
            self.tree_solver,
            eval_result=first_eval,
            round_trip_drift_pct=max_drift_pct,
            extra_texts=[*audit.synergies, *audit.conflicts],
        )
        has_errors = any(v.severity == "error" for v in violations)
        return VerifiedBuildReport(
            spec=spec,
            eval_result=first_eval,
            round_trip_eval=rt_eval,
            max_stat_drift_pct=max_drift_pct,
            violations=violations,
            conflict_audit=audit,
            passed_verification=(not has_errors and max_drift_pct <= 1e-4),
        )

    def recommend(self, prompt: str) -> VerifiedBuildReport:
        """Scenario 1 entry point: prompt -> verified PoE 2 build with conflict audit."""
        intent = self.parse_prompt(prompt)
        spec = self._assemble_spec(intent, variant_tag="primary")
        return self._repair_and_verify(spec)

    def branch_alternative(
        self,
        prompt: str,
        rejected: VerifiedBuildReport,
        critique: RejectionCritique,
    ) -> VerifiedBuildReport:
        """Scenario 2 Pareto branching: generate a measurably distinct verified alternative."""
        intent = self.parse_prompt(prompt)
        rej_spec = rejected.spec
        rej_skill = rej_spec.gem_groups[0].active_gem.name
        rej_asc = rej_spec.passives.ascendancy_name

        # Penalize overlap with rejected build along the user's critique axis
        intent.exclude_skills.add(rej_skill)

        alt_ascs = [a for a in self.asc_by_class.get(intent.class_name, []) if a != rej_asc]
        if critique.reason_code == "too_squishy":
            intent.defensive_focus = True
            intent.scaling_theme = "defensive_ehp"
            if alt_ascs:
                intent.ascendancy_name = alt_ascs[0]
        elif critique.reason_code == "too_expensive_gear":
            intent.budget_mode = True
            intent.exclude_uniques.update(
                i.name for i in rej_spec.items if i.rarity == "UNIQUE"
            )
        elif critique.reason_code == "different_ascendancy":
            if alt_ascs:
                intent.ascendancy_name = alt_ascs[0]
        elif critique.reason_code == "spirit_tight":
            intent.wants_spirit_heavy = False
            intent.scaling_theme = "defensive_ehp"
        elif critique.reason_code == "different_skill":
            intent.scaling_theme = "crit_elemental"
        else:
            # General Pareto branch: shift BOTH primary skill AND Ascendancy/gear tier
            if alt_ascs:
                intent.ascendancy_name = alt_ascs[0]
            intent.defensive_focus = not intent.defensive_focus
            intent.scaling_theme = "defensive_ehp" if intent.defensive_focus else "crit_elemental"

        spec = self._assemble_spec(intent, variant_tag=f"branch-{critique.reason_code}")
        return self._repair_and_verify(spec)
