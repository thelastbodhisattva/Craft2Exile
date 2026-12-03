# Craft2Exile Runtime and Execution Workflow (`v0.3.0`)

Craft2Exile is a neuro-symbolic Path of Exile 2 (Patch `0.5.5.10`) theorycrafting engine and native desktop workbench. Every build proposal is grounded in primary game tables, verified by deterministic graph and rule solvers, simulated inside an unmodified headless `PathOfBuilding-PoE2` LuaJIT daemon, audited by single-slot ablations, paired with deterministic Patch `0.5.5` crafting probability plans, and rendered in a native Rust Zed `gpui` (`0.2.2`) desktop application.

## End-to-End Pipeline Architecture

```text
+-------------------------------------------------------------------------------+
| Stage 1: Primary Data Ingestion (craft2exile/ingest/)                         |
|  vendor/PathOfBuilding-PoE2 + vendor/poe2-repoe + vendor/dat-schema           |
|  manifest.py -> export_pob_data.lua -> build_db.py -> data/craft2exile.db     |
+---------------------------------------+---------------------------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
| Stage 2: LLM Tool-Calling & Anti-Hallucination Firewall (craft2exile/llm/)    |
|  User Prompt (Scenario 1) / RejectionCritique (Scenario 2)                    |
|  agent.py + tools.py (FTS5 canonical ID lookup) + solver/poe1_guard.py        |
+---------------------------------------+---------------------------------------+
                                        | BuildSpec (strict Pydantic schemas.py)
                                        v
+-------------------------------------------------------------------------------+
| Stage 3: Symbolic Graph & Legality Solvers (craft2exile/solver/, planner/)    |
|  tree_solver.py (networkx) + item_validator.py + gem_validator.py             |
|  validator.py: connectivity, budgets, ModGroup, Lineage cap, Spirit, attrs    |
+---------------------------------------+---------------------------------------+
                                        | Validated BuildSpec
                                        v
+-------------------------------------------------------------------------------+
| Stage 4: Headless LuaJIT PoB2 Daemon & Ablation Audit (craft2exile/pob/)      |
|  xml_builder.py -> client.py <-> bridge.lua (bootstrap.lua + PoB2 src)        |
|  0.0% XML/Deflate/Base64 round-trip gate + conflict_audit.py single-slot runs |
+---------------------------------------+---------------------------------------+
                                        | VerifiedBuildReport
                                        v
+-------------------------------------------------------------------------------+
| Stage 5: Deterministic Patch 0.5.5 Rare Crafting Solver (craft2exile/crafting)|
|  Conditional pool-weight math, expected tries, P90 attempts, Omen targeting   |
|  Outputs ItemCraftingPlan + CraftingStepSpec per Rare equipment slot          |
+---------------------------------------+---------------------------------------+
                                        | JSON-RPC 2.0 over stdio
                                        v
+-------------------------------------------------------------------------------+
| Stage 6: Streaming IPC & Native Zed GPUI Workbench (crates/craft2exile-gpui/) |
|  craft2exile/server.py <-> rpc.rs -> app.rs + canvas_tree.rs (SpatialGraph)   |
|  Passive Tree (4,914), Atlas Tree (537), Ablation Waterfall, Crafting Panel   |
+---------------------------------------+---------------------------------------+
                                        | Cross-OS Packaging
                                        v
+-------------------------------------------------------------------------------+
| Stage 7: Zero-Prerequisite Standalone Packaging (packaging/, .github/)        |
|  PyInstaller backend sidecar + bundled luajit + PoB2 src + craft2exile.db     |
|  Windows (.zip/.exe), macOS (.app/.dmg), Linux (.bin self-extractor/.tar.gz)  |
+-------------------------------------------------------------------------------+
```

---

## Stage 1: Patch-Driven Primary Data Ingestion

**Modules:**
- `craft2exile/ingest/manifest.py`
- `craft2exile/ingest/export_pob_data.lua`
- `craft2exile/ingest/build_db.py`
- `craft2exile/ingest/db.py`

**Primary Upstream Inputs:**
- `vendor/PathOfBuilding-PoE2` (unmodified PoB2 Lua tables, tree `0_5`, skills, gems, items, uniques, and modifiers)
- `vendor/poe2-repoe` (GGPK-extracted JSON tables including `data/passive_skill_trees/Atlas.json`)
- `vendor/dat-schema` (table schema cross-check)

