"""OpenAI-compatible tool-calling theorycrafting agent with closed-loop PoB2 verification."""

from __future__ import annotations

import json
import time
from typing import Any, Callable, Optional

import requests
from pydantic import BaseModel, ConfigDict, Field

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.llm.config import LLMConfig
from craft2exile.llm.tools import (
    Craft2ExileToolExecutor,
    get_openai_tool_schemas,
    summarize_tool_arguments,
    summarize_tool_result,
)
from craft2exile.planner.planner import Craft2ExilePlanner
from craft2exile.pob.client import Pob2Client
from craft2exile.schemas import RejectionCritique, VerifiedBuildReport

SYSTEM_PROMPT = """You are Craft2Exile, a neuro-symbolic Path of Exile 2 (Patch 0.5.5.10) build architect.
You NEVER invent item names, mod IDs, gem IDs, passive node IDs, or DPS/EHP numbers in prose.
Every entity must come from your database search tools and pass headless PathOfBuilding-PoE2 verification.

Workflow (be fast and decisive — aim to call propose_and_verify_build by turn 2 or 3):
1. Turn 1: Batch parallel search calls to gather canonical IDs:
   - `list_classes_and_ascendancies()` for exact class and ascendancy names.
   - `search_gems(...)` for 1 active skill (kind='skill'), 3-5 supports (kind='support' or 'lineage_support'), and 1 Spirit gem (kind='spirit'). Match active skill weapon_types to Weapon 1.
   - `search_uniques(...)` (e.g., Pillar of the Caged God, Hand of Wisdom and Action, Astramentis) OR `search_base_items(...)` for Weapon 1.
   - `search_passives(query, node_type='Notable')` for 4-6 main-tree notables, and `search_passives('', node_type='Notable', ascendancy_name=...)` for up to 4 ascendancy notables.
   - `search_atlas(...)` for 4-6 endgame Atlas nodes.
2. Turn 2 (or Turn 3 at latest): Call `propose_and_verify_build(...)` with those exact canonical IDs!
   - Do NOT waste turns searching for every minor armour slot: omitted armour/jewellery slots are automatically filled with legal craftable Rares. Specify Weapon 1 and 1-3 key Uniques (or a Rare Weapon 1 with 1-3 legal mods).
   - Rare items allow at most 3 Prefixes and 3 Suffixes, all with distinct `mod_group` values legal for `base_name`.
   - At most 1 copy of any Lineage Support gem across the entire build (unless Solus Ipse is equipped).
   - Strictly PoE 2 mechanics only (no PoE 1 terms).
3. If `propose_and_verify_build` returns `passed_verification: false`, read `violations` and `fix_instructions`, fix only the violating IDs, and call `propose_and_verify_build` again.
4. Once `passed_verification: true`, reply with a brief 2-3 sentence summary citing only the verified PoB2 numbers."""


class ToolCallTraceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step: int
    tool_name: str
    arguments_summary: str
    result_summary: str
    duration_ms: float
    ok: bool


class AgentRunResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report: VerifiedBuildReport
    tool_trace: list[ToolCallTraceEvent] = Field(default_factory=list)
    model: str
    used_live_llm: bool
    assistant_notes: str = ""


CompletionFn = Callable[[list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]]


def format_deterministic_build_summary(
    report: VerifiedBuildReport,
    used_live_llm: bool,
    model: str,
) -> str:
    """Build a 100% engine-derived summary strictly from VerifiedBuildReport fields.

    Never includes unverified LLM-authored DPS, EHP, percentage, or crafting-odds prose.
    """
    spec = report.spec
    e = report.eval_result
    primary_skill = spec.gem_groups[0].active_gem.name if spec.gem_groups else "None"
    weapon_1 = next((it for it in spec.items if it.slot == "Weapon 1"), None)
    weapon_desc = (
        f"{weapon_1.name} ({weapon_1.base_name})" if weapon_1 is not None else "Unarmed"
    )
    uniques = [it.name for it in spec.items if it.rarity == "UNIQUE"]
    uniques_str = ", ".join(uniques) if uniques else "Craftable Rares"
    source_label = f"LLM ({model})" if used_live_llm else "Deterministic Planner"
    return (
        f"{spec.title} [{spec.passives.class_name} / {spec.passives.ascendancy_name}, "
        f"Patch {spec.patch_version}] verified via {source_label}: "
        f"Primary skill {primary_skill} with {weapon_desc} (Gear: {uniques_str}). "
        f"PoB2 Pinnacle DPS {e.combined_dps:,.1f}, Total EHP {e.total_ehp:,.0f} "
        f"(Life {e.life:,.0f} / ES {e.energy_shield:,.0f}), "
        f"Spirit {e.spirit_unreserved:.0f}/{e.spirit_total:.0f}, "
        f"Round-trip drift {report.max_stat_drift_pct:.4f}%. "
        f"Atlas: {spec.atlas_profile.strategy_name}."
    )


