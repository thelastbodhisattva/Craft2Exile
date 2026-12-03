"""Persistent stdio JSON-RPC 2.0 server for Craft2Exile's GPUI front-end and automation clients.

Run via: `python3 -m craft2exile.server` or frozen `craft2exile-server` sidecar binary.
Reads newline-delimited JSON-RPC 2.0 requests from stdin and writes JSON-RPC 2.0
responses and streaming `tool_event` notifications to stdout. All diagnostic logs
go strictly to stderr so stdout remains valid JSON-RPC.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Optional

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.ingest.manifest import REPOE_DIR, WORKSPACE_ROOT
from craft2exile.llm.agent import AgentRunResult, Craft2ExileLLMAgent, ToolCallTraceEvent
from craft2exile.llm.config import LLMConfig
from craft2exile.planner.exporter import export_verified_build
from craft2exile.planner.planner import Craft2ExilePlanner
from craft2exile.pob.client import Pob2Client
from craft2exile.schemas import RejectionCritique, VerifiedBuildReport

BUNDLED_ATLAS_JSON_PATH = WORKSPACE_ROOT / "data" / "Atlas.json"
REPOE_ATLAS_JSON_PATH = REPOE_DIR / "data" / "passive_skill_trees" / "Atlas.json"
BUNDLED_EXPORTS_DIR = WORKSPACE_ROOT / "exports"


def resolve_user_exports_dir() -> Path:
    """Return an OS-writable directory for generated build exports."""
    override = os.environ.get("CRAFT2EXILE_EXPORTS_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if not getattr(sys, "frozen", False) and os.access(WORKSPACE_ROOT, os.W_OK):
        return BUNDLED_EXPORTS_DIR
    if sys.platform == "win32" or os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "Craft2Exile" / "exports"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Craft2Exile" / "exports"
    xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return xdg_data / "craft2exile" / "exports"


def resolve_os_user_config_fallback() -> Path:
    override = os.environ.get("CRAFT2EXILE_USER_CONFIG_PATH")
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform == "win32" or os.name == "nt":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        return base / "Craft2Exile" / "config.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Craft2Exile" / "config.json"
    xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return xdg_cfg / "craft2exile" / "config.json"


def _compute_atlas_coordinates() -> dict[int, tuple[float, float]]:
    """Compute exact (x, y) coordinates for PoE 2 Atlas Skill Tree nodes from orbit geometry."""
    coords: dict[int, tuple[float, float]] = {}
    atlas_json_path = (
        BUNDLED_ATLAS_JSON_PATH if BUNDLED_ATLAS_JSON_PATH.is_file() else REPOE_ATLAS_JSON_PATH
    )
    if not atlas_json_path.is_file():
        return coords

    data = json.loads(atlas_json_path.read_text(encoding="utf-8"))
    orbit_radii = data.get("orbit_radii") or [0]
    skills_per_orbit = data.get("skills_per_orbit") or [1]

    for grp in data.get("groups") or []:
        gx = float(grp.get("x") or 0.0)
        gy = float(grp.get("y") or 0.0)
        for p in grp.get("passives") or []:
            try:
                nid = int(p["hash"])
            except (KeyError, TypeError, ValueError):
                continue
            orbit = int(p.get("radius") or 0)
            pos = int(p.get("position_clockwise") or 0)
            r = float(orbit_radii[orbit]) if 0 <= orbit < len(orbit_radii) else 0.0
            n = int(skills_per_orbit[orbit]) if 0 <= orbit < len(skills_per_orbit) else 1
            angle = 2.0 * math.pi * pos / max(n, 1)
            x = gx + r * math.sin(angle)
            y = gy - r * math.cos(angle)
            coords[nid] = (round(x, 3), round(y, 3))
    return coords


class Craft2ExileServer:
    """JSON-RPC 2.0 handler managing Craft2ExileDB, persistent Pob2Client, CraftingSolver, and LLM agent."""

    def __init__(self, out_stream: Any = None) -> None:
        self._out = out_stream or sys.stdout
        self.db = Craft2ExileDB()
        self.config = LLMConfig.from_env()
        self.meta = self.db.get_meta()
        self._pob: Optional[Pob2Client] = None
        self._planner: Optional[Craft2ExilePlanner] = None
        self._agent: Optional[Craft2ExileLLMAgent] = None
        self._crafting_solver: Any = None
        self._atlas_coords: Optional[dict[int, tuple[float, float]]] = None

    def close(self) -> None:
        if self._pob is not None:
            try:
                self._pob.close()
            except Exception:
                pass
            self._pob = None
        self.db.close()

    def _get_crafting_solver(self) -> Any:
        if self._crafting_solver is not None:
            return self._crafting_solver
        try:
            from craft2exile.crafting.solver import CraftingProbabilitySolver

            self._crafting_solver = CraftingProbabilitySolver(self.db)
        except Exception:
            self._crafting_solver = None
        return self._crafting_solver

    def _enrich_report_crafting(self, report: VerifiedBuildReport) -> VerifiedBuildReport:
        solver = self._get_crafting_solver()
        if solver is None:
            return report
        for item in report.spec.items:
            if item.crafting_plan is None:
                try:
                    item.crafting_plan = solver.plan_item(item)
                except Exception as exc:
                    print(
                        f"[craft2exile.server] crafting solver note on {item.slot}: {exc}",
                        file=sys.stderr,
                        flush=True,
                    )
        return report

    def _enrich_report_dict(self, data: dict[str, Any]) -> dict[str, Any]:
        solver = self._get_crafting_solver()
        if solver is None:
            return data
        try:
            rep = VerifiedBuildReport.model_validate(data)
            rep = self._enrich_report_crafting(rep)
            return rep.model_dump()
        except Exception:
            return data

    def _load_initial_reports(self) -> list[dict[str, Any]]:
        """Load saved VerifiedBuildReport JSON files from user exports and bundled benchmark exports."""
        reports: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        roots: list[Path] = []
        user_exp = resolve_user_exports_dir()
        for cand in (user_exp, BUNDLED_EXPORTS_DIR):
            if cand not in roots:
                roots.append(cand)

        for exports_dir in roots:
            for sub in ("live", "benchmark"):
                base = exports_dir / sub
                if not base.is_dir():
                    continue
                for path in sorted(base.glob("*/*.report.json")):
                    try:
                        data = json.loads(path.read_text(encoding="utf-8"))
                        bid = str((data.get("spec") or {}).get("build_id") or path.stem)
                        if bid in seen_ids:
                            continue
                        seen_ids.add(bid)
                        reports.append(self._enrich_report_dict(data))
                    except Exception as exc:
                        print(
                            f"[craft2exile.server] skipping {path}: {exc}",
                            file=sys.stderr,
                            flush=True,
                        )
        return reports

    def _ensure_engine(self) -> tuple[Craft2ExilePlanner, Craft2ExileLLMAgent]:
        if self._pob is None:
            self._pob = Pob2Client()
            self._pob.start()
        if self._planner is None:
            self._planner = Craft2ExilePlanner(self.db, self._pob)
        if self._agent is None:
            self._agent = Craft2ExileLLMAgent(self.db, self._pob, config=self.config)
        return self._planner, self._agent

    def _write_json_line(self, payload: dict[str, Any]) -> None:
        self._out.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._out.flush()

    def _emit_tool_event(self, event: ToolCallTraceEvent) -> None:
        self._write_json_line(
            {
                "jsonrpc": "2.0",
                "method": "tool_event",
                "params": event.model_dump(),
            }
        )

    def _public_llm_config(self) -> dict[str, Any]:
        if hasattr(self.config, "to_public_dict"):
            return self.config.to_public_dict()
        key = getattr(self.config, "api_key", None) or ""
        masked = f"{key[:4]}...{key[-4:]}" if len(key) >= 8 else ("***" if key else "")
        return {
            "base_url": self.config.base_url,
            "model": self.config.model,
            "has_api_key": bool(key),
            "api_key_masked": masked,
            "config_path": str(resolve_os_user_config_fallback()),
        }

    # ------------------------------------------------------------------
    # RPC Methods
    # ------------------------------------------------------------------

    def rpc_ping(self, params: dict[str, Any]) -> dict[str, Any]:
        pub = self._public_llm_config()
        return {
            "ready": True,
            "patch_version": self.meta.get("patch_version", "0.5.5.10"),
            "tree_version": self.meta.get("pob_tree_version") or self.meta.get("tree_version", "0_5"),
            "llm_model": self.config.model,
            "llm_base_url": self.config.base_url,
            "llm_configured": self.config.is_configured,
            "config_path": pub.get("config_path", ""),
        }

    def rpc_get_llm_config(self, params: dict[str, Any]) -> dict[str, Any]:
        return self._public_llm_config()

    def rpc_set_llm_config(self, params: dict[str, Any]) -> dict[str, Any]:
        base_url = str(params.get("base_url") or self.config.base_url).strip()
        model = str(params.get("model") or self.config.model).strip()
        raw_key = params.get("api_key")
        api_key_str = str(raw_key).strip() if raw_key is not None else ""

        if hasattr(LLMConfig, "save_to_user_config"):
            saved_path = LLMConfig.save_to_user_config(
                base_url=base_url,
                model=model,
                api_key=api_key_str if api_key_str else None,
            )
            self.config = LLMConfig.from_env()
        else:
            cfg_path = resolve_os_user_config_fallback()
            existing: dict[str, Any] = {}
            if cfg_path.is_file():
                try:
                    existing = json.loads(cfg_path.read_text(encoding="utf-8"))
                except Exception:
                    existing = {}
            final_key = (
                api_key_str
                if api_key_str and api_key_str != "***" and "..." not in api_key_str
                else str(existing.get("api_key") or getattr(self.config, "api_key", "") or "")
            )
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"base_url": base_url, "model": model, "api_key": final_key}
            cfg_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            try:
                os.chmod(cfg_path, 0o600)
            except OSError:
                pass
            saved_path = cfg_path
            self.config.base_url = base_url
            self.config.model = model
            if final_key:
                self.config.api_key = final_key

        if self._agent is not None:
            self._agent.config = self.config
        res = self._public_llm_config()
        res["config_path"] = str(saved_path)
        return res

    def rpc_get_graph_bundle(self, params: dict[str, Any]) -> dict[str, Any]:
        pgraph = self.db.get_passive_graph_data()
        agraph = self.db.get_atlas_graph_data()
        if self._atlas_coords is None:
            self._atlas_coords = _compute_atlas_coordinates()

        passive_nodes = []
        for nid, n in pgraph["nodes"].items():
            raw = n.get("raw") if isinstance(n.get("raw"), dict) else {}
            passive_nodes.append(
                {
                    "id": int(nid),
                    "name": str(n.get("name") or ""),
                    "node_type": str(n.get("node_type") or "Normal"),
                    "ascendancy_name": str(n.get("ascendancy_name") or ""),
                    "x": float(raw.get("x") or 0.0),
                    "y": float(raw.get("y") or 0.0),
                    "stats": list(n.get("stats") or []),
                }
            )

        atlas_nodes = []
        for nid, n in agraph["nodes"].items():
            x, y = self._atlas_coords.get(int(nid), (0.0, 0.0))
            atlas_nodes.append(
                {
                    "id": int(nid),
                    "name": str(n.get("name") or ""),
                    "node_type": str(n.get("node_type") or "Normal"),
                    "category": str(n.get("category") or ""),
                    "x": float(x),
                    "y": float(y),
                    "stats": list(n.get("stats") or []),
                }
            )

        return {
            "meta": self.meta,
            "passive_nodes": passive_nodes,
            "passive_edges": [[int(a), int(b)] for a, b in pgraph["edges"]],
            "atlas_nodes": atlas_nodes,
            "atlas_edges": [[int(a), int(b)] for a, b in agraph["edges"]],
            "initial_reports": self._load_initial_reports(),
        }

    def _package_run_result(self, run: AgentRunResult) -> dict[str, Any]:
        self._enrich_report_crafting(run.report)
        out_dir = resolve_user_exports_dir() / "live" / run.report.spec.build_id
        export_paths = export_verified_build(run.report, out_dir)
        return {
            "report": run.report.model_dump(),
            "tool_trace": [e.model_dump() for e in run.tool_trace],
            "model": run.model,
            "used_live_llm": run.used_live_llm,
            "assistant_notes": run.assistant_notes,
            "export_paths": export_paths,
        }

    def rpc_generate_build(self, params: dict[str, Any]) -> dict[str, Any]:
        prompt = str(params.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("Missing required parameter 'prompt'.")
        use_llm = bool(params.get("use_llm", True))
        planner, agent = self._ensure_engine()

        if use_llm:
            run = agent.run_prompt(prompt, on_event=self._emit_tool_event)
        else:
            report = planner.recommend(prompt)
            self._enrich_report_crafting(report)
            run = AgentRunResult(
                report=report,
                tool_trace=[],
                model=self.config.model,
                used_live_llm=False,
                assistant_notes="Generated via deterministic neuro-symbolic planner (use_llm=false).",
            )
        return self._package_run_result(run)

    def rpc_branch_build(self, params: dict[str, Any]) -> dict[str, Any]:
        prompt = str(params.get("prompt") or "").strip()
        rejected_raw = params.get("rejected_report")
        if not prompt or not isinstance(rejected_raw, dict):
            raise ValueError("Missing required parameters 'prompt' and 'rejected_report'.")
        reason_code = str(params.get("reason_code") or "general_alternative")
        notes = str(params.get("notes") or "")
        use_llm = bool(params.get("use_llm", True))

        rejected = VerifiedBuildReport.model_validate(rejected_raw)
        critique = RejectionCritique(reason_code=reason_code, notes=notes)  # type: ignore[arg-type]
        planner, agent = self._ensure_engine()

        if use_llm:
            run = agent.run_critique(prompt, rejected, critique, on_event=self._emit_tool_event)
        else:
            report = planner.branch_alternative(prompt, rejected, critique)
            self._enrich_report_crafting(report)
            run = AgentRunResult(
                report=report,
                tool_trace=[],
                model=self.config.model,
                used_live_llm=False,
                assistant_notes="Branched via deterministic neuro-symbolic planner (use_llm=false).",
            )
        return self._package_run_result(run)

    def handle_request(self, req: dict[str, Any]) -> Optional[dict[str, Any]]:
        req_id = req.get("id")
        method = req.get("method")
        params = req.get("params") or {}
        if not isinstance(params, dict):
            params = {}

        handlers = {
            "ping": self.rpc_ping,
            "get_llm_config": self.rpc_get_llm_config,
            "set_llm_config": self.rpc_set_llm_config,
            "get_graph_bundle": self.rpc_get_graph_bundle,
            "generate_build": self.rpc_generate_build,
            "branch_build": self.rpc_branch_build,
        }
        fn = handlers.get(str(method))
        if fn is None:
            if req_id is None:
                return None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

        try:
            result = fn(params)
            if req_id is None:
                return None
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:
            print(f"[craft2exile.server] error in {method}: {exc}", file=sys.stderr, flush=True)
            if req_id is None:
                return None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": f"{type(exc).__name__}: {exc}"},
            }

    def serve_forever(self, in_stream: Any = None) -> None:
        stream = in_stream or sys.stdin
        for raw_line in stream:
            line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError as exc:
                self._write_json_line(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": f"Parse error: {exc}"},
                    }
                )
                continue
            if not isinstance(req, dict):
                continue
            resp = self.handle_request(req)
            if resp is not None:
                self._write_json_line(resp)


def main() -> None:
    server = Craft2ExileServer()
    try:
        server.serve_forever()
    finally:
        server.close()


if __name__ == "__main__":
    main()
