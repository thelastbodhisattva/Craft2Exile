"""PathOfBuilding-PoE2 XML builder and build-code codec.

Converts strict Craft2Exile BuildSpec models into canonical <PathOfBuilding2>
XML matching vendor/PathOfBuilding-PoE2/src/Modules/Build.lua (tree 0_5), and
encodes/decodes genuine PoB2 deflate+urlsafe-base64 share codes.
"""

from __future__ import annotations

import base64
import xml.etree.ElementTree as ET
import zlib
from typing import Any

from craft2exile.schemas import BuildSpec, GemGroupSpec, GemSelection, ItemSpec

POB2_TARGET_VERSION = "0_1"
POB2_TREE_VERSION = "0_5"

# Exact class and ascendancy mappings from PathOfBuilding-PoE2 TreeData/0_5/tree.lua
CLASS_MAP: dict[str, dict[str, Any]] = {
    "Witch": {
        "classId": 1,
        "integerId": 1,
        "ascendancies": {
            "None": (0, ""),
            "Infernalist": (1, "Witch1"),
            "Blood Mage": (2, "Witch2"),
            "Lich": (3, "Witch3"),
            "Abyssal Lich": (4, "Witch3b"),
        },
    },
    "Ranger": {
        "classId": 2,
        "integerId": 2,
        "ascendancies": {
            "None": (0, ""),
            "Deadeye": (1, "Ranger1"),
            "Pathfinder": (2, "Ranger3"),
        },
    },
    "Warrior": {
        "classId": 6,
        "integerId": 6,
        "ascendancies": {
            "None": (0, ""),
            "Titan": (1, "Warrior1"),
            "Warbringer": (2, "Warrior2"),
            "Smith of Kitava": (3, "Warrior3"),
        },
    },
    "Sorceress": {
        "classId": 7,
        "integerId": 7,
        "ascendancies": {
            "None": (0, ""),
            "Stormweaver": (1, "Sorceress1"),
            "Chronomancer": (2, "Sorceress2"),
            "Disciple of Varashta": (3, "Sorceress3"),
        },
    },
    "Huntress": {
        "classId": 8,
        "integerId": 8,
        "ascendancies": {
            "None": (0, ""),
            "Amazon": (1, "Huntress1"),
            "Spirit Walker": (2, "Huntress2"),
            "Ritualist": (3, "Huntress3"),
        },
    },
    "Mercenary": {
        "classId": 9,
        "integerId": 9,
        "ascendancies": {
            "None": (0, ""),
            "Tactician": (1, "Mercenary1"),
            "Witchhunter": (2, "Mercenary2"),
            "Gemling Legionnaire": (3, "Mercenary3"),
        },
    },
    "Monk": {
        "classId": 10,
        "integerId": 10,
        "ascendancies": {
            "None": (0, ""),
            "Martial Artist": (1, "Monk1"),
            "Invoker": (2, "Monk2"),
            "Acolyte of Chayula": (3, "Monk3"),
        },
    },
    "Druid": {
        "classId": 11,
        "integerId": 11,
        "ascendancies": {
            "None": (0, ""),
            "Oracle": (1, "Druid1"),
            "Shaman": (2, "Druid2"),
        },
    },
}


def resolve_class_ids(class_name: str, ascendancy_name: str) -> tuple[int, int, int, str]:
    """Resolve (classId, classInternalId, ascendClassId, ascendancyInternalId)."""
    cls_entry = CLASS_MAP.get(class_name)
    if cls_entry is None:
        raise ValueError(
            f"Unknown PoE 2 class '{class_name}'. Valid classes: {sorted(CLASS_MAP)}"
        )
    asc_name = ascendancy_name or "None"
    asc_map = cls_entry["ascendancies"]
    if asc_name not in asc_map:
        raise ValueError(
            f"Unknown PoE 2 ascendancy '{asc_name}' for class '{class_name}'. "
            f"Valid ascendancies: {sorted(asc_map)}"
        )
    asc_id, asc_internal = asc_map[asc_name]
    return cls_entry["classId"], cls_entry["integerId"], asc_id, asc_internal