**Execution Flow:**
1. `manifest.py` (`check_manifest`, `fetch_latest_poe2_patch`, `get_pob_tree_version`, `get_repoe_version`) inspects the live GGG patch string, local `PathOfBuilding-PoE2` git HEAD and `src/GameVersions.lua` tree list (`0_5`), `poe2-repoe` version, and `data/craft2exile.db` `meta` rows to decide whether a rebuild is required.
2. `build_db.py` invokes `luajit craft2exile/ingest/export_pob_data.lua` against unmodified `vendor/PathOfBuilding-PoE2` to serialize base items, uniques, modifiers, gems, classes, ascendancies, and the character passive tree into JSON.
3. `build_db.py` merges the LuaJIT export with `vendor/poe2-repoe/data/passive_skill_trees/Atlas.json`, validates schema parity, builds FTS5 virtual search indexes, and atomically writes `data/craft2exile.db`.
4. `db.py` (`Craft2ExileDB`) provides a read-only SQLite + FTS5 query interface used by the LLM tools, symbolic validators, crafting solver, and JSON-RPC server.

**Key Database Tables and Invariants (`data/craft2exile.db`):**
- `meta`: patch version (`0.5.5.10`), PoB2 tree version (`0_5`), upstream commits, and schema version (`1.0.0`).
- `base_items`: canonical base names, item types, attribute/level requirements, implicit text, socket limits, and spawn tags.
- `uniques`: canonical Unique item records and raw PoB2 item text blocks.
- `mods`: 9,710 crafting modifiers with `mod_type`, `affix`, `mod_group`, `mod_family`, `req_level`, `stat_text`, and tag-keyed spawn weights (`weight_keys_json`, `weight_vals_json`).
- `gems`: active skills, supports, Spirit gems, and Lineage Support gems (`is_lineage`, `spirit_cost`, `weapon_types_json`, attribute requirements).
- `classes` and `ascendancies`: canonical PoE 2 class/ascendancy names and starting passive node IDs.
- Character passive graph: 4,914 passive nodes and edges on tree `0_5`, separated from the 537 isolated Atlas Skill Tree nodes and edges.
- Patch `0.5.5` crafting reference tables: Essences, Omens, Augments/Runes, Verisium Runeforging options, Liquid/Distilled Emotions, and Desecration pools.

**CLI Entrypoints:**
```bash
python3 -m craft2exile.ingest.manifest --check
python3 -m craft2exile.ingest.build_db
```

---

## Stage 2: LLM Tool-Calling Hypothesis and Structural Anti-Hallucination Firewall

**Modules:**
- `craft2exile/llm/config.py`
- `craft2exile/llm/tools.py`
- `craft2exile/llm/agent.py`
- `craft2exile/solver/poe1_guard.py`
- `craft2exile/schemas.py`

**Strict Schema and Tool Contract:**
`Craft2ExileLLMAgent` (`craft2exile/llm/agent.py`) connects to any OpenAI-compatible `/chat/completions` endpoint configured via `LLMConfig` (`CRAFT2EXILE_LLM_BASE_URL`, `CRAFT2EXILE_LLM_MODEL`, `CRAFT2EXILE_LLM_API_KEY`, defaulting to `https://api.openai.com/v1` and `gpt-4.1-mini` when unset). Every Pydantic model in `craft2exile/schemas.py` enforces `ConfigDict(extra="forbid")`.

The agent queries `Craft2ExileDB` exclusively through 8 strict JSON-Schema tools defined in `craft2exile/llm/tools.py`:
1. `list_classes_and_ascendancies`
2. `search_gems`
3. `search_uniques`
4. `search_base_items`
5. `search_mods`
6. `search_passives`
7. `search_atlas`
8. `propose_and_verify_build`

**Scenario 1 and Scenario 2 Execution:**
- **Scenario 1 (`run_prompt`):** Given a natural-language build request, the LLM batches FTS5 search calls to retrieve canonical primary keys (`gem_id`, `mod_id`, `base_name`, `node_ids`, `atlas_node_ids`) and submits a structured candidate to `propose_and_verify_build`. If validation fails, the tool returns exact `violations` and targeted repair instructions so the agent corrects only the failing IDs on the next turn.
- **Scenario 2 (`run_critique`):** Given a rejected `VerifiedBuildReport` and a `RejectionCritique` (`too_squishy`, `low_dps`, `too_expensive_gear`, `spirit_tight`, `different_skill`, `different_ascendancy`, `different_scaling`, `general_alternative`), the agent explores a distinct Pareto-improving branch while re-verifying every constraint from scratch.

