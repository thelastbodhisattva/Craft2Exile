"""Deterministic PoE 2 Patch 0.5.5 Rare crafting probability solver.

Computes exact conditional mod-pool spawn probabilities, expected attempts,
P90 budgets, Patch 0.5 single-crafted-slot enforcement, Omen of Whittling
req_level vulnerability auditing, and endgame finishes (Runes/Soul Cores,
Verisium Runeforging, Liquid Emotions, Abyssal Desecration) directly from
Craft2Exile's ground-truth SQLite database.
"""

from __future__ import annotations

import math
from typing import Any, Literal, Optional

from craft2exile.crafting.monte_carlo import exact_without_replacement_hit_prob
from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.schemas import CraftingStepSpec, ItemCraftingPlan, ItemSpec, ModSelection

# Mapping from PoB2 base item_type to augment category search terms in augments table
_AUGMENT_CATEGORY_MAP: dict[str, list[str]] = {
    "Warstaff": ["Quarterstaves", "Martial Weapon", "Weapon"],
    "Staff": ["Staves", "Caster Weapon", "Weapon"],
    "Wand": ["Wands", "Caster Weapon", "Weapon"],
    "Sceptre": ["Sceptres", "Weapon"],
    "Bow": ["Bows", "Martial Weapon", "Weapon"],
    "Crossbow": ["Crossbows", "Martial Weapon", "Weapon"],
    "One Hand Mace": ["One Hand Maces", "Martial Weapon", "Weapon"],
    "Two Hand Mace": ["Two Hand Maces", "Martial Weapon", "Weapon"],
    "One Hand Sword": ["One Hand Swords", "Martial Weapon", "Weapon"],
    "Two Hand Sword": ["Two Hand Swords", "Martial Weapon", "Weapon"],
    "One Hand Axe": ["One Hand Axes", "Martial Weapon", "Weapon"],
    "Two Hand Axe": ["Two Hand Axes", "Martial Weapon", "Weapon"],
    "Spear": ["Spears", "Martial Weapon", "Weapon"],
    "Flail": ["Flails", "Martial Weapon", "Weapon"],
    "Dagger": ["Daggers", "Martial Weapon", "Weapon"],
    "Claw": ["Claws", "Martial Weapon", "Weapon"],
    "Talisman": ["Talismans", "Weapon"],
    "Body Armour": ["Body Armour"],
    "Helmet": ["Helmet"],
    "Gloves": ["Gloves"],
    "Boots": ["Boots"],
    "Shield": ["Shield"],
    "Buckler": ["Shield", "Buckler"],
    "Focus": ["Focus"],
    "Quiver": ["Quiver"],
    "Ring": ["Ring"],
    "Amulet": ["Amulet"],
    "Belt": ["Belt"],
}

# Exalted Orb tiers in PoE 2 Patch 0.5.5: (name, min_mod_level, cost_rank)
EXALT_TIERS: tuple[tuple[str, int, int], ...] = (
    ("Exalted Orb", 1, 1),
    ("Greater Exalted Orb", 35, 2),
    ("Perfect Exalted Orb", 50, 3),
)


def _calc_attempts(success_prob: float) -> tuple[float, int]:
    """Return (expected_attempts, p90_attempts) for geometric trials with probability p."""
    p = max(1e-12, min(1.0, float(success_prob)))
    expected = 1.0 / p
    if p >= 1.0 - 1e-12:
        return 1.0, 1
    p90 = max(1, math.ceil(math.log(0.10) / math.log(1.0 - p)))
    return round(expected, 4), int(p90)