def render_item_pob_text(item: ItemSpec) -> str:
    """Render an ItemSpec into PoB2's raw item text format (ItemClass:BuildRaw)."""
    if item.raw_pob_text and item.raw_pob_text.strip():
        return item.raw_pob_text.strip()

    lines: list[str] = [f"Rarity: {item.rarity}"]
    if item.rarity in ("RARE", "UNIQUE") and item.name:
        lines.append(item.name)
    lines.append(item.base_name)
    lines.append(f"Item Level: {item.item_level}")
    if item.quality > 0:
        lines.append(f"Quality: {item.quality}")
    if item.runes:
        socket_str = " ".join("S" for _ in item.runes)
        lines.append(f"Sockets: {socket_str}")
        for rune in item.runes:
            lines.append(f"Rune: {rune}")
    lines.append(f"Implicits: {len(item.implicits)}")
    for imp in item.implicits:
        if imp.strip():
            lines.append(imp.strip())
    for mod in item.prefixes:
        if mod.rendered_text and mod.rendered_text.strip():
            lines.append(mod.rendered_text.strip())
    for mod in item.suffixes:
        if mod.rendered_text and mod.rendered_text.strip():
            lines.append(mod.rendered_text.strip())
    return "\n".join(lines)


def _append_gem_elem(
    skill_elem: ET.Element,
    gem: GemSelection,
    enable_global_1: bool,
    enable_global_2: bool,
) -> None:
    attrib: dict[str, str] = {
        "nameSpec": gem.name,
        "level": str(gem.level),
        "quality": str(gem.quality),
        "enabled": "true" if gem.enabled else "false",
        "enableGlobal1": "true" if enable_global_1 else "false",
        "enableGlobal2": "true" if enable_global_2 else "false",
        "count": "1",
    }
    if gem.gem_id.startswith("Metadata/"):
        attrib["gemId"] = gem.gem_id
    ET.SubElement(skill_elem, "Gem", attrib)


def _append_gem_group(skill_set_elem: ET.Element, group: GemGroupSpec) -> None:
    set1 = group.weapon_set in (None, 1)
    set2 = group.weapon_set in (None, 2)
    skill_elem = ET.SubElement(
        skill_set_elem,
        "Skill",
        {
            "enabled": "true" if group.enabled else "false",
            "includeInFullDPS": "true" if group.enabled else "false",
            "label": group.label,
            "set1": "true" if set1 else "false",
            "set2": "true" if set2 else "false",
            "mainActiveSkill": "1",
            "mainActiveSkillCalcs": "1",
        },
    )
    _append_gem_elem(skill_elem, group.active_gem, set1, set2)
    for sup in group.supports:
        _append_gem_elem(skill_elem, sup, set1, set2)


