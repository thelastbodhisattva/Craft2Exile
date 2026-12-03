"""Strict Pydantic schemas for Craft2Exile's neuro-symbolic pipeline.

All build entities reference canonical IDs from the patch-stamped SQLite
database rather than free-text approximations.
"""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


class ModSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mod_id: str = Field(..., description="Canonical mod ID from mods table")
    tier: Optional[int] = Field(None, description="Mod tier if applicable")
    roll_fraction: float = Field(
        0.5, ge=0.0, le=1.0, description="Roll position within [min, max] range"
    )
    rendered_text: Optional[str] = Field(
        None, description="Exact rendered stat text from game data"
    )


class CraftingStepSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_num: int
    phase: Literal[
        "opener_essence",
        "omen_exalt",
        "fracture_lock",
        "omen_whittle_chaos",
        "omen_erasure_chaos",
        "perfect_essence_crystallise",
        "desecration_reveal",
        "rune_socket",
        "verisium_runeforge",
        "distilled_emotion",
    ]
    action_label: str
    currencies_used: list[str]
    omen_used: Optional[str] = None
    target_mod_id: Optional[str] = None
    target_stat_text: str
    pool_weight_num: int = 1
    pool_weight_den: int = 1
    success_prob: float = Field(..., gt=0.0, le=1.0)
    expected_attempts: float = Field(..., ge=1.0)
    p90_attempts: int = Field(..., ge=1)
    rule_note: str = ""


class ItemCraftingPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patch_version: str = "0.5.5.10"
    crafted_slot_used: bool = False
    whittling_lowest_req_level: Optional[int] = None
    whittling_warning: Optional[str] = None
    steps: list[CraftingStepSpec] = Field(default_factory=list)
    recommended_runes: list[str] = Field(default_factory=list)
    verisium_option: Optional[str] = None
    emotion_instill_option: Optional[str] = None
    total_currency_budget: dict[str, int] = Field(default_factory=dict)


class ItemSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slot: str = Field(
        ...,
        description=(
            "PoB2 equipment slot: Weapon 1, Weapon 2, Weapon 1 Swap, Weapon 2 Swap, "
            "Helmet, Body Armour, Gloves, Boots, Amulet, Ring 1, Ring 2, Belt"
        ),
    )
    rarity: Literal["UNIQUE", "RARE", "MAGIC", "NORMAL"]
    name: str = Field(..., description="Unique name or custom Rare item name")
    base_name: str = Field(..., description="Canonical base item name from base_items")
    item_level: int = Field(82, ge=1, le=100)
    quality: int = Field(20, ge=0, le=30)
    prefixes: list[ModSelection] = Field(default_factory=list)
    suffixes: list[ModSelection] = Field(default_factory=list)
    implicits: list[str] = Field(default_factory=list)
    runes: list[str] = Field(
        default_factory=list, description="Socketed Rune or Soul Core IDs/names"
    )
    raw_pob_text: Optional[str] = Field(
        None, description="Exact PoB2 item text block if constructed from canonical Unique"
    )
    crafting_plan: Optional[ItemCraftingPlan] = Field(
        None, description="Deterministic PoE 2 Patch 0.5.5 crafting plan and exact probabilities"
    )


class GemSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gem_id: str = Field(..., description="Canonical gem ID / nameSpec from gems table")
    name: str = Field(..., description="Display name in PoB2")
    kind: Literal["skill", "support", "spirit", "lineage_support"]
    level: int = Field(20, ge=1, le=40)
    quality: int = Field(20, ge=0, le=30)
    enabled: bool = True


class GemGroupSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(..., description="Group label, e.g. Main Skill, Persistent Buffs")
    active_gem: GemSelection
    supports: list[GemSelection] = Field(default_factory=list)
    weapon_set: Optional[Literal[1, 2]] = Field(
        None, description="Optional Weapon Set binding (1 or 2)"
    )
    enabled: bool = True


class PassiveAllocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_name: str = Field(..., description="PoE 2 base class name, e.g. Mercenary")
    ascendancy_name: str = Field(..., description="PoE 2 Ascendancy name, e.g. Gemling Legionnaire")
    node_ids: list[int] = Field(..., description="Allocated main passive tree node IDs")
    ascendancy_node_ids: list[int] = Field(default_factory=list)
    weapon_set_1_node_ids: list[int] = Field(default_factory=list)
    weapon_set_2_node_ids: list[int] = Field(default_factory=list)


class AtlasProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy_name: str = Field(..., description="Endgame farming strategy paired to build strengths")
    rationale: str = Field(..., description="Why this Atlas focus fits the build's clear/boss profile")
    atlas_node_ids: list[int] = Field(default_factory=list)
    atlas_node_names: list[str] = Field(default_factory=list)


class BuildSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    build_id: str
    title: str
    patch_version: str
    archetype_summary: str
    level: int = Field(90, ge=1, le=100)
    passives: PassiveAllocation
    items: list[ItemSpec]
    gem_groups: list[GemGroupSpec]
    main_socket_group: int = Field(1, ge=1)
    atlas_profile: AtlasProfile
    scaling_vectors: list[str] = Field(default_factory=list)
    config_profile: Literal["pinnacle_boss_clean", "mapping_clean"] = "pinnacle_boss_clean"


class ValidationViolation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Literal[
        "passive_tree",
        "ascendancy",
        "weapon_set",
        "item_affix",
        "mod_group",
        "gem_legality",
        "lineage_limit",
        "spirit_budget",
        "attributes",
        "poe1_leakage",
        "pob_import",
        "stat_drift",
    ]
    severity: Literal["error", "warning"]
    message: str


class AblationDelta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_type: Literal["passive_node", "item_slot", "support_gem", "ascendancy_node"]
    target_id: str
    target_name: str
    dps_delta_pct: float
    ehp_delta_pct: float
    life_delta: float = 0.0
    es_delta: float = 0.0
    spirit_delta: float = 0.0
    interpretation: str


class PobEvalResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patch_version: str
    tree_version: str
    config_profile: str
    combined_dps: float
    full_dps: float
    total_dps: float
    average_damage: float
    speed: float
    crit_chance: float
    crit_multiplier: float
    life: float
    energy_shield: float
    mana: float
    armour: float
    evasion: float
    total_ehp: float
    phys_max_hit: float
    fire_max_hit: float
    cold_max_hit: float
    lightning_max_hit: float
    chaos_max_hit: float
    fire_res: float
    cold_res: float
    lightning_res: float
    chaos_res: float
    str_total: float
    dex_total: float
    int_total: float
    str_req: float
    dex_req: float
    int_req: float
    spirit_total: float
    spirit_unreserved: float
    life_regen: float = 0.0
    mana_regen: float = 0.0
    pob_code: str = ""
    raw_stats: dict[str, float] = Field(default_factory=dict)


class ConflictAudit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    synergies: list[str]
    conflicts: list[str]
    bottlenecks: list[str]
    ablations: list[AblationDelta] = Field(default_factory=list)


class RejectionCritique(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason_code: Literal[
        "too_squishy",
        "low_dps",
        "too_expensive_gear",
        "spirit_tight",
        "different_skill",
        "different_ascendancy",
        "different_scaling",
        "general_alternative",
    ] = "general_alternative"
    notes: str = ""


class VerifiedBuildReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spec: BuildSpec
    eval_result: PobEvalResult
    round_trip_eval: PobEvalResult
    max_stat_drift_pct: float
    violations: list[ValidationViolation] = Field(default_factory=list)
    conflict_audit: ConflictAudit
    passed_verification: bool
