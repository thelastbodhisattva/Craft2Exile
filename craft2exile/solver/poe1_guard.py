"""Anti-hallucination guard rejecting PoE 1 carryover and obsolete pre-0.5 PoE 2 mechanics."""

from __future__ import annotations

import re
from craft2exile.schemas import BuildSpec, ValidationViolation

# Patterns representing PoE 1 mechanics absent or fundamentally changed in PoE 2,
# plus removed pre-0.5 PoE 2 Omens and illegal Patch 0.5.5 crafting rules.
POE1_LEAKAGE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # --- PoE 1 currencies & crafting mechanics ---
    (
        re.compile(r"\b(?:orb of )?scouring\b|\bscour(?:ed|ing)?\s+orb\b", re.IGNORECASE),
        "PoE 1 leakage: Orb of Scouring does not exist in Path of Exile 2.",
    ),
    (
        re.compile(r"\bcrafting\s+bench\b|\bbench\s*craft(?:ed|ing)?\b", re.IGNORECASE),
        "PoE 1 leakage: Hideout Crafting Bench does not exist in Path of Exile 2 (use Runes, Soul Cores, Omens, Essences).",
    ),
    (
        re.compile(r"\borb\s+of\s+alteration\b|\balt\s+spam\b", re.IGNORECASE),
        "PoE 1 leakage: Orb of Alteration does not exist in Path of Exile 2.",
    ),
    (
        re.compile(
            r"\borb\s+of\s+fusing\b|\b(?:6|six)[\-\s]?link(?:ed|s)?\b",
            re.IGNORECASE,
        ),
        "PoE 1 leakage: Gem sockets live on Skill Gems (Jeweller's Orbs), not linked equipment sockets, in Path of Exile 2.",
    ),
    (
        re.compile(r"\bchromatic\s+orb\b|\boff[\-\s]?color\s+sockets?\b", re.IGNORECASE),
        "PoE 1 leakage: Chromatic Orbs and colored equipment sockets do not exist in Path of Exile 2.",
    ),
    (
        re.compile(
            r"\bquicksilver\s+flask\b|\bgranite\s+flask\b|\bjade\s+flask\b|\bdiamond\s+flask\b",
            re.IGNORECASE,
        ),
        "PoE 1 leakage: PoE 1 utility flasks do not exist in Path of Exile 2 (PoE 2 uses Life/Mana flasks + Charms).",
    ),
    (
        re.compile(r"\bmageblood\b", re.IGNORECASE),
        "PoE 1 leakage: Mageblood is a PoE 1 utility-flask Unique and does not exist in Path of Exile 2.",
    ),
    (
        re.compile(r"\bcast\s+when\s+damage\s+taken\b|\bcwdt\b", re.IGNORECASE),
        "PoE 1 leakage: PoE 1 Cast when Damage Taken (CWDT) loops do not apply to Path of Exile 2 Spirit meta triggers.",
    ),
    (
        re.compile(
            r"\bchaos\s+spam\b|\bchaos\s+orb\s+(?:reroll|re-roll|reforge)\s+(?:entire|whole|all)\b"
            r"|\breroll\s+(?:the\s+)?entire\s+(?:rare\s+)?item\b",
            re.IGNORECASE,
        ),
        "PoE 1 leakage: PoE 2 Chaos Orbs replace a single random modifier rather than full-rerolling an entire Rare item.",
    ),
    (
        re.compile(r"\bmastery\s+passive\b|\bcluster\s+jewel\b|\bpantheon\b", re.IGNORECASE),
        "PoE 1 leakage: PoE 1 Cluster Jewels, Mastery passives, and Pantheon powers do not apply to PoE 2.",
    ),
    (
        re.compile(r"\b75%\s+block\s+cap\b|\bspell\s+suppression\b", re.IGNORECASE),
        "PoE 1 leakage: Spell Suppression and PoE 1's 75% default block cap assumptions do not apply to PoE 2.",
    ),
    # --- Removed pre-0.5 PoE 2 Omens ---
    (
        re.compile(r"\bomen\s+of\s+homogeni[sz]ing\s+exaltation\b", re.IGNORECASE),
        "Obsolete pre-0.5 PoE 2 mechanic: Omen of Homogenising Exaltation was removed in Patch 0.5.",
    ),
    (
        re.compile(r"\bomen\s+of\s+homogeni[sz]ing\s+coronation\b", re.IGNORECASE),
        "Obsolete pre-0.5 PoE 2 mechanic: Omen of Homogenising Coronation was removed in Patch 0.5.",
    ),
    (
        re.compile(r"\bomen\s+of\s+sinistral\s+alchemy\b", re.IGNORECASE),
        "Obsolete pre-0.5 PoE 2 mechanic: Omen of Sinistral Alchemy was removed in Patch 0.5.",
    ),
    (
        re.compile(r"\bomen\s+of\s+dextral\s+alchemy\b", re.IGNORECASE),
        "Obsolete pre-0.5 PoE 2 mechanic: Omen of Dextral Alchemy was removed in Patch 0.5.",
    ),
    (
        re.compile(r"\bomen\s+of\s+sinistral\s+coronation\b", re.IGNORECASE),
        "Obsolete pre-0.5 PoE 2 mechanic: Omen of Sinistral Coronation was removed in Patch 0.5.",
    ),
    (
        re.compile(r"\bomen\s+of\s+dextral\s+coronation\b", re.IGNORECASE),
        "Obsolete pre-0.5 PoE 2 mechanic: Omen of Dextral Coronation was removed in Patch 0.5.",
    ),
    (
        re.compile(r"\bomen\s+of\s+greater\s+annulment\b", re.IGNORECASE),
        "Obsolete pre-0.5 PoE 2 mechanic: Omen of Greater Annulment was removed in Patch 0.5.",
    ),
    # --- Patch 0.5.5 crafting rule hallucinations ---
    (
        re.compile(
            r"\bslam\s+(?:two|2|multiple|both)\s+(?:greater\s+|perfect\s+)?(?:essences?|alloys?)\b"
            r"|\bstack\s+(?:greater\s+essence|perfect\s+essence|two\s+essences?|multiple\s+essences?|alloys?)\b"
            r"|\b(?:greater\s+essence\s+and\s+perfect\s+essence|perfect\s+essence\s+and\s+greater\s+essence)\s+together\b",
            re.IGNORECASE,
        ),
        "Illegal Patch 0.5.5 crafting rule: Items have a single crafted-mod slot; stacking multiple Essences or Alloys is impossible.",
    ),
    (
        re.compile(
            r"\bwhittling\b[^.\n]{0,60}\blowest\s+tier\b"
            r"|\blowest\s+tier\b[^.\n]{0,60}\bwhittling\b",
            re.IGNORECASE,
        ),
        "False PoE 2 crafting rule: Omen of Whittling removes the modifier with the lowest required item level (req_level), not the lowest tier.",
    ),
]