**Structural Anti-Hallucination Firewall:**
- **Canonical primary-key gate:** Every class, ascendancy, base item, unique, modifier, gem, passive node, and Atlas node is resolved against `data/craft2exile.db`. Unknown or free-text names are rejected before simulation.
- **PoE 1 and obsolete pre-0.5 mechanic guard (`craft2exile/solver/poe1_guard.py`):** `check_poe1_leakage` scans `BuildSpec` fields and accompanying prose to block Path of Exile 1 carryovers (Orb of Scouring, Hideout Crafting Bench, Orb of Alteration, Orb of Fusing, 6-link equipment sockets, Chromatic Orbs, PoE 1 utility flasks, Cluster Jewels, Mastery passives, Pantheon, Spell Suppression, 75% default block cap) as well as removed pre-0.5 PoE 2 crafting Omens.
- **Engine-formatted numeric boundary:** All displayed combat, defense, attribute, Spirit, and crafting probability numbers are formatted deterministically from `PobEvalResult` and `ItemCraftingPlan` rather than trusted from LLM prose.

---

## Stage 3: Symbolic Graph and Legality Solvers

**Modules:**
- `craft2exile/solver/tree_solver.py`
- `craft2exile/solver/item_validator.py`
- `craft2exile/solver/gem_validator.py`
- `craft2exile/solver/validator.py`
- `craft2exile/planner/planner.py`

**Deterministic Invariants Checked by `validate_build` (`craft2exile/solver/validator.py`):**
1. **Passive Tree, Ascendancy, Weapon Set, and Atlas Connectivity (`PassiveTreeSolver` in `tree_solver.py`):**
   - Uses `networkx` shortest-path and Steiner-like subgraph routing over `main_graph`, `asc_graph`, and `atlas_graph`.
   - Enforces exact level + quest passive point budget: `max_passive_points_for_level(level) = max(0, level - 1) + 24` (`QUEST_PASSIVE_POINTS = 24`, max 123 at level 100).
   - Enforces connected paths from the class start node, `MAX_ASCENDANCY_POINTS = 8` on the Ascendancy graph, and `MAX_WEAPON_SET_POINTS = 24` for Weapon Set 1 and Weapon Set 2 split allocations.
   - Enforces strict graph isolation so Atlas Skill Tree nodes (`atlas_profile`) never mix with character combat passives.
2. **Item, ModGroup, and Rune Legality (`validate_items` in `item_validator.py`):**
   - Verifies every `base_name` against `base_items` and every `UNIQUE` against `uniques`.
   - Enforces rarity affix limits: `MAX_RARE_PREFIXES = 3`, `MAX_RARE_SUFFIXES = 3`, `MAX_MAGIC_PREFIXES = 1`, `MAX_MAGIC_SUFFIXES = 1`.
   - Enforces distinct `mod_group` values per item and verifies positive spawn weight on the target base tags and `item_level`.
   - Enforces base `socket_limit` for socketed Runes and Soul Cores.
3. **Gem, Weapon, Lineage, Spirit, and Attribute Legality (`validate_gems` in `gem_validator.py`):**
   - Verifies all active, support, spirit, and lineage support gems against `gems`, and enforces active-vs-support slot roles.
   - Verifies active skill weapon compatibility against equipped Weapon Set 1/2 slots.
   - Enforces the PoE 2 Lineage Support copy cap: maximum 1 copy per Lineage Support gem across the entire build, raised to 3 when *Solus Ipse* is equipped.
   - Verifies Spirit reservation (`spirit_unreserved >= 0`) and STR/DEX/INT attribute requirements against PoB2 evaluation outputs.

---

## Stage 4: Persistent Headless LuaJIT `PathOfBuilding-PoE2` Simulation and Ablation

**Modules:**
- `craft2exile/pob/bootstrap.lua`
- `craft2exile/pob/bridge.lua`
- `craft2exile/pob/xml_builder.py`
- `craft2exile/pob/client.py`
- `craft2exile/planner/conflict_audit.py`
- `craft2exile/planner/exporter.py`

**Headless Daemon Lifecycle:**
- `Pob2Client` (`craft2exile/pob/client.py`) spawns a persistent `luajit` process running `craft2exile/pob/bridge.lua` with `cwd=vendor/PathOfBuilding-PoE2/src`.
- `bridge.lua` redirects PoB2 stdout/print output to `stderr`, loads `craft2exile/pob/bootstrap.lua` (which boots unmodified `PathOfBuilding-PoE2` headless), and serves newline-delimited JSON-RPC 2.0 requests on `stdin`/`stdout`.
- `xml_builder.py` serializes `BuildSpec` to canonical `<PathOfBuilding2>` XML (`POB2_TARGET_VERSION = "0_1"`, `POB2_TREE_VERSION = "0_5"`) with standardized non-inflated `pinnacle_boss_clean` configuration, and implements `encode_pob_code` / `decode_pob_code` (zlib deflate + URL-safe Base64).

