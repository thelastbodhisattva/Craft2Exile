"""Deterministic equipment and crafting legality validator against pinned PoE 2 game tables."""

from __future__ import annotations

import json
from typing import Any

from craft2exile.schemas import BuildSpec, ItemSpec, ValidationViolation

MAX_RARE_PREFIXES = 3
MAX_RARE_SUFFIXES = 3
MAX_MAGIC_PREFIXES = 1
MAX_MAGIC_SUFFIXES = 1


def _parse_json_list(val: Any) -> list:
    if isinstance(val, list):
        return val
    if isinstance(val, str) and val:
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def validate_items(spec: BuildSpec, db: Any) -> list[ValidationViolation]:
    """Validate all items in a BuildSpec against canonical base_items, uniques, and mods tables."""
    violations: list[ValidationViolation] = []

    for item in spec.items:
        base = db.get_base_item(item.base_name)
        if base is None:
            violations.append(
                ValidationViolation(
                    category="item_affix",
                    severity="error",
                    message=f"Slot '{item.slot}': unknown PoE 2 base item '{item.base_name}'.",
                )
            )
            continue

        # Check socket/rune limit
        socket_limit = int(base.get("socket_limit") or 0)
        if item.runes and socket_limit > 0 and len(item.runes) > socket_limit:
            violations.append(
                ValidationViolation(
                    category="item_affix",
                    severity="error",
                    message=(
                        f"Slot '{item.slot}' ({item.base_name}): {len(item.runes)} runes exceed "
                        f"socket limit of {socket_limit}."
                    ),
                )
            )

        if item.rarity == "UNIQUE":
            uniq = db.get_unique(item.name)
            if uniq is None:
                violations.append(
                    ValidationViolation(
                        category="item_affix",
                        severity="error",
                        message=f"Slot '{item.slot}': unknown PoE 2 Unique item '{item.name}'.",
                    )
                )
            continue

        # Check prefix/suffix count caps by rarity
        if item.rarity == "RARE":
            if len(item.prefixes) > MAX_RARE_PREFIXES:
                violations.append(
                    ValidationViolation(
                        category="item_affix",
                        severity="error",
                        message=(
                            f"Slot '{item.slot}' ({item.name}): {len(item.prefixes)} prefixes "
                            f"exceed PoE 2 Rare cap of {MAX_RARE_PREFIXES}."
                        ),
                    )
                )
            if len(item.suffixes) > MAX_RARE_SUFFIXES:
                violations.append(
                    ValidationViolation(
                        category="item_affix",
                        severity="error",
                        message=(
                            f"Slot '{item.slot}' ({item.name}): {len(item.suffixes)} suffixes "
                            f"exceed PoE 2 Rare cap of {MAX_RARE_SUFFIXES}."
                        ),
                    )
                )
        elif item.rarity == "MAGIC":
            if len(item.prefixes) > MAX_MAGIC_PREFIXES or len(item.suffixes) > MAX_MAGIC_SUFFIXES:
                violations.append(
                    ValidationViolation(
                        category="item_affix",
                        severity="error",
                        message=f"Slot '{item.slot}': Magic item exceeds 1 prefix / 1 suffix limit.",
                    )
                )
        elif item.rarity == "NORMAL" and (item.prefixes or item.suffixes):
            violations.append(
                ValidationViolation(
                    category="item_affix",
                    severity="error",
                    message=f"Slot '{item.slot}': Normal item cannot carry explicit prefixes/suffixes.",
                )
            )

        # Validate every prefix and suffix against mods table, ilvl, spawn tags, and ModGroup exclusivity
        base_tags = set(_parse_json_list(base.get("tags_json")))
        seen_groups: dict[str, str] = {}

        for expected_type, mod_list in (("Prefix", item.prefixes), ("Suffix", item.suffixes)):
            for sel in mod_list:
                mod = db.get_mod(sel.mod_id)
                if mod is None:
                    violations.append(
                        ValidationViolation(
                            category="item_affix",
                            severity="error",
                            message=f"Slot '{item.slot}': unknown mod_id '{sel.mod_id}' not in pinned PoE 2 mods table.",
                        )
                    )
                    continue

                actual_type = (mod.get("mod_type") or "").strip()
                if actual_type and actual_type.lower() != expected_type.lower():
                    violations.append(
                        ValidationViolation(
                            category="item_affix",
                            severity="error",
                            message=(
                                f"Slot '{item.slot}': mod '{sel.mod_id}' is a {actual_type}, "
                                f"cannot be placed in {expected_type} slot."
                            ),
                        )
                    )

                req_lvl = int(mod.get("req_level") or 1)
                if item.item_level < req_lvl:
                    violations.append(
                        ValidationViolation(
                            category="item_affix",
                            severity="error",
                            message=(
                                f"Slot '{item.slot}': mod '{sel.mod_id}' requires ilvl {req_lvl}, "
                                f"but item is ilvl {item.item_level}."
                            ),
                        )
                    )

                # ModGroup mutual-exclusion check
                mod_group = (mod.get("mod_group") or "").strip()
                if mod_group:
                    if mod_group in seen_groups:
                        violations.append(
                            ValidationViolation(
                                category="mod_group",
                                severity="error",
                                message=(
                                    f"Slot '{item.slot}': ModGroup collision '{mod_group}' between "
                                    f"'{seen_groups[mod_group]}' and '{sel.mod_id}'."
                                ),
                            )
                        )
                    else:
                        seen_groups[mod_group] = sel.mod_id

                # Spawn tag compatibility check (if both base tags and weight keys are present)
                weight_keys = _parse_json_list(mod.get("weight_keys_json"))
                weight_vals = _parse_json_list(mod.get("weight_vals_json"))
                if base_tags and weight_keys and weight_vals:
                    spawn_weight = None
                    for wk, wv in zip(weight_keys, weight_vals):
                        if wk in base_tags or wk == "default":
                            spawn_weight = int(wv)
                            break
                    if spawn_weight is not None and spawn_weight <= 0:
                        violations.append(
                            ValidationViolation(
                                category="item_affix",
                                severity="error",
                                message=(
                                    f"Slot '{item.slot}' ({item.base_name}): mod '{sel.mod_id}' "
                                    f"has 0 spawn weight for base tags {sorted(base_tags)}."
                                ),
                            )
                        )

    return violations
