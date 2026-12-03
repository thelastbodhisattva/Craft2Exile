"""Deterministic Gem, Weapon-Type, Spirit, Attribute, and Lineage Support legality validator."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from craft2exile.schemas import BuildSpec, PobEvalResult, ValidationViolation


def _parse_json_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x) for x in val]
    if isinstance(val, str) and val:
        try:
            parsed = json.loads(val)
            return [str(x) for x in parsed] if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def _equipped_weapon_types(spec: BuildSpec, db: Any, weapon_set: int | None) -> set[str]:
    """Return normalized item_type / sub_type strings for equipped weapons in the relevant weapon set."""
    if weapon_set == 2:
        slots = {"Weapon 1 Swap", "Weapon 2 Swap"}
    elif weapon_set == 1:
        slots = {"Weapon 1", "Weapon 2"}
    else:
        slots = {"Weapon 1", "Weapon 2", "Weapon 1 Swap", "Weapon 2 Swap"}

    types: set[str] = set()
    for item in spec.items:
        if item.slot not in slots:
            continue
        base = db.get_base_item(item.base_name)
        if base:
            if base.get("item_type"):
                types.add(str(base["item_type"]).lower())
            if base.get("sub_type"):
                types.add(str(base["sub_type"]).lower())
            for t in _parse_json_list(base.get("tags_json")):
                types.add(t.lower())
    return types


def validate_gems(
    spec: BuildSpec,
    db: Any,
    eval_result: PobEvalResult | None = None,
) -> list[ValidationViolation]:
    """Validate gem existence, support roles, weapon restrictions, Lineage limits, attributes, and Spirit."""
    violations: list[ValidationViolation] = []

    # Check if Solus Ipse is equipped (grants +2 additional copies of each Lineage Support Gem)
    has_solus_ipse = any(
        item.rarity == "UNIQUE" and "solus ipse" in item.name.lower()
        for item in spec.items
    )
    max_lineage_copies = 3 if has_solus_ipse else 1
    lineage_counts: Counter[str] = Counter()

    for grp in spec.gem_groups:
        if not grp.enabled:
            continue

        # Validate active gem
        active_row = db.get_gem(grp.active_gem.gem_id) or db.get_gem(grp.active_gem.name)
        if active_row is None:
            violations.append(
                ValidationViolation(
                    category="gem_legality",
                    severity="error",
                    message=f"Gem group '{grp.label}': unknown active gem '{grp.active_gem.name}'.",
                )
            )
        else:
            if active_row.get("kind") in ("support", "lineage_support"):
                violations.append(
                    ValidationViolation(
                        category="gem_legality",
                        severity="error",
                        message=f"Gem group '{grp.label}': '{grp.active_gem.name}' is a support gem, not an active/spirit skill.",
                    )
                )

            # Check weapon-type restrictions if recorded on the skill
            req_weapons = [w.lower() for w in _parse_json_list(active_row.get("weapon_types_json"))]
            if req_weapons:
                equipped = _equipped_weapon_types(spec, db, grp.weapon_set)
                # Match if any required weapon token overlaps any equipped weapon type/tag
                if not any(
                    any(rw in eq or eq in rw for eq in equipped)
                    for rw in req_weapons
                ):
                    violations.append(
                        ValidationViolation(
                            category="gem_legality",
                            severity="error",
                            message=(
                                f"Gem group '{grp.label}': '{grp.active_gem.name}' requires weapon type "
                                f"{req_weapons}, not satisfied by equipped weapons {sorted(equipped)}."
                            ),
                        )
                    )

        # Validate support gems in this group
        seen_in_group: set[str] = set()
        for sup in grp.supports:
            if not sup.enabled:
                continue
            sup_row = db.get_gem(sup.gem_id) or db.get_gem(sup.name)
            if sup_row is None:
                violations.append(
                    ValidationViolation(
                        category="gem_legality",
                        severity="error",
                        message=f"Gem group '{grp.label}': unknown support gem '{sup.name}'.",
                    )
                )
                continue

            canon_name = str(sup_row.get("name") or sup.name)
            if sup_row.get("kind") not in ("support", "lineage_support"):
                violations.append(
                    ValidationViolation(
                        category="gem_legality",
                        severity="error",
                        message=f"Gem group '{grp.label}': '{canon_name}' is not a support gem.",
                    )
                )

            if canon_name in seen_in_group:
                violations.append(
                    ValidationViolation(
                        category="gem_legality",
                        severity="error",
                        message=f"Gem group '{grp.label}': duplicate support gem '{canon_name}' in same skill.",
                    )
                )
            seen_in_group.add(canon_name)

            if int(sup_row.get("is_lineage") or 0) == 1 or sup.kind == "lineage_support":
                lineage_counts[canon_name] += 1

    # Enforce PoE 2 Lineage Support global copy limit
    for lineage_name, count in lineage_counts.items():
        if count > max_lineage_copies:
            violations.append(
                ValidationViolation(
                    category="lineage_limit",
                    severity="error",
                    message=(
                        f"Lineage Support '{lineage_name}' socketed {count} times across skills "
                        f"(max {max_lineage_copies} in PoE 2 without Solus Ipse)."
                    ),
                )
            )

    # Check headless PoB2 attribute and Spirit requirements if eval_result is available
    if eval_result is not None:
        if eval_result.str_total + 1e-6 < eval_result.str_req:
            violations.append(
                ValidationViolation(
                    category="attributes",
                    severity="error",
                    message=f"Unsatisfied Strength: total {eval_result.str_total:.0f} < required {eval_result.str_req:.0f}.",
                )
            )
        if eval_result.dex_total + 1e-6 < eval_result.dex_req:
            violations.append(
                ValidationViolation(
                    category="attributes",
                    severity="error",
                    message=f"Unsatisfied Dexterity: total {eval_result.dex_total:.0f} < required {eval_result.dex_req:.0f}.",
                )
            )
        if eval_result.int_total + 1e-6 < eval_result.int_req:
            violations.append(
                ValidationViolation(
                    category="attributes",
                    severity="error",
                    message=f"Unsatisfied Intelligence: total {eval_result.int_total:.0f} < required {eval_result.int_req:.0f}.",
                )
            )
        if eval_result.spirit_unreserved < -1e-6:
            violations.append(
                ValidationViolation(
                    category="spirit_budget",
                    severity="error",
                    message=(
                        f"Negative unreserved Spirit: {eval_result.spirit_unreserved:.0f} "
                        f"(total Spirit {eval_result.spirit_total:.0f})."
                    ),
                )
            )

    return violations