class Craft2ExileLLMAgent:
    """Multi-turn LLM tool-calling agent backed by Craft2ExileDB and headless PoB2."""

    def __init__(
        self,
        db: Craft2ExileDB,
        pob: Pob2Client,
        config: Optional[LLMConfig] = None,
        completion_fn: Optional[CompletionFn] = None,
    ) -> None:
        self.db = db
        self.pob = pob
        self.config = config or LLMConfig.from_env()
        self.planner = Craft2ExilePlanner(db, pob)
        self.tools_schema = get_openai_tool_schemas()
        self._completion_fn = completion_fn

    def _call_openai_compat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Call the configured OpenAI-compatible /chat/completions endpoint with retries."""
        if self._completion_fn is not None:
            return self._completion_fn(messages, tools)

        if not self.config.is_configured:
            raise RuntimeError("LLM API key is not configured.")

        url = f"{self.config.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": 0.2,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                resp = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.config.timeout,
                )
                if resp.status_code in (429, 500, 502, 503, 504):
                    last_err = RuntimeError(f"Transient LLM HTTP {resp.status_code}")
                    if attempt < 2:
                        time.sleep(1.0 * (attempt + 1))
                        continue
                    raise last_err
                resp.raise_for_status()
                return resp.json()
            except requests.RequestException as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise RuntimeError("LLM endpoint request failed after retries.") from exc

        raise RuntimeError("LLM endpoint request failed.") from last_err

    def _run_loop(
        self,
        user_message: str,
        fallback_fn: Callable[[], VerifiedBuildReport],
        on_event: Optional[Callable[[ToolCallTraceEvent], None]] = None,
    ) -> AgentRunResult:
        executor = Craft2ExileToolExecutor(self.db, self.pob, planner=self.planner)
        tool_trace: list[ToolCallTraceEvent] = []

        # Fast fallback if no live API key and no injected completion function
        if self._completion_fn is None and not self.config.is_configured:
            report = fallback_fn()
            return AgentRunResult(
                report=report,
                tool_trace=tool_trace,
                model=self.config.model,
                used_live_llm=False,
                assistant_notes=format_deterministic_build_summary(
                    report, used_live_llm=False, model=self.config.model
                ),
            )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]

        step_counter = 0
        proposed_count = 0

        try:
            for turn_idx in range(self.config.max_turns):
                response = self._call_openai_compat(messages, self.tools_schema)
                choices = response.get("choices") or []
                if not choices:
                    break
                msg = choices[0].get("message") or {}
                tool_calls = msg.get("tool_calls") or []
                content = str(msg.get("content") or "")

                assistant_msg: dict[str, Any] = {
                    "role": "assistant",
                    "content": content,
                }
                if tool_calls:
                    assistant_msg["tool_calls"] = tool_calls
                messages.append(assistant_msg)

                if not tool_calls:
                    if executor.last_verified_report is not None:
                        return AgentRunResult(
                            report=executor.last_verified_report,
                            tool_trace=tool_trace,
                            model=self.config.model,
                            used_live_llm=True,
                            assistant_notes=format_deterministic_build_summary(
                                executor.last_verified_report,
                                used_live_llm=True,
                                model=self.config.model,
                            ),
                        )
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "You have not verified a build yet. Call the database search tools and then "
                                "call propose_and_verify_build with canonical IDs."
                            ),
                        }
                    )
                    continue

                for tc in tool_calls:
                    step_counter += 1
                    fn_info = tc.get("function") or {}
                    fn_name = str(fn_info.get("name") or "")
                    raw_args = fn_info.get("arguments")
                    if isinstance(raw_args, str):
                        try:
                            args = json.loads(raw_args) if raw_args.strip() else {}
                        except json.JSONDecodeError:
                            args = {}
                    elif isinstance(raw_args, dict):
                        args = raw_args
                    else:
                        args = {}

                    t0 = time.perf_counter()
                    try:
                        result = executor.dispatch(fn_name, args)
                    except Exception as exc:
                        result = {"error": f"{type(exc).__name__}: {exc}"}
                    dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    if fn_name == "propose_and_verify_build":
                        proposed_count += 1

                    res_summary, ok = summarize_tool_result(fn_name, result)
                    event = ToolCallTraceEvent(
                        step=step_counter,
                        tool_name=fn_name,
                        arguments_summary=summarize_tool_arguments(args),
                        result_summary=res_summary,
                        duration_ms=dur_ms,
                        ok=ok,
                    )
                    tool_trace.append(event)
                    if on_event is not None:
                        on_event(event)

                    payload_for_llm = dict(result)
                    if (
                        turn_idx >= 2
                        and proposed_count == 0
                        and fn_name != "propose_and_verify_build"
                    ):
                        payload_for_llm["_next_step"] = (
                            f"You are on turn {turn_idx + 1}/{self.config.max_turns} and have not called "
                            "propose_and_verify_build yet. Call propose_and_verify_build NOW using the canonical IDs "
                            "you already retrieved (omitted armour/jewellery slots are auto-filled safely)."
                        )

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": str(tc.get("id") or f"call_{step_counter}"),
                            "content": json.dumps(payload_for_llm, ensure_ascii=False),
                        }
                    )

                if executor.last_verified_report is not None:
                    # Strictly discard any raw LLM prose numbers; synthesize deterministic PoB2 summary.
                    return AgentRunResult(
                        report=executor.last_verified_report,
                        tool_trace=tool_trace,
                        model=self.config.model,
                        used_live_llm=True,
                        assistant_notes=format_deterministic_build_summary(
                            executor.last_verified_report,
                            used_live_llm=True,
                            model=self.config.model,
                        ),
                    )
        except Exception:
            report = fallback_fn()
            return AgentRunResult(
                report=report,
                tool_trace=tool_trace,
                model=self.config.model,
                used_live_llm=False,
                assistant_notes=format_deterministic_build_summary(
                    report, used_live_llm=False, model=self.config.model
                ),
            )

        # Max turns reached without a verified build -> graceful deterministic fallback
        report = fallback_fn()
        return AgentRunResult(
            report=report,
            tool_trace=tool_trace,
            model=self.config.model,
            used_live_llm=False,
            assistant_notes=format_deterministic_build_summary(
                report, used_live_llm=False, model=self.config.model
            ),
        )

    def run_prompt(
        self,
        prompt: str,
        on_event: Optional[Callable[[ToolCallTraceEvent], None]] = None,
    ) -> AgentRunResult:
        """Scenario 1: prompt -> tool-calling LLM -> verified PoB2 build."""
        user_msg = (
            f"Design and verify a Path of Exile 2 (Patch {self.planner.patch_version}) build for:\n"
            f"\"{prompt}\"\n\n"
            "Retrieve canonical IDs using your tools and verify with propose_and_verify_build."
        )
        return self._run_loop(
            user_message=user_msg,
            fallback_fn=lambda: self.planner.recommend(prompt),
            on_event=on_event,
        )

    def run_critique(
        self,
        prompt: str,
        rejected: VerifiedBuildReport,
        critique: RejectionCritique,
        on_event: Optional[Callable[[ToolCallTraceEvent], None]] = None,
    ) -> AgentRunResult:
        """Scenario 2: critique a rejected build and branch to a distinct Pareto alternative."""
        rej_spec = rejected.spec
        rej_skill = rej_spec.gem_groups[0].active_gem.name if rej_spec.gem_groups else "Unknown"
        rej_asc = rej_spec.passives.ascendancy_name
        rej_uniques = [it.name for it in rej_spec.items if it.rarity == "UNIQUE"]
        e = rejected.eval_result

        user_msg = (
            f"Original user prompt: \"{prompt}\"\n"
            f"The user REJECTED the previous verified build:\n"
            f"- Title: {rej_spec.title}\n"
            f"- Class / Ascendancy: {rej_spec.passives.class_name} / {rej_asc}\n"
            f"- Primary Skill: {rej_skill}\n"
            f"- Equipped Uniques: {rej_uniques or ['None']}\n"
            f"- Stats: Combined DPS {e.combined_dps:,.1f}, Total EHP {e.total_ehp:,.0f}, "
            f"Spirit unreserved {e.spirit_unreserved:.0f}/{e.spirit_total:.0f}\n"
            f"- Conflict audit: synergies={rejected.conflict_audit.synergies[:3]}, "
            f"conflicts={rejected.conflict_audit.conflicts[:3]}\n\n"
            f"Rejection critique reason_code='{critique.reason_code}'"
            + (f", notes='{critique.notes}'" if critique.notes else "")
            + ".\n\n"
            "Design and verify a DISTINCT Pareto alternative build that directly addresses this critique:\n"
            f"- Choose a DIFFERENT primary active skill than '{rej_skill}'.\n"
            + (
                f"- Choose a DIFFERENT Ascendancy than '{rej_asc}' (same or compatible class).\n"
                if critique.reason_code in ("too_squishy", "different_ascendancy", "general_alternative")
                else ""
            )
            + (
                f"- Do NOT use any of these expensive Uniques: {rej_uniques}; use craftable Rares instead.\n"
                if critique.reason_code == "too_expensive_gear" and rej_uniques
                else ""
            )
            + "Retrieve canonical IDs with your tools and verify with propose_and_verify_build."
        )
        return self._run_loop(
            user_message=user_msg,
            fallback_fn=lambda: self.planner.branch_alternative(prompt, rejected, critique),
            on_event=on_event,
        )