**Round-Trip Stat Drift Gate (`0.0%` Tolerance):**
1. The engine evaluates the generated XML in `Pob2Client` to obtain `eval_result` and the exported PoB2 share code (`pob_code`).
2. It decodes `pob_code` back to XML, re-evaluates it in the daemon as `round_trip_eval`, and compares all 32 fields in `ROUND_TRIP_STAT_FIELDS` (`combined_dps`, `full_dps`, `total_dps`, `life`, `energy_shield`, `total_ehp`, max hits, resistances, attributes, Spirit, regen).
3. `validate_build` rejects any build whose `max_stat_drift_pct > 1e-4`.

**Single-Slot Ablation Auditing (`conflict_audit.py`):**
- On the warm LuaJIT daemon, `Pob2Client` runs single-component removal ablations across equipped item slots, support gems, and notable/ascendancy passives, producing `AblationDelta` records (`dps_delta_pct`, `ehp_delta_pct`, `life_delta`, `es_delta`, `spirit_delta`).
- `build_conflict_audit` ranks top offensive and defensive anchors, flags `DEAD SLOT` / zero-impact components (`|dps_delta_pct| < 0.5%` and `|ehp_delta_pct| < 0.5%`), and surfaces suffix pressure, Chaos mitigation gaps, tight Spirit margins, attribute headroom, and physical max-hit bottlenecks.
- `exporter.py` (`export_verified_build`) writes the verified `.report.json`, PoB2 share code, and Markdown crafting sheet to `exports/`.

---

## Stage 5: Deterministic PoE 2 Patch `0.5.5` Rare Crafting Probability Solver

**Modules and Schemas:**
- `craft2exile/crafting/` (deterministic crafting step planner and probability engine)
- `craft2exile/schemas.py` (`CraftingStepSpec`, `ItemCraftingPlan`, `ItemSpec.crafting_plan`)

**Exact Pool-Weight Probability Math:**
For each crafting step over the legal remaining modifier pool (filtered by `base_name` tags, `item_level`, open prefix/suffix slot, and unallocated `mod_group` values):
- Single-try hit probability:
  $$p = \frac{w_{\text{target}}}{\sum_{m \in \mathcal{M}_{\text{legal}}} w_m}$$
- Expected attempts:
  $$E[\text{tries}] = \frac{1}{p}$$
- 90%-confidence attempt count:
  $$N_{90} = \left\lceil \frac{\ln(0.1)}{\ln(1 - p)} \right\rceil$$

**PoE 2 Patch `0.5.5` Crafting Mechanics Modeled:**
- **Single crafted-slot cap:** Tracks `crafted_slot_used` so Patch `0.5` crafted-slot limits are never violated.
- **Essence openers and Perfect Essences (`opener_essence`, `perfect_essence_crystallise`):** Deterministic guaranteed-mod openers and crystallised target affix upgrades.
- **Omen-guided Exaltation (`omen_exalt`):** Sinistral Exaltation (prefix-only pool) and Dextral Exaltation (suffix-only pool), combined with Greater and Perfect Exalted Orb `req_level` floor filters that prune low-tier weights from the denominator.
- **Fracturing Orb lock (`fracture_lock`):** Exact `1/4` lock probability on a 4-modifier Rare before subsequent Chaos or Exalt steps.
- **Omen-guided Chaos (`omen_whittle_chaos`, `omen_erasure_chaos`):** *Omen of Whittling* targets the modifier with `min(req_level)` on the item (`whittling_lowest_req_level` and `whittling_warning` when the target mod ties or sits lowest); *Omen of Sinistral/Dextral Erasure* restricts removal to prefix or suffix sides.
- **Desecration reveal (`desecration_reveal`):** Models the 3-choice weighted draw without replacement from the eligible Desecration pool.
- **Socketed Augments and Finishes (`rune_socket`, `verisium_runeforge`, `distilled_emotion`):** Recommends legal Runes/Soul Cores within `socket_limit`, Verisium Runeforging options, and Distilled Emotion amulet anointments, aggregating total expected currency into `total_currency_budget`.

---

## Stage 6: Streaming JSON-RPC 2.0 IPC and Native Rust Zed `gpui` (`0.2.2`) Desktop Workbench