def build_spec_to_xml(spec: BuildSpec, tree_version: str = POB2_TREE_VERSION) -> str:
    """Serialize a BuildSpec into canonical <PathOfBuilding2> XML."""
    class_id, class_internal_id, asc_id, asc_internal_id = resolve_class_ids(
        spec.passives.class_name, spec.passives.ascendancy_name
    )

    root = ET.Element("PathOfBuilding2")

    # 1. <Build>
    ET.SubElement(
        root,
        "Build",
        {
            "targetVersion": POB2_TARGET_VERSION,
            "viewMode": "TREE",
            "level": str(spec.level),
            "className": spec.passives.class_name,
            "ascendClassName": spec.passives.ascendancy_name or "None",
            "mainSocketGroup": str(spec.main_socket_group),
            "characterLevelAutoMode": "false",
        },
    )

    # 2. <Tree> / <Spec>
    all_nodes = sorted(
        set(spec.passives.node_ids)
        | set(spec.passives.ascendancy_node_ids)
        | set(spec.passives.weapon_set_1_node_ids)
        | set(spec.passives.weapon_set_2_node_ids)
    )
    tree_elem = ET.SubElement(root, "Tree", {"activeSpec": "1"})
    spec_elem = ET.SubElement(
        tree_elem,
        "Spec",
        {
            "title": "Default",
            "treeVersion": tree_version,
            "classId": str(class_id),
            "ascendClassId": str(asc_id),
            "classInternalId": str(class_internal_id),
            "ascendancyInternalId": asc_internal_id,
            "secondaryAscendClassId": "0",
            "nodes": ",".join(str(n) for n in all_nodes),
            "masteryEffects": "",
        },
    )
    if spec.passives.weapon_set_1_node_ids:
        ws1 = sorted(set(spec.passives.weapon_set_1_node_ids))
        ET.SubElement(spec_elem, "WeaponSet1", {"nodes": ",".join(str(n) for n in ws1)})
    if spec.passives.weapon_set_2_node_ids:
        ws2 = sorted(set(spec.passives.weapon_set_2_node_ids))
        ET.SubElement(spec_elem, "WeaponSet2", {"nodes": ",".join(str(n) for n in ws2)})
    ET.SubElement(spec_elem, "Sockets")

    # 3. <Skills>
    skills_elem = ET.SubElement(
        root,
        "Skills",
        {
            "activeSkillSet": "1",
            "defaultGemLevel": "characterLevel",
            "defaultGemQuality": "20",
            "sortGemsByDPS": "true",
            "showSupportGemTypes": "ALL",
            "sortGemsByDPSField": "CombinedDPS",
            "showLegacyGems": "false",
        },
    )
    skill_set_elem = ET.SubElement(skills_elem, "SkillSet", {"id": "1"})
    for group in spec.gem_groups:
        _append_gem_group(skill_set_elem, group)

    # 4. <Items>
    items_elem = ET.SubElement(
        root,
        "Items",
        {
            "activeItemSet": "1",
            "useSecondWeaponSet": "false",
            "showStatDifferences": "true",
        },
    )
    slot_assignments: list[tuple[str, int]] = []
    for idx, item in enumerate(spec.items, start=1):
        item_elem = ET.SubElement(items_elem, "Item", {"id": str(idx)})
        item_elem.text = "\n" + render_item_pob_text(item) + "\n"
        slot_assignments.append((item.slot, idx))

    item_set_elem = ET.SubElement(
        items_elem, "ItemSet", {"id": "1", "useSecondWeaponSet": "false"}
    )
    for slot_name, item_id in slot_assignments:
        ET.SubElement(
            item_set_elem,
            "Slot",
            {"name": slot_name, "itemId": str(item_id)},
        )

    # 5. <Config> — standardized non-inflated evaluation profile
    config_elem = ET.SubElement(root, "Config", {"activeConfigSet": "1"})
    config_set = ET.SubElement(config_elem, "ConfigSet", {"id": "1", "title": "Default"})
    if spec.config_profile == "pinnacle_boss_clean":
        ET.SubElement(config_set, "Input", {"name": "enemyIsBoss", "string": "Pinnacle"})
    else:
        ET.SubElement(config_set, "Input", {"name": "enemyIsBoss", "string": "None"})

    ET.indent(root, space="\t")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(
        root, encoding="unicode"
    )


def encode_pob_code(xml: str) -> str:
    """Encode PoB2 XML into a standard deflate + urlsafe-base64 PoB2 build code."""
    compressed = zlib.compress(xml.encode("utf-8"), level=9)
    return base64.urlsafe_b64encode(compressed).decode("ascii")


def decode_pob_code(code: str) -> str:
    """Decode a PoB2 build code (urlsafe-base64 + deflate) back into XML."""
    cleaned = "".join(code.split())
    pad_len = (-len(cleaned)) % 4
    if pad_len:
        cleaned += "=" * pad_len
    raw = base64.urlsafe_b64decode(cleaned.encode("ascii"))
    return zlib.decompress(raw).decode("utf-8")
