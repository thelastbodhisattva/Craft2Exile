"""Verification tests for Craft2Exile's PoE 2 data ingestion & query pipeline."""

from __future__ import annotations

import subprocess
import sys

from craft2exile.ingest import Craft2ExileDB, check_manifest


def test_manifest_check_up_to_date():
    status = check_manifest(offline=True)
    assert status.db_exists is True
    assert status.needs_rebuild is False, f"Unexpected rebuild reasons: {status.reasons}"
    assert status.pob_tree_version == "0_5"
    assert status.db_meta.get("tree_version") == "0_5"
    assert status.db_meta.get("patch_version")

    proc = subprocess.run(
        [sys.executable, "-m", "craft2exile.ingest.manifest", "--check", "--offline"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"manifest CLI failed: {proc.stdout}\n{proc.stderr}"


def test_db_populated_counts_and_meta():
    with Craft2ExileDB() as db:
        meta = db.get_meta()
        assert meta["tree_version"] == "0_5"
        assert meta["patch_version"]
        assert meta["pob_commit"]
        assert meta["built_at"]
        assert meta["schema_version"]

        counts = db.table_counts()
        assert counts["base_items"] > 1000
        assert counts["uniques"] > 400
        assert counts["mods"] > 8000
        assert counts["gems"] > 900
        assert counts["classes"] >= 8
        assert counts["ascendancies"] >= 20
        assert counts["passive_nodes"] > 4000
        assert counts["passive_edges"] > 4500
        assert counts["atlas_nodes"] > 400
        assert counts["atlas_edges"] > 400


def test_mods_types_and_mod_groups():
    with Craft2ExileDB() as db:
        s1 = db.get_mod("Strength1")
        s8 = db.get_mod("Strength8")
        assert s1 is not None and s8 is not None
        assert s1["mod_type"] == "Suffix"
        assert s1["mod_group"] == "Strength"
        assert s8["mod_group"] == "Strength"
        assert "ring" in s1["weight_keys"]

        prefixes = db.search_mods("maximum Life", mod_type="Prefix", limit=10)
        assert len(prefixes) > 0
        assert all(m["mod_type"] == "Prefix" for m in prefixes)

        runes = db.search_mods("Armour", mod_family="Runes", limit=10)
        assert len(runes) > 0
        assert any(m["mod_type"] in ("Rune", "SoulCore") for m in runes)

        corrupted = db.search_mods("", mod_family="Corruption", limit=10)
        assert len(corrupted) > 0


def test_gems_lineage_and_spirit_classification():
    with Craft2ExileDB() as db:
        lineage = db.search_gems("", kind="lineage_support", is_lineage=True, limit=100)
        assert len(lineage) >= 50
        assert all(g["is_lineage"] == 1 and g["kind"] == "lineage_support" for g in lineage)

        arctic = db.get_gem("Arctic Armour")
        assert arctic is not None
        assert arctic["kind"] == "spirit"
        assert arctic["spirit_cost"] > 0

        ice_nova = db.get_gem("Ice Nova")
        assert ice_nova is not None
        assert ice_nova["kind"] == "skill"

        # Punctuation-safe FTS5 query
        rift = db.search_gems("Breachlord's Rift", limit=5)
        assert len(rift) >= 1
        assert rift[0]["is_lineage"] == 1


def test_uniques_and_base_items_queries():
    with Craft2ExileDB() as db:
        anvil = db.get_unique("The Anvil")
        assert anvil is not None
        assert anvil["base_name"] == "Bloodstone Amulet"
        assert len(anvil["mods"]) > 0

        u_hits = db.search_uniques("maximum Life", limit=10)
        assert len(u_hits) > 0

        base = db.get_base_item("Bloodstone Amulet")
        assert base is not None
        assert base["item_type"]

        b_hits = db.search_base_items("Mace", limit=10)
        assert len(b_hits) > 0


def test_passive_and_atlas_graphs():
    with Craft2ExileDB() as db:
        pg = db.get_passive_graph_data()
        class_names = {c["name"] for c in pg["classes"]}
        assert {"Witch", "Ranger", "Warrior", "Sorceress", "Mercenary", "Monk"}.issubset(class_names)
        asc_names = {a["name"] for a in pg["ascendancies"]}
        assert {"Gemling Legionnaire", "Stormweaver", "Titan", "Invoker", "Deadeye"}.issubset(asc_names)

        # Every class start node exists in passive_nodes
        for c in pg["classes"]:
            assert c["start_node_id"] in pg["nodes"]

        # Weapon set eligibility distinction
        keystones = [n for n in pg["nodes"].values() if n["node_type"] == "Keystone"]
        assert len(keystones) > 20
        assert all(k["is_weapon_set_eligible"] == 0 for k in keystones)
        ws_nodes = [n for n in pg["nodes"].values() if n["is_weapon_set_eligible"] == 1]
        assert len(ws_nodes) > 2000

        # Search passives
        p_hits = db.search_passives("Aftershock", ascendancy_name="Titan", limit=5)
        assert len(p_hits) >= 1

        # Atlas graph is separate and populated
        ag = db.get_atlas_graph_data()
        assert len(ag["nodes"]) > 400
        assert len(ag["edges"]) > 400
        atlas_hits = db.search_atlas("Expedition", limit=5)
        assert len(atlas_hits) >= 1