class CraftingProbabilitySolver:
    """Deterministic PoE 2 Patch 0.5.5 crafting plan & probability solver."""

    def __init__(self, db: Craft2ExileDB) -> None:
        self.db = db
        self.meta = db.get_meta()
        self.patch_version = self.meta.get("patch_version", "0.5.5.10")

    def _resolve_target_mods(
        self, selections: list[ModSelection], side: Literal["Prefix", "Suffix"]
    ) -> list[dict[str, Any]]:
        resolved: list[dict[str, Any]] = []
        for sel in selections:
            m = self.db.get_mod(sel.mod_id)
            if m is None:
                continue
            resolved.append(
                {
                    "id": m["id"],
                    "side": side,
                    "mod_group": m.get("mod_group") or "",
                    "req_level": int(m.get("req_level") or 1),
                    "stat_text": sel.rendered_text or m.get("stat_text") or m["id"],
                    "affix": m.get("affix") or "",
                    "mod_family": m.get("mod_family") or "Item",
                }
            )
        return resolved

    def _find_best_essence_opener(
        self, item_type: str, target_mods: list[dict[str, Any]]
    ) -> Optional[tuple[dict[str, Any], dict[str, Any]]]:
        """Pick the highest-value target affix matching a legal Essence/Greater Essence."""
        essences = self.db.get_essences(item_type=item_type)
        # Prefer Greater > Normal > Lesser for openers (Perfect Essence is a late-stage
        # crystallisation swap unless the target mod itself is Perfect-only).
        tier_priority = {"Greater": 4, "Normal": 3, "Lesser": 2, "Perfect": 1, "Corrupted": 0}

        best_exact: Optional[tuple[tuple[int, int, int], dict[str, Any], dict[str, Any]]] = None
        best_group: Optional[tuple[tuple[int, int, int], dict[str, Any], dict[str, Any]]] = None

        for target in target_mods:
            tid = target["id"]
            tgroup = target["mod_group"]
            treq = target["req_level"]
            for ess in essences:
                tk = ess.get("tier_kind", "Normal")
                if tk == "Corrupted":
                    continue
                slot_mod_id = (ess.get("mods_by_slot") or {}).get(item_type)
                if not slot_mod_id:
                    continue
                # Skip display-only placeholder essence mods if not directly matching
                if slot_mod_id == tid:
                    score = (tier_priority.get(tk, 0), treq, int(ess.get("tier_level") or 0))
                    if best_exact is None or score > best_exact[0]:
                        best_exact = (score, ess, target)
                elif tk in ("Greater", "Normal", "Lesser"):
                    ess_mod = self.db.get_mod(slot_mod_id)
                    if ess_mod and ess_mod.get("mod_group") and ess_mod["mod_group"] == tgroup:
                        # Only match group if essence mod level is reasonably close (within 15 ilvl)
                        ereq = int(ess_mod.get("req_level") or 0)
                        if ereq >= treq - 15:
                            score = (tier_priority.get(tk, 0), ereq, int(ess.get("tier_level") or 0))
                            if best_group is None or score > best_group[0]:
                                best_group = (score, ess, target)

        if best_exact is not None:
            return best_exact[1], best_exact[2]
        if best_group is not None:
            return best_group[1], best_group[2]
        return None

    def _choose_best_exalt_orb(
        self,
        base_name: str,
        side: Literal["Prefix", "Suffix"],
        item_level: int,
        target_mod: dict[str, Any],
        excluded_groups: set[str],
    ) -> tuple[str, int, int, int, float]:
        """Select optimal Exalted Orb tier (Normal/Greater/Perfect) maximizing success_prob.

        Returns `(orb_name, min_mod_level, weight_num, weight_den, success_prob)`.
        """
        t_req = int(target_mod["req_level"])
        tid = target_mod["id"]
        best: Optional[tuple[float, int, str, int, int, int]] = None

        for orb_name, min_lvl, cost_rank in EXALT_TIERS:
            if t_req < min_lvl:
                continue
            pool = self.db.get_legal_mod_pool(
                base_name=base_name,
                affix_side=side,
                item_level=item_level,
                min_mod_level=min_lvl,
                excluded_groups=excluded_groups,
            )
            if not pool:
                continue
            w_den = sum(int(m["weight"]) for m in pool)
            w_num = sum(int(m["weight"]) for m in pool if m["id"] == tid)
            if w_num <= 0 or w_den <= 0:
                continue
            p = w_num / w_den
            # Maximize p; break exact ties in favor of lower cost_rank (cheaper orb)
            candidate_key = (p, -cost_rank)
            if best is None or candidate_key > (best[0], best[1]):
                best = (p, -cost_rank, orb_name, min_lvl, w_num, w_den)

        if best is None:
            # Fallback if mod is non-standard / exclusive: query full pool at min_mod_level=1
            pool = self.db.get_legal_mod_pool(
                base_name=base_name,
                affix_side=side,
                item_level=item_level,
                min_mod_level=1,
                excluded_groups=excluded_groups,
            )
            w_den = max(1, sum(int(m["weight"]) for m in pool))
            return ("Exalted Orb", 1, 1, w_den, 1.0 / w_den)

        p, _, orb_name, min_lvl, w_num, w_den = best
        return orb_name, min_lvl, w_num, w_den, p

    @staticmethod
    def _resolve_slot_type(base: Optional[dict[str, Any]]) -> str:
        """Resolve PoB2 base item into Essence.lua / augment slot key (e.g. Warstaff, Buckler)."""
        if not base:
            return ""
        tags = set(str(t) for t in (base.get("tags") or []))
        sub_type = str(base.get("sub_type") or "")
        item_type = str(base.get("item_type") or "")
        if sub_type == "Warstaff" or "warstaff" in tags:
            return "Warstaff"
        if sub_type == "Buckler" or "buckler" in tags:
            return "Buckler"
        return item_type

    def _recommend_runes(self, item: ItemSpec, base: dict[str, Any]) -> list[str]:
        if item.runes:
            return list(item.runes)
        socket_limit = int(base.get("socket_limit") or 0)
        if socket_limit <= 0:
            return []
        item_type = self._resolve_slot_type(base)
        cats = _AUGMENT_CATEGORY_MAP.get(item_type, [item_type])
        found: list[str] = []
        seen: set[str] = set()
        for cat in cats:
            for aug in self.db.get_augments(category=cat):
                aname = str(aug.get("name") or "")
                if aname and aname not in seen and aug.get("type_id") in ("Rune", "SoulCore"):
                    seen.add(aname)
                    found.append(aname)
                    if len(found) >= 3:
                        return found
        return found

    def _build_whittling_audit(
        self, target_mods: list[dict[str, Any]]
    ) -> tuple[Optional[int], Optional[str], bool]:
        """Compute Omen of Whittling lowest req_level and vulnerability warning.

        Returns `(lowest_req_level, warning_text, is_whittling_safe_for_cleanup)`.
        """
        if not target_mods:
            return None, None, False
        levels = [int(m["req_level"]) for m in target_mods]
        min_req = min(levels)
        max_req = max(levels)
        low_mods = [m for m in target_mods if int(m["req_level"]) == min_req]
        low_desc = ", ".join(f"{m['id']} (req_level={m['req_level']})" for m in low_mods[:2])

        if min_req < max_req or min_req < 50:
            warning = (
                f"Omen of Whittling removes strictly the modifier with the lowest req_level "
                f"(NOT lowest tier number). Lowest desired affix on this item is {low_desc}: "
                f"if a higher-req_level junk affix (req_level > {min_req}) rolls, Whittling will "
                f"accidentally delete your desired low-req_level affix! Use Omen of Sinistral/Dextral "
                f"Erasure + Chaos Orb instead when protecting low-req_level affixes."
            )
            return min_req, warning, False

        warning = (
            f"Omen of Whittling removes strictly the modifier with the lowest req_level "
            f"(NOT lowest tier number). All desired affixes have req_level >= {min_req} "
            f"(lowest: {low_desc}), so Whittling safely targets any unwanted affix with "
            f"req_level < {min_req}."
        )
        return min_req, warning, True

    def plan_item(
        self,
        item: ItemSpec,
        include_desecration_step: bool = False,
    ) -> Optional[ItemCraftingPlan]:
        """Generate a deterministic Patch 0.5.5 crafting plan for a Rare (or socketed Unique) item."""
        base = self.db.get_base_item(item.base_name)
        item_type = self._resolve_slot_type(base)
        socket_limit = int(base.get("socket_limit") or 0) if base else 0

        verisium_rows = self.db.get_verisium_crafts(item.base_name)
        verisium_option = verisium_rows[0]["result_name"] if verisium_rows else None

        emotion_option: Optional[str] = None
        if item_type == "Amulet":
            emotions = self.db.get_liquid_emotions(radius_jewel=False)
            if emotions:
                emotion_option = (
                    f"Instill Amulet Notable Passive via 3x Liquid Emotions "
                    f"(e.g. {emotions[0]['name']})"
                )
        elif "Jewel" in item_type:
            emotions = self.db.get_liquid_emotions(radius_jewel=False)
            if emotions:
                emotion_option = f"Craft Jewel affix via {emotions[0]['name']}"

        recommended_runes = self._recommend_runes(item, base or {})

        # Uniques: return None unless endgame finishes (runes / Verisium / Anoint) apply
        if item.rarity == "UNIQUE":
            if not (recommended_runes or verisium_option or emotion_option):
                return None
            steps: list[CraftingStepSpec] = []
            budget: dict[str, int] = {}
            step_num = 1
            if recommended_runes and socket_limit > 0:
                rune_name = recommended_runes[0]
                steps.append(
                    CraftingStepSpec(
                        step_num=step_num,
                        phase="rune_socket",
                        action_label=f"Socket {rune_name} into {item.base_name}",
                        currencies_used=["Artificer's Orb", rune_name],
                        target_stat_text=f"Socket up to {socket_limit}x {rune_name}",
                        pool_weight_num=1,
                        pool_weight_den=1,
                        success_prob=1.0,
                        expected_attempts=1.0,
                        p90_attempts=1,
                        rule_note="Unique item socket finish via Artificer's Orb + Rune/Soul Core.",
                    )
                )
                budget["Artificer's Orb"] = budget.get("Artificer's Orb", 0) + socket_limit
                budget[rune_name] = budget.get(rune_name, 0) + socket_limit
                step_num += 1
            if verisium_option:
                steps.append(
                    CraftingStepSpec(
                        step_num=step_num,
                        phase="verisium_runeforge",
                        action_label=f"Verisium Runeforge -> {verisium_option}",
                        currencies_used=["Verisium Runeforge"],
                        target_stat_text=f"Transform base into {verisium_option}",
                        pool_weight_num=1,
                        pool_weight_den=1,
                        success_prob=1.0,
                        expected_attempts=1.0,
                        p90_attempts=1,
                        rule_note="Verisium Runeforging/Runemastering transformation from VerisiumCrafts.lua.",
                    )
                )
                step_num += 1
            if emotion_option:
                steps.append(
                    CraftingStepSpec(
                        step_num=step_num,
                        phase="distilled_emotion",
                        action_label="Liquid Emotion Instillation",
                        currencies_used=["Liquid Emotion (x3)"],
                        target_stat_text=emotion_option,
                        pool_weight_num=1,
                        pool_weight_den=1,
                        success_prob=1.0,
                        expected_attempts=1.0,
                        p90_attempts=1,
                        rule_note="Instill Amulet or Jewel with Liquid Emotions.",
                    )
                )
            return ItemCraftingPlan(
                patch_version=self.patch_version,
                crafted_slot_used=False,
                steps=steps,
                recommended_runes=recommended_runes,
                verisium_option=verisium_option,
                emotion_instill_option=emotion_option,
                total_currency_budget=budget,
            )

        # RARE / MAGIC / NORMAL crafting plan
        prefix_mods = self._resolve_target_mods(item.prefixes, "Prefix")
        suffix_mods = self._resolve_target_mods(item.suffixes, "Suffix")
        all_targets = prefix_mods + suffix_mods

        steps = []
        budget = {}
        excluded_groups: set[str] = set()
        placed_ids: set[str] = set()
        crafted_slot_used = False
        step_num = 1

        def _add_budget(currencies: list[str], omen: Optional[str], mult: int) -> None:
            for c in currencies:
                budget[c] = budget.get(c, 0) + mult
            if omen:
                budget[omen] = budget.get(omen, 0) + mult

        # Phase A: Essence / Greater Essence Opener (Patch 0.5 single crafted-slot rule)
        opener = self._find_best_essence_opener(item_type, all_targets) if base else None
        if opener is not None:
            ess, target = opener
            ess_name = str(ess["name"])
            crafted_slot_used = True
            placed_ids.add(target["id"])
            if target["mod_group"]:
                excluded_groups.add(target["mod_group"])
            steps.append(
                CraftingStepSpec(
                    step_num=step_num,
                    phase="opener_essence",
                    action_label=f"Apply {ess_name} for {target['side']} ({target['id']})",
                    currencies_used=[ess_name],
                    omen_used=None,
                    target_mod_id=target["id"],
                    target_stat_text=target["stat_text"],
                    pool_weight_num=1,
                    pool_weight_den=1,
                    success_prob=1.0,
                    expected_attempts=1.0,
                    p90_attempts=1,
                    rule_note=(
                        "Patch 0.5 single crafted-modifier-slot rule: Essences, Perfect Essences, "
                        "and Alloys share 1 crafted slot per item. crafted_slot_used=True; no "
                        "second Essence/Alloy may be scheduled without replacing this slot."
                    ),
                )
            )
            _add_budget([ess_name], None, 1)
            step_num += 1

        # Remaining target affixes ordered by highest req_level first
        remaining = [m for m in all_targets if m["id"] not in placed_ids]
        remaining.sort(key=lambda m: (-m["req_level"], m["side"], m["id"]))

        # Reserve the final remaining affix for surgical Chaos cleanup when >= 4 total affixes
        cleanup_target: Optional[dict[str, Any]] = None
        if len(all_targets) >= 4 and len(remaining) >= 1:
            cleanup_target = remaining.pop()

        # Phase B: Optional Fracturing Lock when >= 4 total affixes
        fracture_scheduled = False
        if len(all_targets) >= 4 and len(remaining) >= 1:
            # Lock the highest-rarity remaining affix (1-in-4 Fracturing Orb lock on 4-mod Rare)
            lock_target = remaining[0]
            p_frac = 0.25
            exp_frac, p90_frac = _calc_attempts(p_frac)
            steps.append(
                CraftingStepSpec(
                    step_num=step_num,
                    phase="fracture_lock",
                    action_label=f"Fracturing Orb lock on {lock_target['id']} (4-mod Rare)",
                    currencies_used=["Fracturing Orb"],
                    omen_used=None,
                    target_mod_id=lock_target["id"],
                    target_stat_text=lock_target["stat_text"],
                    pool_weight_num=1,
                    pool_weight_den=4,
                    success_prob=p_frac,
                    expected_attempts=exp_frac,
                    p90_attempts=p90_frac,
                    rule_note=(
                        "Fracturing Orb requires >= 4 modifiers on a Rare and locks 1 uniformly "
                        "at random (1/4 = 25%, E=4.0, P90=9), isolating downstream Omen Exalt/Chaos steps."
                    ),
                )
            )
            _add_budget(["Fracturing Orb"], None, p90_frac)
            fracture_scheduled = True
            step_num += 1

        # Phase C: Targeted Omen Exaltation slams (Sinistral=Prefix, Dextral=Suffix)
        for target in remaining:
            side: Literal["Prefix", "Suffix"] = target["side"]
            omen = (
                "Omen of Sinistral Exaltation"
                if side == "Prefix"
                else "Omen of Dextral Exaltation"
            )
            orb_name, min_lvl, w_num, w_den, p = self._choose_best_exalt_orb(
                base_name=item.base_name,
                side=side,
                item_level=item.item_level,
                target_mod=target,
                excluded_groups=excluded_groups,
            )
            exp_att, p90_att = _calc_attempts(p)
            note = (
                f"{omen} restricts slam to {side}; {orb_name} enforces min_mod_level={min_lvl} "
                f"at ilvl {item.item_level} ({w_num}/{w_den} pool weight)."
            )
            if crafted_slot_used:
                note += " Crafted slot already occupied; using pure Omen Exaltation."
            steps.append(
                CraftingStepSpec(
                    step_num=step_num,
                    phase="omen_exalt",
                    action_label=f"{omen} + {orb_name} -> {target['id']}",
                    currencies_used=[orb_name],
                    omen_used=omen,
                    target_mod_id=target["id"],
                    target_stat_text=target["stat_text"],
                    pool_weight_num=w_num,
                    pool_weight_den=w_den,
                    success_prob=p,
                    expected_attempts=exp_att,
                    p90_attempts=p90_att,
                    rule_note=note,
                )
            )
            _add_budget([orb_name], omen, p90_att)
            placed_ids.add(target["id"])
            if target["mod_group"]:
                excluded_groups.add(target["mod_group"])
            step_num += 1

        # Phase D: Surgical Replacement via Chaos Orb + Omen of Whittling or Sinistral/Dextral Erasure
        whittle_min_lvl, whittle_warning, whittle_safe = self._build_whittling_audit(all_targets)
        if cleanup_target is not None:
            side = cleanup_target["side"]
            pool = self.db.get_legal_mod_pool(
                base_name=item.base_name,
                affix_side=side,
                item_level=item.item_level,
                min_mod_level=1,
                excluded_groups=excluded_groups,
            )
            w_den = max(1, sum(int(m["weight"]) for m in pool))
            w_num = sum(int(m["weight"]) for m in pool if m["id"] == cleanup_target["id"])
            if w_num <= 0:
                w_num = 1
            p_chaos = w_num / w_den
            exp_c, p90_c = _calc_attempts(p_chaos)

            if whittle_safe:
                phase: Literal["omen_whittle_chaos", "omen_erasure_chaos"] = "omen_whittle_chaos"
                omen = "Omen of Whittling"
                rule_note = (
                    f"PoE 2 Chaos Orb removes 1 mod and adds 1 mod. {omen} targets strictly the "
                    f"lowest req_level mod (safe here: all desired mods >= req_level {whittle_min_lvl})."
                )
            else:
                phase = "omen_erasure_chaos"
                omen = (
                    "Omen of Sinistral Erasure"
                    if side == "Prefix"
                    else "Omen of Dextral Erasure"
                )
                rule_note = (
                    f"PoE 2 Chaos Orb removes 1 mod and adds 1 mod. Using {omen} instead of Omen of "
                    f"Whittling to protect desired low-req_level affix (req_level={whittle_min_lvl})."
                )

            steps.append(
                CraftingStepSpec(
                    step_num=step_num,
                    phase=phase,
                    action_label=f"{omen} + Chaos Orb -> {cleanup_target['id']}",
                    currencies_used=["Chaos Orb"],
                    omen_used=omen,
                    target_mod_id=cleanup_target["id"],
                    target_stat_text=cleanup_target["stat_text"],
                    pool_weight_num=w_num,
                    pool_weight_den=w_den,
                    success_prob=p_chaos,
                    expected_attempts=exp_c,
                    p90_attempts=p90_c,
                    rule_note=rule_note,
                )
            )
            _add_budget(["Chaos Orb"], omen, p90_c)
            placed_ids.add(cleanup_target["id"])
            if cleanup_target["mod_group"]:
                excluded_groups.add(cleanup_target["mod_group"])
            step_num += 1

        # Optional Abyssal Bone Desecration 3-choice reveal without replacement
        if include_desecration_step:
            desec_pool = self.db.get_desecration_mods(
                base_name=item.base_name,
                item_level=item.item_level,
                excluded_groups=excluded_groups,
            )
            if not desec_pool:
                # Fallback to full desecration pool if base_name has specialized jewel/equipment tags
                desec_pool = self.db.get_desecration_mods(
                    base_name=None,
                    item_level=item.item_level,
                    excluded_groups=excluded_groups,
                )
            if desec_pool:
                target_desec = desec_pool[0]
                pw = [(m["id"], m["mod_group"], int(m["weight"])) for m in desec_pool]
                p_desec = exact_without_replacement_hit_prob(
                    pw, {target_desec["id"]}, draws_without_replacement=3
                )
                exp_d, p90_d = _calc_attempts(p_desec)
                w_den = sum(int(m["weight"]) for m in desec_pool)
                w_num = int(target_desec["weight"])
                steps.append(
                    CraftingStepSpec(
                        step_num=step_num,
                        phase="desecration_reveal",
                        action_label=f"Abyssal Bone 3-Choice Reveal -> {target_desec['id']}",
                        currencies_used=["Abyssal Bone"],
                        omen_used="Omen of Abyssal Echoes",
                        target_mod_id=target_desec["id"],
                        target_stat_text=target_desec["stat_text"],
                        pool_weight_num=w_num,
                        pool_weight_den=w_den,
                        success_prob=p_desec,
                        expected_attempts=exp_d,
                        p90_attempts=p90_d,
                        rule_note=(
                            "3-choice unveil without replacement: 1 - prod_{k=0..2}(W_total - W_target - k)/(W_total - k). "
                            "On miss, remove cleanly via Omen of Light + Orb of Annulment and retry."
                        ),
                    )
                )
                _add_budget(["Abyssal Bone"], "Omen of Abyssal Echoes", p90_d)
                step_num += 1

        # Phase E: Endgame finishes (Rune/Soul Core socketing, Verisium Runeforging, Liquid Emotions)
        if recommended_runes and socket_limit > 0:
            rune_name = recommended_runes[0]
            steps.append(
                CraftingStepSpec(
                    step_num=step_num,
                    phase="rune_socket",
                    action_label=f"Artificer's Orb + Socket {socket_limit}x {rune_name}",
                    currencies_used=["Artificer's Orb", rune_name],
                    omen_used=None,
                    target_mod_id=None,
                    target_stat_text=f"Add {socket_limit} socket(s) and insert {rune_name}",
                    pool_weight_num=1,
                    pool_weight_den=1,
                    success_prob=1.0,
                    expected_attempts=1.0,
                    p90_attempts=1,
                    rule_note=f"Deterministic socket finish (socket_limit={socket_limit} for {item.base_name}).",
                )
            )
            _add_budget(["Artificer's Orb", rune_name], None, socket_limit)
            step_num += 1

        if verisium_option:
            steps.append(
                CraftingStepSpec(
                    step_num=step_num,
                    phase="verisium_runeforge",
                    action_label=f"Verisium Runeforge -> {verisium_option}",
                    currencies_used=["Verisium Runeforge"],
                    omen_used=None,
                    target_mod_id=None,
                    target_stat_text=f"Upgrade base to {verisium_option}",
                    pool_weight_num=1,
                    pool_weight_den=1,
                    success_prob=1.0,
                    expected_attempts=1.0,
                    p90_attempts=1,
                    rule_note="Verisium Runeforging transformation available for this base item.",
                )
            )
            _add_budget(["Verisium Runeforge"], None, 1)
            step_num += 1

        if emotion_option:
            steps.append(
                CraftingStepSpec(
                    step_num=step_num,
                    phase="distilled_emotion",
                    action_label="Liquid Emotion Instillation",
                    currencies_used=["Liquid Emotion (x3)"],
                    omen_used=None,
                    target_mod_id=None,
                    target_stat_text=emotion_option,
                    pool_weight_num=1,
                    pool_weight_den=1,
                    success_prob=1.0,
                    expected_attempts=1.0,
                    p90_attempts=1,
                    rule_note="Deterministic Amulet/Jewel Liquid Emotion finish.",
                )
            )
            _add_budget(["Liquid Emotion (x3)"], None, 1)
            step_num += 1

        return ItemCraftingPlan(
            patch_version=self.patch_version,
            crafted_slot_used=crafted_slot_used,
            whittling_lowest_req_level=whittle_min_lvl,
            whittling_warning=whittle_warning,
            steps=steps,
            recommended_runes=recommended_runes,
            verisium_option=verisium_option,
            emotion_instill_option=emotion_option,
            total_currency_budget=budget,
        )
