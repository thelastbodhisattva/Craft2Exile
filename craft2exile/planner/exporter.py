"""Scenario 1 export bundle generator (PoB2 build code + JSON + Markdown crafting sheet)."""

from __future__ import annotations

import json
from pathlib import Path

from craft2exile.schemas import VerifiedBuildReport


def render_markdown_sheet(report: VerifiedBuildReport) -> str:
    """Render a clean Markdown build & crafting breakdown pinned to exact PoB2 outputs."""
    s = report.spec
    e = report.eval_result
    lines = [
        f"# {s.title}",
        "",
        f"- **Patch Version:** `{s.patch_version}` (PoB2 Tree `{e.tree_version}`)",
        f"- **Class / Ascendancy:** {s.passives.class_name} / {s.passives.ascendancy_name} (Level {s.level})",
        f"- **Config Profile:** `{e.config_profile}` (clean pinnacle boss, no inflated flasks/shock)",
        f"- **Verification:** {'PASSED' if report.passed_verification else 'FAILED'} "
        f"(Round-trip stat drift: {report.max_stat_drift_pct:.4f}%)",
        "",
        "## Engine-Verified Pinnacle Combat Stats",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Combined DPS | {e.combined_dps:,.1f} |",
        f"| Full DPS | {e.full_dps:,.1f} |",
        f"| Hit Damage / Speed | {e.average_damage:,.1f} @ {e.speed:.2f}/s |",
        f"| Crit Chance / Multi | {e.crit_chance:.1f}% / {e.crit_multiplier * 100:.0f}% |",
        f"| Life / Energy Shield / Mana | {e.life:,.0f} / {e.energy_shield:,.0f} / {e.mana:,.0f} |",
        f"| Armour / Evasion | {e.armour:,.0f} / {e.evasion:,.0f} |",
        f"| Total EHP | {e.total_ehp:,.0f} |",
        f"| Max Hits (Phys / Fire / Cold / Light / Chaos) | "
        f"{e.phys_max_hit:,.0f} / {e.fire_max_hit:,.0f} / {e.cold_max_hit:,.0f} / "
        f"{e.lightning_max_hit:,.0f} / {e.chaos_max_hit:,.0f} |",
        f"| Resistances (F / C / L / Ch) | {e.fire_res:.0f}% / {e.cold_res:.0f}% / {e.lightning_res:.0f}% / {e.chaos_res:.0f}% |",
        f"| Attributes (STR / DEX / INT) | {e.str_total:.0f} (req {e.str_req:.0f}) / "
        f"{e.dex_total:.0f} (req {e.dex_req:.0f}) / {e.int_total:.0f} (req {e.int_req:.0f}) |",
        f"| Spirit (Unreserved / Total) | {e.spirit_unreserved:.0f} / {e.spirit_total:.0f} |",
        "",
        "## Gem Setup",
        "",
    ]
    for grp in s.gem_groups:
        ws = f" [Weapon Set {grp.weapon_set}]" if grp.weapon_set else ""
        sups = ", ".join(
            f"{sup.name}{' (Lineage)' if sup.kind == 'lineage_support' else ''}"
            for sup in grp.supports
        )
        lines.append(f"- **{grp.label}{ws}:** `{grp.active_gem.name}` + {sups or 'no supports'}")

    lines.extend(["", "## Equipment & Crafting Affixes", ""])
    for item in s.items:
        lines.append(f"- **{item.slot}** ({item.rarity} {item.base_name}, ilvl {item.item_level}): **{item.name}**")
        for p in item.prefixes:
            lines.append(f"  - Prefix `{p.mod_id}`: {p.rendered_text or ''}")
        for suf in item.suffixes:
            lines.append(f"  - Suffix `{suf.mod_id}`: {suf.rendered_text or ''}")
        if item.runes:
            lines.append(f"  - Runes/Soul Cores: {', '.join(item.runes)}")

    lines.extend(["", "## Synergies & Offensive/Defensive Conflict Audit", ""])
    for syn in report.conflict_audit.synergies:
        lines.append(f"- **Synergy:** {syn}")
    for conf in report.conflict_audit.conflicts:
        lines.append(f"- **Conflict:** {conf}")

    lines.extend([
        "",
        "## Paired Endgame Atlas Skill Tree Profile (Isolated from Character Math)",
        "",
        f"- **Strategy:** {s.atlas_profile.strategy_name}",
        f"- **Rationale:** {s.atlas_profile.rationale}",
        f"- **Atlas Nodes ({len(s.atlas_profile.atlas_node_ids)}):** "
        f"{', '.join(s.atlas_profile.atlas_node_names) or 'None'}",
        "",
        "## Path of Building (PoE 2) Import Code",
        "",
        "```text",
        e.pob_code,
        "```",
        "",
    ])
    return "\n".join(lines)


def export_verified_build(report: VerifiedBuildReport, out_dir: str | Path) -> dict[str, str]:
    """Write Scenario 1 verified export artifacts (PoB2 code, JSON spec+report, Markdown sheet)."""
    if not report.passed_verification:
        raise ValueError(
            "Refusing to export unverified build: "
            + "; ".join(v.message for v in report.violations if v.severity == "error")
        )
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = report.spec.build_id

    pob_path = out / f"{stem}.pob2.txt"
    json_path = out / f"{stem}.report.json"
    md_path = out / f"{stem}.sheet.md"

    pob_path.write_text(report.eval_result.pob_code + "\n", encoding="utf-8")
    json_path.write_text(json.dumps(report.model_dump(), indent=2), encoding="utf-8")
    md_path.write_text(render_markdown_sheet(report), encoding="utf-8")

    return {
        "pob_code_path": str(pob_path),
        "json_report_path": str(json_path),
        "markdown_sheet_path": str(md_path),
    }
