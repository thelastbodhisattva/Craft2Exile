# Changelog

All notable changes to Craft2Exile are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-03

### Added
- Cross-OS zero-prerequisite standalone packaging pipeline (`packaging/`, `.github/workflows/release.yml`) shipping the native Rust GPUI frontend with a frozen `PyInstaller` backend sidecar (`craft2exile-server` / `.exe`), bundled `luajit`, `PathOfBuilding-PoE2/src`, and `data/craft2exile.db` for Windows (`.zip`/`.exe`), macOS (`.app`/`.dmg`), and Linux (`.bin` self-extractor and `.tar.gz`).
- In-app OS-native LLM Settings UI and JSON-RPC config persistence (`get_llm_config`, `set_llm_config`) storing provider settings under `%APPDATA%\Craft2Exile\config.json` (Windows), `~/Library/Application Support/Craft2Exile/config.json` (macOS), and `~/.config/craft2exile/config.json` (Linux).
- Deterministic Path of Exile 2 Patch `0.5.5` Rare crafting step planner and conditional pool-weight probability solver (`craft2exile/crafting/`, `CraftingStepSpec`, `ItemCraftingPlan`) covering Essence openers, Sinistral/Dextral Exaltation, Greater/Perfect Exalted level floors, Fracturing Orb 1/4 locks, Chaos with *Omen of Whittling* `min(req_level)` targeting, Desecration 3-choice reveals, Runes/Soul Cores, Verisium Runeforging, and Distilled Emotions.
- GPUI Gear Crafting Inspector displaying per-slot crafting steps, hit probabilities, expected attempts, P90 attempts, and aggregated currency budgets.
- Executable runtime and architecture specification (`WORKFLOW.md`), SemVer 2.0.0 release log (`CHANGELOG.md`), and automated documentation/version parity test suite (`tests/test_docs_and_semver.py`).

### Changed
- Bumped synchronized package versions across `pyproject.toml`, `craft2exile/__init__.py`, and `crates/craft2exile-gpui/Cargo.toml` to `0.3.0`.
- Extended `ItemSpec` in `craft2exile/schemas.py` with an optional `crafting_plan: ItemCraftingPlan` field.

### Security
- Enforced structural zero-hallucination firewall rules blocking Path of Exile 1 mechanic carryovers, removed pre-0.5 PoE 2 crafting Omens, non-canonical entity IDs, and unverified LLM-authored numbers in user-facing reports.
- Kept API keys redacted from stdout, logs, and exported build reports while persisting credentials exclusively in OS-native user configuration files.

## [0.2.0] - 2026-12-03

### Added
- Schema-locked OpenAI-compatible LLM tool-calling agent (`craft2exile/llm/agent.py`, `tools.py`, `config.py`) with 8 strict JSON-Schema database/verification tools and closed-loop multi-turn verifier self-correction.
- Persistent streaming stdio JSON-RPC 2.0 server (`craft2exile/server.py`) implementing `ping`, `get_graph_bundle`, `generate_build`, `branch_build`, and live `tool_event` notifications.
- Native Rust Zed `gpui` (`0.2.2`) GPU-accelerated desktop workbench (`crates/craft2exile-gpui/`) rendering 4,914 passive tree nodes and 537 isolated Atlas nodes with viewport frustum culling, chunked `PathBuilder::stroke` batches, dual-metric PoB2 Ablation Waterfall bars, live tool-call traces, and one-click Scenario 2 Pareto critique branching.
- Automated LLM tool-calling verification suite (`tests/test_llm_tool_calling.py`).

### Fixed
- Prevented Lyon tessellator `u16` vertex index overflow on dense passive graphs by chunking `PathBuilder::stroke` calls to at most 1,000 edge segments per batch.

## [0.1.0] - 2026-12-03

### Added
- Patch-driven primary Path of Exile 2 (`0.5.5.10`) data ingestion pipeline (`craft2exile/ingest/manifest.py`, `export_pob_data.lua`, `build_db.py`, `db.py`) building a relational SQLite + FTS5 database (`data/craft2exile.db`) from unmodified `PathOfBuilding-PoE2`, `poe2-repoe`, and `dat-schema`.
- Persistent headless LuaJIT `PathOfBuilding-PoE2` calculation daemon (`craft2exile/pob/bootstrap.lua`, `bridge.lua`, `xml_builder.py`, `client.py`) with standardized `pinnacle_boss_clean` config, `0.0%` XML/Deflate/Base64 build-code round-trip stat drift verification, and warm single-slot ablation runs.
- Deterministic symbolic solvers (`craft2exile/solver/tree_solver.py`, `item_validator.py`, `gem_validator.py`, `poe1_guard.py`, `validator.py`) enforcing `networkx` passive/Ascendancy/Weapon Set connectivity, strict Atlas graph isolation, `ModGroup` affix legality, Lineage Support copy caps, Spirit budgets, and attribute gates.
- Scenario 1 and Scenario 2 Pareto build planner, conflict auditor, exporter, and CLI (`craft2exile/planner/`), plus the 8/8 archetype verification benchmark suite (`tests/test_verification_benchmark.py`, `tests/test_ingest.py`).