**Modules:**
- `craft2exile/server.py` (`Craft2ExileServer`)
- `crates/craft2exile-gpui/src/main.rs`
- `crates/craft2exile-gpui/src/rpc.rs` (`RpcBridge`, `RpcCommand`, `RpcEvent`)
- `crates/craft2exile-gpui/src/app.rs` (`Craft2ExileApp`, `CenterTab`)
- `crates/craft2exile-gpui/src/canvas_tree.rs` (`Camera2D`, `TreePaintInput`, `TreeRenderMetrics`)
- `crates/craft2exile-gpui/src/types.rs` (`SpatialGraph`, `GraphBundle`, `VerifiedBuildReport`)

**Wire Protocol (Newline-Delimited JSON-RPC 2.0 over stdio):**
All diagnostic output from Python and LuaJIT goes to `stderr`; `stdout` carries strictly JSON-RPC 2.0 frames.

| Method | Direction | Purpose |
| --- | --- | --- |
| `ping` | Request -> Response | Checks server readiness, patch version (`0.5.5.10`), tree version (`0_5`), and LLM configuration status |
| `get_graph_bundle` | Request -> Response | Returns `meta`, 4,914 passive nodes + edges, 537 Atlas nodes + orbit-computed coordinates + edges, and `initial_reports` |
| `generate_build` | Request -> Response | Runs Scenario 1 build generation (`prompt`, `use_llm`) and returns `report`, `tool_trace`, `assistant_notes`, and `export_paths` |
| `branch_build` | Request -> Response | Runs Scenario 2 Pareto branching (`prompt`, `rejected_report`, `reason_code`, `notes`, `use_llm`) |
| `get_llm_config` | Request -> Response | Reads the active LLM endpoint URL, model name, and redacted API key presence from OS-native user config |
| `set_llm_config` | Request -> Response | Validates and persists updated LLM settings to the OS-native config path and hot-reloads the server config |
| `tool_event` | Server Notification | Streams live `ToolCallTraceEvent` objects (`step`, `tool_name`, `arguments_summary`, `result_summary`, `duration_ms`, `ok`) during multi-turn LLM runs |

**GPU-Accelerated Rendering and Workbench Views:**
- `canvas_tree.rs` renders the 4,914-node Character Passive Tree and 537-node Atlas Tree using `gpui::canvas`, `window.paint_layer`, viewport frustum culling via `Camera2D::viewport_world_rect`, chunked `PathBuilder::stroke` batches (at most 1,000 segments per Lyon batch to stay inside `u16` vertex index bounds), and instanced `PaintQuad` node circles.
- Workbench views include the Passive Skill Tree, PoB2 Ablation Waterfall (dual DPS/EHP delta bars), isolated Atlas Skill Tree, Gear Crafting Inspector (rendering `ItemCraftingPlan` steps, probabilities, and currency budgets), live tool-call trace stream, and one-click Scenario 2 rejection buttons.
- CLI flags for `craft2exile-gpui`: `--tab <passive|ablations|atlas>` and `--build-index <N>`.

**OS-Native User Config Persistence:**
- Windows: `%APPDATA%\Craft2Exile\config.json`
- macOS: `~/Library/Application Support/Craft2Exile/config.json`
- Linux: `~/.config/craft2exile/config.json`

---

## Stage 7: Zero-Prerequisite Cross-OS Standalone Execution

**Modules and Build Pipelines:**
- `packaging/` (PyInstaller specs and cross-OS bundling scripts)
- `.github/workflows/release.yml` (automated multi-OS release build matrix)
- `crates/craft2exile-gpui/src/rpc.rs` (sidecar and data-root discovery)

**Runtime Discovery Order:**
When launched outside a developer checkout, the Rust `craft2exile-gpui` binary resolves its runtime bundle relative to the executable directory before falling back to a workspace `python3 -m craft2exile.server`:
1. Locate the frozen `PyInstaller` backend sidecar (`craft2exile-server` on Linux/macOS, `craft2exile-server.exe` on Windows).
2. Locate co-bundled runtime assets: the `luajit` binary, unmodified `PathOfBuilding-PoE2/src` Lua tree, and pre-built `data/craft2exile.db`.
3. Spawn the sidecar over stdio JSON-RPC 2.0 with zero requirement for a system Python, Cargo, or LuaJIT installation.

**Release Artifacts:**
- **Windows:** Standalone `.zip` archive containing `craft2exile-gpui.exe`, `craft2exile-server.exe`, `luajit.exe`, `PathOfBuilding-PoE2/src`, and `data/craft2exile.db`.
- **macOS:** Self-contained `Craft2Exile.app` bundle packaged as a `.dmg` disk image.
- **Linux:** Single-file self-extracting `.bin` installer and portable `.tar.gz` archive.