def scan_text_for_hallucinations(text: str) -> list[ValidationViolation]:
    """Scan arbitrary text for PoE 1 carryover, removed pre-0.5 Omens, or illegal Patch 0.5.5 crafting claims."""
    if not text:
        return []
    violations: list[ValidationViolation] = []
    seen_msgs: set[str] = set()
    for pattern, reason in POE1_LEAKAGE_PATTERNS:
        if pattern.search(text) and reason not in seen_msgs:
            seen_msgs.add(reason)
            violations.append(
                ValidationViolation(
                    category="poe1_leakage",
                    severity="error",
                    message=reason,
                )
            )
    return violations


def check_poe1_leakage(spec: BuildSpec, extra_texts: list[str] | None = None) -> list[ValidationViolation]:
    """Scan a BuildSpec and any accompanying prose for PoE 1 / obsolete pre-0.5 mechanic leakage."""
    texts: list[str] = [
        spec.title,
        spec.archetype_summary,
        spec.atlas_profile.strategy_name,
        spec.atlas_profile.rationale,
        *spec.scaling_vectors,
    ]
    for item in spec.items:
        texts.append(item.name)
        texts.append(item.base_name)
        texts.extend(item.implicits)
        texts.extend(item.runes)
        for mod in (*item.prefixes, *item.suffixes):
            if mod.rendered_text:
                texts.append(mod.rendered_text)
    for grp in spec.gem_groups:
        texts.append(grp.label)
        texts.append(grp.active_gem.name)
        texts.extend(s.name for s in grp.supports)
    if extra_texts:
        texts.extend(extra_texts)

    return scan_text_for_hallucinations("\n".join(texts))
