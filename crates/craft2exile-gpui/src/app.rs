//! Root Zed GPUI workbench view for Craft2Exile v0.3.0.

use crate::canvas_tree::{render_skill_tree_canvas, Camera2D, TreePaintInput, TreeRenderMetrics};
use crate::rpc::{RpcBridge, RpcCommand, RpcEvent};
use crate::types::{
    AblationDelta, CraftingStepSpec, GraphNode, ItemSpec, SpatialGraph, ToolCallTraceEvent,
    VerifiedBuildReport,
};
use gpui::{
    div, prelude::*, px, rgb, rgba, App, AsyncApp, ClipboardItem, Context, FocusHandle, Focusable,
    IntoElement, KeyDownEvent, MouseButton, MouseDownEvent, MouseMoveEvent, MouseUpEvent,
    ScrollDelta, ScrollWheelEvent, SharedString, Task, WeakEntity, Window,
};
use std::collections::HashSet;
use std::rc::Rc;
use std::time::Duration;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CenterTab {
    PassiveTree,
    GearCrafting,
    Ablations,
    AtlasTree,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum InspectorTab {
    Conflicts,
    Equipment,
    Gems,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AblationFilter {
    All,
    Supports,
    Items,
    Ascendancy,
    Passives,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum ActiveField {
    None,
    Prompt,
    BaseUrl,
    Model,
    ApiKey,
}

pub struct Craft2ExileApp {
    focus_handle: FocusHandle,
    active_field: ActiveField,
    prompt_text: String,
    use_llm: bool,
    is_busy: bool,
    status_line: String,
    patch_version: String,
    tree_version: String,
    llm_model: String,
    llm_base_url: String,
    llm_api_key_input: String,
    llm_configured: bool,
    config_path: String,
    show_settings: bool,

    // Graph data
    passive_graph: Rc<SpatialGraph>,
    atlas_graph: Rc<SpatialGraph>,
    passive_camera: Camera2D,
    atlas_camera: Camera2D,
    tree_metrics: TreeRenderMetrics,

    // Interaction state for tree canvas
    drag_last: Option<(f32, f32)>,
    drag_moved: bool,
    selected_node_id: Option<i64>,
    hovered_node_id: Option<i64>,

    // Loaded & generated builds + selected gear slot
    reports: Vec<VerifiedBuildReport>,
    active_idx: usize,
    selected_item_idx: usize,
    explicit_item_override: Option<usize>,
    main_allocated: Rc<HashSet<i64>>,
    asc_allocated: Rc<HashSet<i64>>,
    ws1_allocated: Rc<HashSet<i64>>,
    ws2_allocated: Rc<HashSet<i64>>,
    atlas_allocated: Rc<HashSet<i64>>,

    // Live LLM tool trace
    tool_trace: Vec<ToolCallTraceEvent>,
    assistant_notes: String,

    // Tabs & filters
    center_tab: CenterTab,
    inspector_tab: InspectorTab,
    ablation_filter: AblationFilter,

    // Non-blocking JSON-RPC bridge
    rpc: RpcBridge,
    _poller_task: Task<()>,
}

impl Focusable for Craft2ExileApp {
    fn focus_handle(&self, _cx: &App) -> FocusHandle {
        self.focus_handle.clone()
    }
}

impl Craft2ExileApp {
    pub fn new(
        initial_tab: CenterTab,
        initial_build_idx: usize,
        initial_item_idx: Option<usize>,
        cx: &mut Context<Self>,
    ) -> Self {
        let focus_handle = cx.focus_handle();
        let rpc = RpcBridge::spawn();

        let poller_task = cx.spawn(async move |this: WeakEntity<Self>, cx: &mut AsyncApp| {
            loop {
                cx.background_executor()
                    .timer(Duration::from_millis(25))
                    .await;
                let alive = this
                    .update(cx, |app, cx| {
                        app.poll_rpc_events(cx);
                    })
                    .is_ok();
                if !alive {
                    break;
                }
            }
        });

        let initial_inspector = if initial_tab == CenterTab::GearCrafting {
            InspectorTab::Equipment
        } else {
            InspectorTab::Conflicts
        };

        Self {
            focus_handle,
            active_field: ActiveField::None,
            prompt_text: "Mercenary stat-stacking with Quarterstaff".into(),
            use_llm: true,
            is_busy: false,
            status_line: "Connecting to headless PoB2 + SQLite daemon...".into(),
            patch_version: "0.5.5.10".into(),
            tree_version: "0_5".into(),
            llm_model: "gpt-4.1-mini".into(),
            llm_base_url: "https://api.openai.com/v1".into(),
            llm_api_key_input: String::new(),
            llm_configured: false,
            config_path: String::new(),
            show_settings: false,
            passive_graph: Rc::new(SpatialGraph::default()),
            atlas_graph: Rc::new(SpatialGraph::default()),
            passive_camera: Camera2D {
                center_x: 0.0,
                center_y: 2500.0,
                zoom: 0.048,
            },
            atlas_camera: Camera2D {
                center_x: 0.0,
                center_y: 0.0,
                zoom: 0.08,
            },
            tree_metrics: TreeRenderMetrics::default(),
            drag_last: None,
            drag_moved: false,
            selected_node_id: None,
            hovered_node_id: None,
            reports: Vec::new(),
            active_idx: initial_build_idx,
            selected_item_idx: initial_item_idx.unwrap_or(0),
            explicit_item_override: initial_item_idx,
            main_allocated: Rc::new(HashSet::new()),
            asc_allocated: Rc::new(HashSet::new()),
            ws1_allocated: Rc::new(HashSet::new()),
            ws2_allocated: Rc::new(HashSet::new()),
            atlas_allocated: Rc::new(HashSet::new()),
            tool_trace: Vec::new(),
            assistant_notes: String::new(),
            center_tab: initial_tab,
            inspector_tab: initial_inspector,
            ablation_filter: AblationFilter::All,
            rpc,
            _poller_task: poller_task,
        }
    }

    fn pick_default_item_idx(&mut self) {
        let Some(rep) = self.reports.get(self.active_idx) else {
            self.selected_item_idx = 0;
            return;
        };
        if let Some(ov) = self.explicit_item_override.take() {
            if ov < rep.spec.items.len() {
                self.selected_item_idx = ov;
                return;
            }
        }
        // Prefer the RARE item with the richest 0.5.5 crafting plan (Essence + Omens + Finishes).
        if let Some((idx, _)) = rep
            .spec
            .items
            .iter()
            .enumerate()
            .filter(|(_, it)| it.rarity == "RARE")
            .max_by_key(|(_, it)| {
                it.crafting_plan
                    .as_ref()
                    .map_or(0usize, |cp| cp.steps.len())
            })
        {
            self.selected_item_idx = idx;
        } else {
            self.selected_item_idx = 0;
        }
    }

    fn sync_active_allocations(&mut self, recenter: bool) {
        if let Some(rep) = self.reports.get(self.active_idx) {
            let main_set: HashSet<i64> = rep.spec.passives.node_ids.iter().copied().collect();
            let asc_set: HashSet<i64> = rep
                .spec
                .passives
                .ascendancy_node_ids
                .iter()
                .copied()
                .collect();
            let ws1_set: HashSet<i64> = rep
                .spec
                .passives
                .weapon_set_1_node_ids
                .iter()
                .copied()
                .collect();
            let ws2_set: HashSet<i64> = rep
                .spec
                .passives
                .weapon_set_2_node_ids
                .iter()
                .copied()
                .collect();
            let atl_set: HashSet<i64> = rep
                .spec
                .atlas_profile
                .atlas_node_ids
                .iter()
                .copied()
                .collect();

            if recenter && !self.passive_graph.nodes.is_empty() && !main_set.is_empty() {
                let (cx, cy) = self.passive_graph.allocated_centroid(&main_set);
                self.passive_camera.center_x = cx;
                self.passive_camera.center_y = cy;
                self.passive_camera.zoom = 0.062;
            }
            if recenter && !self.atlas_graph.nodes.is_empty() {
                let (ax, ay) = if !atl_set.is_empty() {
                    self.atlas_graph.allocated_centroid(&atl_set)
                } else {
                    self.atlas_graph.center()
                };
                self.atlas_camera.center_x = ax;
                self.atlas_camera.center_y = ay;
                let (sw, sh) = self.atlas_graph.span();
                self.atlas_camera.zoom = (520.0 / sw.max(sh)).clamp(0.02, 0.35);
            }

            self.main_allocated = Rc::new(main_set);
            self.asc_allocated = Rc::new(asc_set);
            self.ws1_allocated = Rc::new(ws1_set);
            self.ws2_allocated = Rc::new(ws2_set);
            self.atlas_allocated = Rc::new(atl_set);
        }
        self.pick_default_item_idx();
    }

    fn poll_rpc_events(&mut self, cx: &mut Context<Self>) {
        let mut changed = false;
        while let Ok(evt) = self.rpc.evt_rx.try_recv() {
            changed = true;
            match evt {
                RpcEvent::ServerReady {
                    patch_version,
                    tree_version,
                    llm_model,
                    llm_base_url,
                    llm_configured,
                    config_path,
                } => {
                    self.patch_version = patch_version;
                    self.tree_version = tree_version;
                    self.llm_model = llm_model;
                    self.llm_base_url = llm_base_url;
                    self.llm_configured = llm_configured;
                    self.config_path = config_path;
                    self.status_line = format!(
                        "PoB2 LuaJIT daemon online (Patch {}, Tree {})",
                        self.patch_version, self.tree_version
                    );
                }
                RpcEvent::LlmConfigSaved {
                    base_url,
                    model,
                    llm_configured,
                    config_path,
                } => {
                    self.llm_base_url = base_url;
                    self.llm_model = model;
                    self.llm_configured = llm_configured;
                    self.config_path = config_path.clone();
                    self.llm_api_key_input.clear();
                    self.show_settings = false;
                    self.active_field = ActiveField::None;
                    self.status_line = format!("Saved LLM config to {config_path}");
                }
                RpcEvent::BundleLoaded(bundle) => {
                    if !bundle.passive_nodes.is_empty() {
                        self.passive_graph = Rc::new(SpatialGraph::build(
                            bundle.passive_nodes,
                            &bundle.passive_edges,
                        ));
                    }
                    if !bundle.atlas_nodes.is_empty() {
                        self.atlas_graph = Rc::new(SpatialGraph::build(
                            bundle.atlas_nodes,
                            &bundle.atlas_edges,
                        ));
                    }
                    // Replace pre-loaded disk reports with server-enriched reports (carrying 0.5.5 crafting_plan!)
                    for rep in bundle.initial_reports {
                        if let Some(pos) = self
                            .reports
                            .iter()
                            .position(|r| r.spec.build_id == rep.spec.build_id)
                        {
                            self.reports[pos] = rep;
                        } else {
                            self.reports.push(rep);
                        }
                    }
                    if self.active_idx >= self.reports.len() && !self.reports.is_empty() {
                        self.active_idx = 0;
                    }
                    self.sync_active_allocations(true);
                    if !self.passive_graph.nodes.is_empty() {
                        self.status_line = format!(
                            "Ready: {} passive nodes, {} Atlas nodes, {} verified builds loaded",
                            self.passive_graph.nodes.len(),
                            self.atlas_graph.nodes.len(),
                            self.reports.len()
                        );
                    }
                }
                RpcEvent::ToolEvent(ev) => {
                    self.status_line = format!(
                        "LLM step {}: {} ({:.0}ms)",
                        ev.step, ev.tool_name, ev.duration_ms
                    );
                    self.tool_trace.push(ev);
                }
                RpcEvent::BuildReady {
                    report,
                    tool_trace,
                    model,
                    used_live_llm,
                    assistant_notes,
                } => {
                    self.is_busy = false;
                    let title = report.spec.title.clone();
                    let drift = report.max_stat_drift_pct;
                    self.reports.insert(0, *report);
                    self.active_idx = 0;
                    if !tool_trace.is_empty() {
                        self.tool_trace = tool_trace;
                    }
                    self.assistant_notes = assistant_notes;
                    self.sync_active_allocations(true);
                    let src = if used_live_llm {
                        format!("live {}", model)
                    } else {
                        "neuro-symbolic solver".into()
                    };
                    self.status_line = format!(
                        "Verified '{}' via {} ({:.4}% PoB2 drift)",
                        title, src, drift
                    );
                }
                RpcEvent::Error(msg) => {
                    self.is_busy = false;
                    self.status_line = format!("Error: {msg}");
                }
            }
        }
        if changed {
            cx.notify();
        }
    }

    fn trigger_generate(&mut self, cx: &mut Context<Self>) {
        if self.is_busy || self.prompt_text.trim().is_empty() {
            return;
        }
        self.is_busy = true;
        self.tool_trace.clear();
        self.status_line = format!(
            "Running LLM tool-calling + headless PoB2 for \"{}\"...",
            self.prompt_text.trim()
        );
        let _ = self.rpc.cmd_tx.send(RpcCommand::GenerateBuild {
            prompt: self.prompt_text.trim().to_string(),
            use_llm: self.use_llm,
        });
        cx.notify();
    }

    fn trigger_save_settings(&mut self, cx: &mut Context<Self>) {
        let _ = self.rpc.cmd_tx.send(RpcCommand::SaveLlmConfig {
            base_url: self.llm_base_url.trim().to_string(),
            model: self.llm_model.trim().to_string(),
            api_key: self.llm_api_key_input.trim().to_string(),
        });
        self.status_line = "Saving LLM provider configuration to OS config...".into();
        cx.notify();
    }

    fn trigger_branch(&mut self, reason_code: &str, cx: &mut Context<Self>) {
        if self.is_busy {
            return;
        }
        let Some(current) = self.reports.get(self.active_idx).cloned() else {
            return;
        };
        self.is_busy = true;
        self.tool_trace.clear();
        self.status_line = format!(
            "Scenario 2 Pareto branching ({reason_code}) from '{}'...",
            current.spec.title
        );
        let _ = self.rpc.cmd_tx.send(RpcCommand::BranchBuild {
            prompt: self.prompt_text.trim().to_string(),
            rejected_report: current,
            reason_code: reason_code.to_string(),
            use_llm: self.use_llm,
        });
        cx.notify();
    }

    fn active_camera_mut(&mut self) -> &mut Camera2D {
        if self.center_tab == CenterTab::AtlasTree {
            &mut self.atlas_camera
        } else {
            &mut self.passive_camera
        }
    }

    fn active_graph(&self) -> &Rc<SpatialGraph> {
        if self.center_tab == CenterTab::AtlasTree {
            &self.atlas_graph
        } else {
            &self.passive_graph
        }
    }

    fn active_text_mut(&mut self) -> Option<&mut String> {
        match self.active_field {
            ActiveField::None => None,
            ActiveField::Prompt => Some(&mut self.prompt_text),
            ActiveField::BaseUrl => Some(&mut self.llm_base_url),
            ActiveField::Model => Some(&mut self.llm_model),
            ActiveField::ApiKey => Some(&mut self.llm_api_key_input),
        }
    }

    fn on_key_down(&mut self, event: &KeyDownEvent, _window: &mut Window, cx: &mut Context<Self>) {
        if self.active_field == ActiveField::None {
            return;
        }
        let key = event.keystroke.key.as_str();
        match key {
            "backspace" => {
                if let Some(buf) = self.active_text_mut() {
                    buf.pop();
                }
                cx.notify();
            }
            "enter" => {
                if self.active_field == ActiveField::Prompt {
                    self.trigger_generate(cx);
                } else {
                    self.trigger_save_settings(cx);
                }
            }
            "escape" => {
                self.active_field = ActiveField::None;
                cx.notify();
            }
            "space" => {
                if let Some(buf) = self.active_text_mut() {
                    buf.push(' ');
                }
                cx.notify();
            }
            _ => {
                if let Some(ch) = &event.keystroke.key_char {
                    if !event.keystroke.modifiers.control && !event.keystroke.modifiers.platform {
                        if let Some(buf) = self.active_text_mut() {
                            buf.push_str(ch);
                        }
                        cx.notify();
                    }
                } else if key.len() == 1
                    && !event.keystroke.modifiers.control
                    && !event.keystroke.modifiers.platform
                {
                    let c = if event.keystroke.modifiers.shift {
                        key.to_ascii_uppercase()
                    } else {
                        key.to_string()
                    };
                    if let Some(buf) = self.active_text_mut() {
                        buf.push_str(&c);
                    }
                    cx.notify();
                }
            }
        }
    }

    fn on_canvas_mouse_down(
        &mut self,
        event: &MouseDownEvent,
        _window: &mut Window,
        cx: &mut Context<Self>,
    ) {
        self.active_field = ActiveField::None;
        let sx: f32 = event.position.x.into();
        let sy: f32 = event.position.y.into();
        self.drag_last = Some((sx, sy));
        self.drag_moved = false;
        cx.notify();
    }

    fn on_canvas_mouse_move(
        &mut self,
        event: &MouseMoveEvent,
        _window: &mut Window,
        cx: &mut Context<Self>,
    ) {
        let sx: f32 = event.position.x.into();
        let sy: f32 = event.position.y.into();

        if event.pressed_button == Some(MouseButton::Left) {
            if let Some((lx, ly)) = self.drag_last {
                let dx = sx - lx;
                let dy = sy - ly;
                if dx.abs() > 1.5 || dy.abs() > 1.5 {
                    self.drag_moved = true;
                }
                let cam = self.active_camera_mut();
                let z = cam.zoom.max(0.002);
                cam.center_x -= dx / z;
                cam.center_y -= dy / z;
                self.drag_last = Some((sx, sy));
                cx.notify();
                return;
            }
        }

        if let Some(bounds) = self.tree_metrics.last_bounds.get() {
            let cam = if self.center_tab == CenterTab::AtlasTree {
                self.atlas_camera
            } else {
                self.passive_camera
            };
            let (wx, wy) = cam.screen_to_world(bounds, sx, sy);
            let hit_r = (14.0 / cam.zoom.max(0.005)).max(35.0);
            let new_hov = self.active_graph().hit_test(wx, wy, hit_r).map(|n| n.id);
            if new_hov != self.hovered_node_id {
                self.hovered_node_id = new_hov;
                cx.notify();
            }
        }
    }

    fn on_canvas_mouse_up(
        &mut self,
        event: &MouseUpEvent,
        _window: &mut Window,
        cx: &mut Context<Self>,
    ) {
        if !self.drag_moved {
            if let Some(bounds) = self.tree_metrics.last_bounds.get() {
                let sx: f32 = event.position.x.into();
                let sy: f32 = event.position.y.into();
                let cam = if self.center_tab == CenterTab::AtlasTree {
                    self.atlas_camera
                } else {
                    self.passive_camera
                };
                let (wx, wy) = cam.screen_to_world(bounds, sx, sy);
                let hit_r = (16.0 / cam.zoom.max(0.005)).max(45.0);
                self.selected_node_id = self.active_graph().hit_test(wx, wy, hit_r).map(|n| n.id);
            }
        }
        self.drag_last = None;
        cx.notify();
    }

    fn on_canvas_scroll(
        &mut self,
        event: &ScrollWheelEvent,
        _window: &mut Window,
        cx: &mut Context<Self>,
    ) {
        let dy: f32 = match event.delta {
            ScrollDelta::Pixels(p) => p.y.into(),
            ScrollDelta::Lines(l) => l.y * 24.0,
        };
        if dy.abs() < 0.01 {
            return;
        }
        let factor = if dy > 0.0 { 1.15 } else { 1.0 / 1.15 };
        let cam = self.active_camera_mut();
        cam.zoom = (cam.zoom * factor).clamp(0.012, 0.85);
        cx.notify();
    }

    fn inspected_node(&self) -> Option<&GraphNode> {
        let nid = self.selected_node_id.or(self.hovered_node_id)?;
        let g = self.active_graph();
        let &idx = g.id_to_idx.get(&nid)?;
        g.nodes.get(idx)
    }

    fn matching_node_ablation(&self, node: &GraphNode) -> Option<&AblationDelta> {
        let rep = self.reports.get(self.active_idx)?;
        let expected_id_a = format!("node:{}", node.id);
        let expected_id_b = format!("asc:{}", node.id);
        rep.conflict_audit.ablations.iter().find(|a| {
            a.target_id == expected_id_a
                || a.target_id == expected_id_b
                || a.target_name == node.name
        })
    }
}

impl Render for Craft2ExileApp {
    fn render(&mut self, _window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let active_report = self.reports.get(self.active_idx).cloned();
        let vis_nodes = self.tree_metrics.last_visible_nodes.get();
        let paint_us = self.tree_metrics.last_paint_us.get();

        let mut root = div()
            .id("craft2exile-root")
            .track_focus(&self.focus_handle)
            .on_key_down(cx.listener(Self::on_key_down))
            .flex()
            .flex_col()
            .size_full()
            .bg(rgb(0x0b0f17))
            .text_color(rgb(0xe2e8f0))
            .text_sm()
            .child(self.render_top_header(active_report.as_ref(), vis_nodes, paint_us, cx));

        if self.show_settings {
            root = root.child(self.render_settings_bar(cx));
        }

        root.child(self.render_critique_strip(cx)).child(
            div()
                .flex()
                .flex_1()
                .overflow_hidden()
                .child(self.render_left_rail(cx))
                .child(self.render_center_stage(active_report.as_ref(), cx))
                .child(self.render_right_inspector(active_report.as_ref(), cx)),
        )
    }
}

impl Craft2ExileApp {
    fn render_top_header(
        &self,
        active_report: Option<&VerifiedBuildReport>,
        vis_nodes: usize,
        paint_us: u64,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let prompt_focused = self.active_field == ActiveField::Prompt;
        let prompt_border = if prompt_focused {
            rgb(0xeab308)
        } else {
            rgb(0x334155)
        };
        let prompt_display = if prompt_focused {
            format!("{}|", self.prompt_text)
        } else {
            self.prompt_text.clone()
        };
        let pob_code = active_report
            .map(|r| r.eval_result.pob_code.clone())
            .unwrap_or_default();

        div()
            .flex()
            .items_center()
            .gap_2()
            .px_3()
            .py_2()
            .bg(rgb(0x111827))
            .border_b_1()
            .border_color(rgb(0x1e293b))
            // Brand + Patch Badge
            .child(
                div()
                    .flex()
                    .items_center()
                    .gap_2()
                    .child(
                        div()
                            .font_weight(gpui::FontWeight::BOLD)
                            .text_color(rgb(0xfacc15))
                            .child("CRAFT2EXILE"),
                    )
                    .child(
                        div()
                            .px_2()
                            .py(px(2.0))
                            .rounded(px(4.0))
                            .bg(rgb(0x1e293b))
                            .text_xs()
                            .whitespace_nowrap()
                            .text_color(rgb(0x94a3b8))
                            .child(format!(
                                "v0.3.0 • PoE2 {} ({})",
                                self.patch_version, self.tree_version
                            )),
                    ),
            )
            // Interactive Prompt Input Box
            .child(
                div()
                    .id("prompt-input-box")
                    .flex_1()
                    .px_3()
                    .py_1()
                    .rounded(px(5.0))
                    .bg(rgb(0x090d14))
                    .border_1()
                    .border_color(prompt_border)
                    .cursor_text()
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(|this, _, window, cx| {
                            this.active_field = ActiveField::Prompt;
                            window.focus(&this.focus_handle);
                            cx.notify();
                        }),
                    )
                    .child(
                        div()
                            .truncate()
                            .text_color(if prompt_focused {
                                rgb(0xf8fafc)
                            } else {
                                rgb(0xcbd5e1)
                            })
                            .child(prompt_display),
                    ),
            )
            // LLM toggle pill
            .child(
                div()
                    .id("btn-llm-toggle")
                    .px_2()
                    .py_1()
                    .rounded(px(5.0))
                    .cursor_pointer()
                    .bg(if self.use_llm {
                        rgb(0x1e3a5f)
                    } else {
                        rgb(0x1f2937)
                    })
                    .border_1()
                    .border_color(if self.use_llm {
                        rgb(0x38bdf8)
                    } else {
                        rgb(0x475569)
                    })
                    .text_xs()
                    .whitespace_nowrap()
                    .text_color(if self.use_llm {
                        rgb(0xbae6fd)
                    } else {
                        rgb(0x94a3b8)
                    })
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(|this, _, _, cx| {
                            this.use_llm = !this.use_llm;
                            cx.notify();
                        }),
                    )
                    .child(if self.use_llm {
                        format!("LLM: {}", short_model_name(&self.llm_model))
                    } else {
                        "Solver Only".to_string()
                    }),
            )
            // Cross-OS Settings toggle button
            .child(
                div()
                    .id("btn-settings")
                    .px_2()
                    .py_1()
                    .rounded(px(5.0))
                    .cursor_pointer()
                    .bg(if self.show_settings {
                        rgb(0x312e81)
                    } else {
                        rgb(0x1e293b)
                    })
                    .border_1()
                    .border_color(if self.show_settings {
                        rgb(0x818cf8)
                    } else {
                        rgb(0x334155)
                    })
                    .text_xs()
                    .whitespace_nowrap()
                    .text_color(rgb(0xe2e8f0))
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(|this, _, _, cx| {
                            this.show_settings = !this.show_settings;
                            if !this.show_settings {
                                this.active_field = ActiveField::None;
                            }
                            cx.notify();
                        }),
                    )
                    .child(if self.llm_configured {
                        "API Key: Set"
                    } else {
                        "API Settings"
                    }),
            )
            // Generate Build button
            .child(
                div()
                    .id("btn-generate")
                    .px_3()
                    .py_1()
                    .rounded(px(5.0))
                    .cursor_pointer()
                    .whitespace_nowrap()
                    .bg(if self.is_busy {
                        rgb(0x475569)
                    } else {
                        rgb(0xca8a04)
                    })
                    .text_color(rgb(0x090d14))
                    .font_weight(gpui::FontWeight::BOLD)
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(|this, _, _, cx| {
                            this.trigger_generate(cx);
                        }),
                    )
                    .child(if self.is_busy {
                        "Solving..."
                    } else {
                        "Generate Build"
                    }),
            )
            // Scenario 1 Copy PoB2 Code button
            .child(
                div()
                    .id("btn-copy-pob")
                    .px_2()
                    .py_1()
                    .rounded(px(5.0))
                    .cursor_pointer()
                    .whitespace_nowrap()
                    .bg(rgb(0x14532d))
                    .border_1()
                    .border_color(rgb(0x22c55e))
                    .text_xs()
                    .text_color(rgb(0xbbf7d0))
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(move |this, _, _, cx| {
                            if !pob_code.is_empty() {
                                cx.write_to_clipboard(ClipboardItem::new_string(pob_code.clone()));
                                this.status_line = format!(
                                    "Copied verified PoB2 code ({} chars) to clipboard",
                                    pob_code.len()
                                );
                                cx.notify();
                            }
                        }),
                    )
                    .child("Copy PoB2 Code"),
            )
            // Live GPU frame telemetry
            .child(
                div()
                    .px_2()
                    .py_1()
                    .rounded(px(4.0))
                    .bg(rgb(0x0f172a))
                    .text_xs()
                    .whitespace_nowrap()
                    .text_color(rgb(0x64748b))
                    .child(format!("GPU {}n • {}us", vis_nodes, paint_us)),
            )
    }

    fn render_settings_bar(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let masked_key = if !self.llm_api_key_input.is_empty() {
            format!(
                "{}{}",
                "*".repeat(self.llm_api_key_input.len().min(20)),
                if self.active_field == ActiveField::ApiKey {
                    "|"
                } else {
                    ""
                }
            )
        } else if self.llm_configured {
            if self.active_field == ActiveField::ApiKey {
                "|".into()
            } else {
                "(saved in OS config - type to replace)".into()
            }
        } else if self.active_field == ActiveField::ApiKey {
            "|".into()
        } else {
            "(paste OpenAI-compatible API key)".into()
        };

        let url_txt = if self.active_field == ActiveField::BaseUrl {
            format!("{}|", self.llm_base_url)
        } else {
            self.llm_base_url.clone()
        };
        let model_txt = if self.active_field == ActiveField::Model {
            format!("{}|", self.llm_model)
        } else {
            self.llm_model.clone()
        };

        div()
            .flex()
            .items_center()
            .gap_2()
            .px_3()
            .py_2()
            .bg(rgb(0x161e31))
            .border_b_1()
            .border_color(rgb(0x4338ca))
            .text_xs()
            .child(
                div()
                    .font_weight(gpui::FontWeight::BOLD)
                    .whitespace_nowrap()
                    .text_color(rgb(0xa5b4fc))
                    .child("LLM Provider (OS Config):"),
            )
            .child(settings_field_box(
                "cfg-base-url",
                "Base URL",
                &url_txt,
                self.active_field == ActiveField::BaseUrl,
                220.0,
                cx.listener(|this, _, window, cx| {
                    this.active_field = ActiveField::BaseUrl;
                    window.focus(&this.focus_handle);
                    cx.notify();
                }),
            ))
            .child(settings_field_box(
                "cfg-model",
                "Model",
                &model_txt,
                self.active_field == ActiveField::Model,
                235.0,
                cx.listener(|this, _, window, cx| {
                    this.active_field = ActiveField::Model;
                    window.focus(&this.focus_handle);
                    cx.notify();
                }),
            ))
            .child(settings_field_box(
                "cfg-api-key",
                "API Key",
                &masked_key,
                self.active_field == ActiveField::ApiKey,
                230.0,
                cx.listener(|this, _, window, cx| {
                    this.active_field = ActiveField::ApiKey;
                    window.focus(&this.focus_handle);
                    cx.notify();
                }),
            ))
            .child(
                div()
                    .id("btn-save-settings")
                    .px_3()
                    .py_1()
                    .rounded(px(4.0))
                    .cursor_pointer()
                    .whitespace_nowrap()
                    .bg(rgb(0x4f46e5))
                    .font_weight(gpui::FontWeight::BOLD)
                    .text_color(rgb(0xffffff))
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(|this, _, _, cx| {
                            this.trigger_save_settings(cx);
                        }),
                    )
                    .child("Save to OS Config"),
            )
            .child(
                div()
                    .truncate()
                    .flex_1()
                    .text_color(rgb(0x94a3b8))
                    .child(if self.config_path.is_empty() {
                        "Stores securely in OS user config".to_string()
                    } else {
                        self.config_path.clone()
                    }),
            )
    }

    fn render_critique_strip(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let buttons = [
            ("too_squishy", "Too Squishy (+EHP)"),
            ("too_expensive_gear", "Too Expensive (Rare Budget)"),
            ("different_skill", "Different Skill"),
            ("different_ascendancy", "Different Ascendancy"),
            ("spirit_tight", "Spirit Tight"),
        ];

        let row = div()
            .flex()
            .items_center()
            .justify_between()
            .px_3()
            .py_1()
            .bg(rgb(0x0f172a))
            .border_b_1()
            .border_color(rgb(0x1e293b));

        let mut left = div().flex().items_center().gap_2().child(
            div()
                .text_xs()
                .whitespace_nowrap()
                .text_color(rgb(0x94a3b8))
                .child("Scenario 2 Pareto Branch:"),
        );

        for (code, label) in buttons {
            let code_owned = code.to_string();
            left = left.child(
                div()
                    .id(SharedString::from(format!("critique-{code}")))
                    .px_2()
                    .py(px(2.0))
                    .rounded(px(4.0))
                    .cursor_pointer()
                    .whitespace_nowrap()
                    .bg(rgb(0x1e293b))
                    .border_1()
                    .border_color(rgb(0x334155))
                    .text_xs()
                    .text_color(rgb(0xe2e8f0))
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(move |this, _, _, cx| {
                            this.trigger_branch(&code_owned, cx);
                        }),
                    )
                    .child(label),
            );
        }

        row.child(left).child(
            div()
                .truncate()
                .max_w(px(430.0))
                .text_xs()
                .text_color(if self.is_busy {
                    rgb(0xfacc15)
                } else {
                    rgb(0x38bdf8)
                })
                .child(self.status_line.clone()),
        )
    }

    fn render_left_rail(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let mut build_list = div().flex().flex_col().gap_1();
        for (idx, rep) in self.reports.iter().take(10).enumerate() {
            let selected = idx == self.active_idx;
            let e = &rep.eval_result;
            build_list = build_list.child(
                div()
                    .id(SharedString::from(format!("build-card-{idx}")))
                    .flex()
                    .flex_col()
                    .gap(px(2.0))
                    .p_2()
                    .rounded(px(5.0))
                    .cursor_pointer()
                    .bg(if selected {
                        rgb(0x1e293b)
                    } else {
                        rgb(0x111827)
                    })
                    .border_1()
                    .border_color(if selected {
                        rgb(0xeab308)
                    } else {
                        rgb(0x1f2937)
                    })
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(move |this, _, _, cx| {
                            this.active_idx = idx;
                            this.selected_node_id = None;
                            this.sync_active_allocations(true);
                            cx.notify();
                        }),
                    )
                    .child(
                        div()
                            .truncate()
                            .font_weight(gpui::FontWeight::SEMIBOLD)
                            .text_xs()
                            .text_color(if selected {
                                rgb(0xfef08a)
                            } else {
                                rgb(0xf1f5f9)
                            })
                            .child(rep.spec.title.clone()),
                    )
                    .child(
                        div()
                            .flex()
                            .justify_between()
                            .text_xs()
                            .text_color(rgb(0x94a3b8))
                            .child(format!("DPS {:.0}", e.combined_dps))
                            .child(format!("EHP {:.0}", e.total_ehp))
                            .child(
                                div()
                                    .text_color(if rep.passed_verification {
                                        rgb(0x4ade80)
                                    } else {
                                        rgb(0xf87171)
                                    })
                                    .child(format!("{:.2}% drift", rep.max_stat_drift_pct)),
                            ),
                    ),
            );
        }

        let mut trace_list = div().flex().flex_col().gap_1();
        if self.tool_trace.is_empty() {
            trace_list = trace_list.child(
                div()
                    .text_xs()
                    .line_height(gpui::relative(1.32))
                    .text_color(rgb(0x64748b))
                    .child("Click Generate Build or any Scenario 2 branch button to stream canonical-ID LLM tool calls."),
            );
        } else {
            for ev in self.tool_trace.iter().rev().take(6) {
                trace_list = trace_list.child(
                    div()
                        .flex()
                        .flex_col()
                        .p(px(6.0))
                        .rounded(px(4.0))
                        .bg(rgb(0x090d14))
                        .border_1()
                        .border_color(if ev.ok {
                            rgb(0x1e3a5f)
                        } else {
                            rgb(0x7f1d1d)
                        })
                        .child(
                            div()
                                .flex()
                                .justify_between()
                                .text_xs()
                                .child(
                                    div()
                                        .font_weight(gpui::FontWeight::SEMIBOLD)
                                        .text_color(rgb(0x38bdf8))
                                        .child(format!("#{} {}", ev.step, ev.tool_name)),
                                )
                                .child(
                                    div()
                                        .text_color(rgb(0x64748b))
                                        .child(format!("{:.0}ms", ev.duration_ms)),
                                ),
                        )
                        .child(
                            div()
                                .truncate()
                                .text_xs()
                                .text_color(rgb(0x94a3b8))
                                .child(ev.result_summary.clone()),
                        ),
                );
            }
        }

        div()
            .w(px(270.0))
            .flex()
            .flex_col()
            .justify_between()
            .p_2()
            .gap_2()
            .bg(rgb(0x0e1420))
            .border_r_1()
            .border_color(rgb(0x1e293b))
            .overflow_hidden()
            .child(
                div()
                    .flex()
                    .flex_col()
                    .gap_1()
                    .child(section_header(&format!(
                        "VERIFIED BUILDS ({})",
                        self.reports.len()
                    )))
                    .child(build_list),
            )
            .child(
                div()
                    .flex()
                    .flex_col()
                    .gap_1()
                    .pt_2()
                    .border_t_1()
                    .border_color(rgb(0x1e293b))
                    .child(section_header(&format!(
                        "LLM TOOL TRACE ({})",
                        self.tool_trace.len()
                    )))
                    .child(trace_list),
            )
    }

    fn render_center_stage(
        &self,
        active_report: Option<&VerifiedBuildReport>,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let passive_count = self.passive_graph.nodes.len();
        let atlas_count = self.atlas_graph.nodes.len();
        let ablation_count = active_report
            .map(|r| r.conflict_audit.ablations.len())
            .unwrap_or(0);
        let rare_count = active_report
            .map(|r| r.spec.items.iter().filter(|i| i.rarity == "RARE").count())
            .unwrap_or(0);

        let right_hint = match self.center_tab {
            CenterTab::PassiveTree | CenterTab::AtlasTree => div()
                .flex()
                .items_center()
                .gap_1()
                .child(legend_dot(0xeab308, "Main"))
                .child(legend_dot(0xf97316, "Asc"))
                .child(legend_dot(0x38bdf8, "WS1"))
                .child(legend_dot(0xc084fc, "WS2"))
                .child(
                    div()
                        .id("zoom-in")
                        .ml_2()
                        .px_2()
                        .py(px(2.0))
                        .rounded(px(4.0))
                        .cursor_pointer()
                        .bg(rgb(0x1e293b))
                        .text_xs()
                        .on_mouse_down(
                            MouseButton::Left,
                            cx.listener(|this, _, _, cx| {
                                let c = this.active_camera_mut();
                                c.zoom = (c.zoom * 1.25).clamp(0.012, 0.85);
                                cx.notify();
                            }),
                        )
                        .child("+"),
                )
                .child(
                    div()
                        .id("zoom-out")
                        .px_2()
                        .py(px(2.0))
                        .rounded(px(4.0))
                        .cursor_pointer()
                        .bg(rgb(0x1e293b))
                        .text_xs()
                        .on_mouse_down(
                            MouseButton::Left,
                            cx.listener(|this, _, _, cx| {
                                let c = this.active_camera_mut();
                                c.zoom = (c.zoom / 1.25).clamp(0.012, 0.85);
                                cx.notify();
                            }),
                        )
                        .child("-"),
                )
                .child(
                    div()
                        .id("zoom-fit")
                        .px_2()
                        .py(px(2.0))
                        .rounded(px(4.0))
                        .cursor_pointer()
                        .bg(rgb(0x1e293b))
                        .text_xs()
                        .on_mouse_down(
                            MouseButton::Left,
                            cx.listener(|this, _, _, cx| {
                                this.sync_active_allocations(true);
                                cx.notify();
                            }),
                        )
                        .child("Fit"),
                ),
            CenterTab::GearCrafting => div()
                .text_xs()
                .whitespace_nowrap()
                .text_color(rgb(0x4ade80))
                .child("Exact conditional mod-pool weights (PoE2 0.5.5 • 0 LLM numbers)"),
            CenterTab::Ablations => div()
                .text_xs()
                .whitespace_nowrap()
                .text_color(rgb(0x94a3b8))
                .child("Single-slot marginal impact in headless PoB2"),
        };

        let toolbar = div()
            .flex()
            .items_center()
            .justify_between()
            .px_3()
            .py(px(6.0))
            .bg(rgb(0x111827))
            .border_b_1()
            .border_color(rgb(0x1e293b))
            .child(
                div()
                    .flex()
                    .items_center()
                    .gap_1()
                    .child(tab_button(
                        "tab-passive",
                        &format!("Passive Tree ({passive_count})"),
                        self.center_tab == CenterTab::PassiveTree,
                        cx.listener(|this, _, _, cx| {
                            this.center_tab = CenterTab::PassiveTree;
                            this.selected_node_id = None;
                            cx.notify();
                        }),
                    ))
                    .child(tab_button(
                        "tab-gear-crafting",
                        &format!("Gear & 0.5.5 Crafting ({rare_count} Rares)"),
                        self.center_tab == CenterTab::GearCrafting,
                        cx.listener(|this, _, _, cx| {
                            this.center_tab = CenterTab::GearCrafting;
                            this.inspector_tab = InspectorTab::Equipment;
                            cx.notify();
                        }),
                    ))
                    .child(tab_button(
                        "tab-ablations",
                        &format!("Ablations ({ablation_count})"),
                        self.center_tab == CenterTab::Ablations,
                        cx.listener(|this, _, _, cx| {
                            this.center_tab = CenterTab::Ablations;
                            cx.notify();
                        }),
                    ))
                    .child(tab_button(
                        "tab-atlas",
                        &format!("Atlas ({atlas_count})"),
                        self.center_tab == CenterTab::AtlasTree,
                        cx.listener(|this, _, _, cx| {
                            this.center_tab = CenterTab::AtlasTree;
                            this.selected_node_id = None;
                            cx.notify();
                        }),
                    )),
            )
            .child(right_hint);

        let body = match self.center_tab {
            CenterTab::PassiveTree | CenterTab::AtlasTree => {
                self.render_tree_stage(active_report, cx).into_any_element()
            }
            CenterTab::GearCrafting => self
                .render_gear_crafting_stage(active_report, cx)
                .into_any_element(),
            CenterTab::Ablations => self
                .render_ablation_waterfall(active_report, cx)
                .into_any_element(),
        };

        div()
            .flex()
            .flex_col()
            .flex_1()
            .overflow_hidden()
            .child(toolbar)
            .child(body)
    }

    fn render_gear_crafting_stage(
        &self,
        active_report: Option<&VerifiedBuildReport>,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let Some(rep) = active_report else {
            return div()
                .flex_1()
                .p_4()
                .bg(rgb(0x090d14))
                .text_color(rgb(0x94a3b8))
                .child("Loading equipped items and deterministic Patch 0.5.5 crafting solver...");
        };

        if rep.spec.items.is_empty() {
            return div()
                .flex_1()
                .p_4()
                .bg(rgb(0x090d14))
                .text_color(rgb(0x94a3b8))
                .child("No equipment items present in active build.");
        }

        let safe_idx = self.selected_item_idx.min(rep.spec.items.len() - 1);
        let selected_item: &ItemSpec = &rep.spec.items[safe_idx];

        // Top horizontal slot strip
        let mut slot_strip = div().flex().flex_wrap().items_center().gap_1().mb_2();
        for (idx, item) in rep.spec.items.iter().enumerate() {
            let active = idx == safe_idx;
            let is_uniq = item.rarity == "UNIQUE";
            slot_strip = slot_strip.child(
                div()
                    .id(SharedString::from(format!("gear-slot-pill-{idx}")))
                    .px_2()
                    .py(px(3.0))
                    .rounded(px(4.0))
                    .cursor_pointer()
                    .whitespace_nowrap()
                    .bg(if active {
                        if is_uniq {
                            rgb(0x431407)
                        } else {
                            rgb(0x1e3a5f)
                        }
                    } else {
                        rgb(0x111827)
                    })
                    .border_1()
                    .border_color(if active {
                        if is_uniq {
                            rgb(0xf97316)
                        } else {
                            rgb(0xeab308)
                        }
                    } else {
                        rgb(0x1e293b)
                    })
                    .text_xs()
                    .text_color(if active {
                        if is_uniq {
                            rgb(0xffedd5)
                        } else {
                            rgb(0xfef08a)
                        }
                    } else if is_uniq {
                        rgb(0xfdba74)
                    } else {
                        rgb(0xcbd5e1)
                    })
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(move |this, _, _, cx| {
                            this.selected_item_idx = idx;
                            cx.notify();
                        }),
                    )
                    .child(format!(
                        "{} ({})",
                        item.slot,
                        if is_uniq { "Unique" } else { "Rare" }
                    )),
            );
        }

        // Left sub-column: Selected Item Card + Affixes + Patch 0.5.5 Rules + Finishes
        let is_uniq = selected_item.rarity == "UNIQUE";
        let mut affix_col = div().flex().flex_col().gap_1();
        if is_uniq {
            affix_col = affix_col.child(
                div()
                    .p_2()
                    .rounded(px(4.0))
                    .bg(rgb(0x27150f))
                    .border_1()
                    .border_color(rgb(0x9a3412))
                    .text_xs()
                    .line_height(gpui::relative(1.32))
                    .text_color(rgb(0xffedd5))
                    .child("Canonical PoE 2 Unique item (fixed modifier pool; cannot be currency-crafted with Essences or Exalts, only socketed with Artificer's Orbs + Runes/Soul Cores or instilled on Amulets)."),
            );
        } else {
            affix_col = affix_col.child(section_header(&format!(
                "PREFIXES ({}/3) & SUFFIXES ({}/3)",
                selected_item.prefixes.len(),
                selected_item.suffixes.len()
            )));
            for m in &selected_item.prefixes {
                affix_col = affix_col.child(affix_chip(
                    "P",
                    &m.mod_id,
                    m.rendered_text.as_deref().unwrap_or(&m.mod_id),
                    0x38bdf8,
                ));
            }
            for m in &selected_item.suffixes {
                affix_col = affix_col.child(affix_chip(
                    "S",
                    &m.mod_id,
                    m.rendered_text.as_deref().unwrap_or(&m.mod_id),
                    0xfacc15,
                ));
            }
        }

        // Patch 0.5.5 Guardrails & Endgame Finishes card on left column
        let mut rules_box = div()
            .flex()
            .flex_col()
            .gap_1()
            .p_2()
            .rounded(px(5.0))
            .bg(rgb(0x111827))
            .border_1()
            .border_color(rgb(0x1e293b));

        if let Some(plan) = &selected_item.crafting_plan {
            rules_box = rules_box
                .child(section_header("POE 2 PATCH 0.5.5 GUARDRAILS"))
                .child(
                    div()
                        .flex()
                        .justify_between()
                        .text_xs()
                        .child(div().text_color(rgb(0x94a3b8)).child("Crafted Mod Slot Cap:"))
                        .child(
                            div()
                                .font_weight(gpui::FontWeight::SEMIBOLD)
                                .text_color(if plan.crafted_slot_used {
                                    rgb(0xfacc15)
                                } else {
                                    rgb(0x4ade80)
                                })
                                .child(if plan.crafted_slot_used {
                                    "1/1 Spent (Essence/Alloy)"
                                } else {
                                    "0/1 Open"
                                }),
                        ),
                );
            if let Some(min_lvl) = plan.whittling_lowest_req_level {
                rules_box = rules_box.child(
                    div()
                        .flex()
                        .justify_between()
                        .text_xs()
                        .child(div().text_color(rgb(0x94a3b8)).child("Whittling Target Floor:"))
                        .child(
                            div()
                                .font_weight(gpui::FontWeight::SEMIBOLD)
                                .text_color(rgb(0x38bdf8))
                                .child(format!("min(req_level) = {min_lvl}")),
                        ),
                );
            }
            if let Some(warn) = &plan.whittling_warning {
                if !warn.is_empty() {
                    rules_box = rules_box.child(
                        div()
                            .p(px(5.0))
                            .rounded(px(4.0))
                            .bg(rgb(0x271a0c))
                            .border_1()
                            .border_color(rgb(0xc2410c))
                            .text_xs()
                            .line_height(gpui::relative(1.32))
                            .text_color(rgb(0xfdba74))
                            .child(warn.clone()),
                    );
                }
            }
            if !plan.recommended_runes.is_empty()
                || plan.verisium_option.is_some()
                || plan.emotion_instill_option.is_some()
            {
                rules_box = rules_box.child(div().mt_1().child(section_header("FINISHING LAYERS")));
                if !plan.recommended_runes.is_empty() {
                    rules_box = rules_box.child(
                        div()
                            .text_xs()
                            .line_height(gpui::relative(1.3))
                            .text_color(rgb(0x86efac))
                            .child(format!(
                                "Socketable Runes/Cores: {}",
                                plan.recommended_runes.join(", ")
                            )),
                    );
                }
                if let Some(ver) = &plan.verisium_option {
                    rules_box = rules_box.child(
                        div()
                            .text_xs()
                            .line_height(gpui::relative(1.3))
                            .text_color(rgb(0xc4b5fd))
                            .child(format!("Verisium Anvil: {ver}")),
                    );
                }
                if let Some(emo) = &plan.emotion_instill_option {
                    rules_box = rules_box.child(
                        div()
                            .text_xs()
                            .line_height(gpui::relative(1.3))
                            .text_color(rgb(0xf9a8d4))
                            .child(format!("Distilled Emotion: {emo}")),
                    );
                }
            }
        }

        let left_item_panel = div()
            .w(px(268.0))
            .flex()
            .flex_col()
            .gap_2()
            .child(
                div()
                    .flex()
                    .flex_col()
                    .gap(px(2.0))
                    .p_2()
                    .rounded(px(5.0))
                    .bg(rgb(0x111827))
                    .border_1()
                    .border_color(if is_uniq {
                        rgb(0x9a3412)
                    } else {
                        rgb(0xeab308)
                    })
                    .child(
                        div()
                            .font_weight(gpui::FontWeight::BOLD)
                            .text_color(if is_uniq {
                                rgb(0xfb923c)
                            } else {
                                rgb(0xfef08a)
                            })
                            .child(format!("{}: {}", selected_item.slot, selected_item.name)),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(rgb(0x94a3b8))
                            .child(format!(
                                "Base: {} • ilvl {} • Q{}%",
                                selected_item.base_name,
                                selected_item.item_level,
                                selected_item.quality
                            )),
                    ),
            )
            .child(affix_col)
            .child(rules_box);

        // Right sub-column: Deterministic Step-by-Step Probability Table + Total Currency Bill
        let right_steps_panel = if let Some(plan) = &selected_item.crafting_plan {
            let header_row = div()
                .flex()
                .items_center()
                .gap_3()
                .px_2()
                .py_1()
                .rounded(px(4.0))
                .bg(rgb(0x161f30))
                .text_xs()
                .font_weight(gpui::FontWeight::BOLD)
                .text_color(rgb(0x94a3b8))
                .child(div().w(px(112.0)).flex_shrink_0().whitespace_nowrap().child("STEP / PHASE"))
                .child(div().flex_1().min_w(px(0.0)).truncate().child("CURRENCY + OMEN & TARGET AFFIX"))
                .child(div().w(px(68.0)).flex_shrink_0().whitespace_nowrap().child("WEIGHT"))
                .child(div().w(px(68.0)).flex_shrink_0().whitespace_nowrap().child("HIT PROB"))
                .child(div().w(px(102.0)).flex_shrink_0().whitespace_nowrap().child("E[TRIES] / P90"));

            let mut step_rows = div().flex().flex_col().gap_1();
            for st in &plan.steps {
                step_rows = step_rows.child(render_crafting_step_row(st));
            }

            // Total P90 Currency Budget footer
            let mut budget_items: Vec<(&String, &i64)> =
                plan.total_currency_budget.iter().collect();
            budget_items.sort_by(|a, b| b.1.cmp(a.1).then_with(|| a.0.cmp(b.0)));

            let mut budget_pills = div().flex().flex_wrap().items_center().gap_1();
            budget_pills = budget_pills.child(
                div()
                    .text_xs()
                    .font_weight(gpui::FontWeight::BOLD)
                    .whitespace_nowrap()
                    .text_color(rgb(0xfef08a))
                    .mr_1()
                    .child("90%-Conf Currency Bill:"),
            );
            for (curr_name, qty) in budget_items.into_iter().take(8) {
                budget_pills = budget_pills.child(
                    div()
                        .px_2()
                        .py(px(2.0))
                        .rounded(px(4.0))
                        .bg(rgb(0x1e293b))
                        .border_1()
                        .border_color(rgb(0x334155))
                        .text_xs()
                        .whitespace_nowrap()
                        .text_color(rgb(0xe2e8f0))
                        .child(format!("{qty}x {curr_name}")),
                );
            }

            div()
                .flex()
                .flex_col()
                .flex_1()
                .gap_2()
                .overflow_hidden()
                .child(header_row)
                .child(step_rows)
                .child(
                    div()
                        .mt_auto()
                        .p_2()
                        .rounded(px(5.0))
                        .bg(rgb(0x111827))
                        .border_1()
                        .border_color(rgb(0x334155))
                        .child(budget_pills),
                )
        } else {
            div()
                .flex()
                .flex_col()
                .flex_1()
                .p_3()
                .rounded(px(6.0))
                .bg(rgb(0x111827))
                .border_1()
                .border_color(rgb(0x1e293b))
                .text_xs()
                .line_height(gpui::relative(1.4))
                .text_color(rgb(0x94a3b8))
                .child(if is_uniq {
                    "Select any equipped Rare slot above to inspect its step-by-step PoE 2 Patch 0.5.5 Essence, Ritual Omen, Exalt, Whittling Chaos, Fracturing, and Rune crafting probabilities."
                } else {
                    "Computing deterministic PoE 2 Patch 0.5.5 mod-pool weights from SQLite..."
                })
        };

        div()
            .flex()
            .flex_col()
            .flex_1()
            .p_3()
            .bg(rgb(0x090d14))
            .overflow_hidden()
            .child(slot_strip)
            .child(
                div()
                    .flex()
                    .flex_1()
                    .gap_3()
                    .overflow_hidden()
                    .child(left_item_panel)
                    .child(right_steps_panel),
            )
    }

    fn render_tree_stage(
        &self,
        active_report: Option<&VerifiedBuildReport>,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let is_atlas = self.center_tab == CenterTab::AtlasTree;
        let paint_input = if is_atlas {
            TreePaintInput {
                graph: self.atlas_graph.clone(),
                camera: self.atlas_camera,
                main_allocated: self.atlas_allocated.clone(),
                asc_allocated: Rc::new(HashSet::new()),
                ws1_allocated: Rc::new(HashSet::new()),
                ws2_allocated: Rc::new(HashSet::new()),
                selected_node_id: self.selected_node_id,
                hovered_node_id: self.hovered_node_id,
                metrics: self.tree_metrics.clone(),
                is_atlas: true,
            }
        } else {
            TreePaintInput {
                graph: self.passive_graph.clone(),
                camera: self.passive_camera,
                main_allocated: self.main_allocated.clone(),
                asc_allocated: self.asc_allocated.clone(),
                ws1_allocated: self.ws1_allocated.clone(),
                ws2_allocated: self.ws2_allocated.clone(),
                selected_node_id: self.selected_node_id,
                hovered_node_id: self.hovered_node_id,
                metrics: self.tree_metrics.clone(),
                is_atlas: false,
            }
        };

        let summary_overlay = if let Some(rep) = active_report {
            if is_atlas {
                div()
                    .flex()
                    .flex_col()
                    .gap_1()
                    .p_2()
                    .rounded(px(6.0))
                    .bg(rgba(0x0f172aee))
                    .border_1()
                    .border_color(rgb(0x334155))
                    .max_w(px(560.0))
                    .child(
                        div()
                            .whitespace_nowrap()
                            .truncate()
                            .font_weight(gpui::FontWeight::BOLD)
                            .text_xs()
                            .text_color(rgb(0x38bdf8))
                            .child(format!(
                                "Atlas Strategy: {} (Isolated)",
                                rep.spec.atlas_profile.strategy_name
                            )),
                    )
                    .child(
                        div()
                            .text_xs()
                            .line_height(gpui::relative(1.35))
                            .text_color(rgb(0xcbd5e1))
                            .child(rep.spec.atlas_profile.rationale.clone()),
                    )
            } else {
                let p = &rep.spec.passives;
                div()
                    .flex()
                    .items_center()
                    .gap_3()
                    .px_3()
                    .py(px(5.0))
                    .rounded(px(6.0))
                    .bg(rgba(0x0f172aee))
                    .border_1()
                    .border_color(rgb(0x334155))
                    .text_xs()
                    .child(
                        div()
                            .font_weight(gpui::FontWeight::BOLD)
                            .text_color(rgb(0xfef08a))
                            .child(format!("{} / {}", p.class_name, p.ascendancy_name)),
                    )
                    .child(
                        div()
                            .text_color(rgb(0xe2e8f0))
                            .child(format!("Main: {} pts", p.node_ids.len())),
                    )
                    .child(
                        div()
                            .text_color(rgb(0xf97316))
                            .child(format!("Asc: {}/8 pts", p.ascendancy_node_ids.len())),
                    )
                    .child(div().text_color(rgb(0x38bdf8)).child(format!(
                        "WS1/WS2: {}/{}",
                        p.weapon_set_1_node_ids.len(),
                        p.weapon_set_2_node_ids.len()
                    )))
            }
        } else {
            div()
        };

        let node_card = if let Some(node) = self.inspected_node() {
            let ab_line = self.matching_node_ablation(node).map(|ab| {
                format!(
                    "PoB2 Ablation: {:+.1}% DPS | {:+.1}% EHP",
                    ab.dps_delta_pct, ab.ehp_delta_pct
                )
            });
            let mut card = div()
                .flex()
                .flex_col()
                .gap(px(2.0))
                .p_2()
                .rounded(px(6.0))
                .bg(rgba(0x0f172af2))
                .border_1()
                .border_color(rgb(0xeab308))
                .max_w(px(380.0))
                .child(
                    div()
                        .font_weight(gpui::FontWeight::BOLD)
                        .text_xs()
                        .text_color(rgb(0xfef08a))
                        .child(format!("{} (#{} • {})", node.name, node.id, node.node_type)),
                );
            for st in node.stats.iter().take(4) {
                card = card.child(div().text_xs().text_color(rgb(0xcbd5e1)).child(st.clone()));
            }
            if let Some(ab) = ab_line {
                card = card.child(
                    div()
                        .text_xs()
                        .font_weight(gpui::FontWeight::SEMIBOLD)
                        .text_color(rgb(0x4ade80))
                        .child(ab),
                );
            }
            card
        } else {
            div()
                .px_2()
                .py_1()
                .rounded(px(4.0))
                .bg(rgba(0x0f172acc))
                .text_xs()
                .text_color(rgb(0x64748b))
                .child(
                    "Drag to pan • Scroll or +/- to zoom • Hover or click any node to inspect stats",
                )
        };

        div()
            .id("skill-tree-stage")
            .relative()
            .flex_1()
            .overflow_hidden()
            .on_mouse_down(MouseButton::Left, cx.listener(Self::on_canvas_mouse_down))
            .on_mouse_move(cx.listener(Self::on_canvas_mouse_move))
            .on_mouse_up(MouseButton::Left, cx.listener(Self::on_canvas_mouse_up))
            .on_scroll_wheel(cx.listener(Self::on_canvas_scroll))
            .child(render_skill_tree_canvas(paint_input))
            .child(div().absolute().top_2().left_2().child(summary_overlay))
            .child(div().absolute().bottom_2().left_2().child(node_card))
    }

    fn render_ablation_waterfall(
        &self,
        active_report: Option<&VerifiedBuildReport>,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let filters = [
            (AblationFilter::All, "All Slots"),
            (AblationFilter::Supports, "Support Gems"),
            (AblationFilter::Items, "Equipment Slots"),
            (AblationFilter::Ascendancy, "Ascendancy"),
            (AblationFilter::Passives, "Passive Notables"),
        ];

        let mut filter_bar = div().flex().items_center().gap_2().mb_2();
        for (flt, label) in filters {
            let active = self.ablation_filter == flt;
            filter_bar = filter_bar.child(
                div()
                    .id(SharedString::from(format!("ab-flt-{label}")))
                    .px_2()
                    .py(px(3.0))
                    .rounded(px(4.0))
                    .cursor_pointer()
                    .bg(if active {
                        rgb(0x1e3a5f)
                    } else {
                        rgb(0x111827)
                    })
                    .border_1()
                    .border_color(if active {
                        rgb(0x38bdf8)
                    } else {
                        rgb(0x1f2937)
                    })
                    .text_xs()
                    .text_color(if active {
                        rgb(0xe0f2fe)
                    } else {
                        rgb(0x94a3b8)
                    })
                    .on_mouse_down(
                        MouseButton::Left,
                        cx.listener(move |this, _, _, cx| {
                            this.ablation_filter = flt;
                            cx.notify();
                        }),
                    )
                    .child(label),
            );
        }

        let mut rows = div().flex().flex_col().gap_1();
        if let Some(rep) = active_report {
            let mut filtered: Vec<&AblationDelta> = rep
                .conflict_audit
                .ablations
                .iter()
                .filter(|a| match self.ablation_filter {
                    AblationFilter::All => true,
                    AblationFilter::Supports => a.target_type == "support_gem",
                    AblationFilter::Items => a.target_type == "item_slot",
                    AblationFilter::Ascendancy => a.target_type == "ascendancy_node",
                    AblationFilter::Passives => a.target_type == "passive_node",
                })
                .collect();

            filtered.sort_by(|a, b| {
                let impact_a = a.dps_delta_pct.abs().max(a.ehp_delta_pct.abs());
                let impact_b = b.dps_delta_pct.abs().max(b.ehp_delta_pct.abs());
                impact_b
                    .partial_cmp(&impact_a)
                    .unwrap_or(std::cmp::Ordering::Equal)
            });

            for ab in filtered.into_iter().take(16) {
                let dps_mag = (ab.dps_delta_pct.abs() as f32).clamp(0.0, 100.0);
                let ehp_mag = (ab.ehp_delta_pct.abs() as f32).clamp(0.0, 100.0);
                let is_dead = dps_mag < 0.5 && ehp_mag < 0.5;

                let dps_w = (dps_mag * 1.65).max(if dps_mag > 0.1 { 3.0 } else { 0.0 });
                let ehp_w = (ehp_mag * 1.65).max(if ehp_mag > 0.1 { 3.0 } else { 0.0 });

                rows = rows.child(
                    div()
                        .flex()
                        .items_center()
                        .gap_2()
                        .px_2()
                        .py(px(5.0))
                        .rounded(px(4.0))
                        .bg(if is_dead {
                            rgb(0x271a0c)
                        } else {
                            rgb(0x111827)
                        })
                        .border_1()
                        .border_color(if is_dead {
                            rgb(0x9a3412)
                        } else {
                            rgb(0x1e293b)
                        })
                        .child(
                            div()
                                .w(px(78.0))
                                .text_xs()
                                .text_color(rgb(0x64748b))
                                .child(short_target_type(&ab.target_type)),
                        )
                        .child(
                            div()
                                .w(px(195.0))
                                .truncate()
                                .text_xs()
                                .font_weight(gpui::FontWeight::MEDIUM)
                                .text_color(if is_dead {
                                    rgb(0xfdba74)
                                } else {
                                    rgb(0xf1f5f9)
                                })
                                .child(ab.target_name.clone()),
                        )
                        .child(
                            div()
                                .flex()
                                .items_center()
                                .gap_2()
                                .w(px(248.0))
                                .child(
                                    div()
                                        .w(px(86.0))
                                        .whitespace_nowrap()
                                        .text_xs()
                                        .text_color(if ab.dps_delta_pct <= -1.0 {
                                            rgb(0xfacc15)
                                        } else {
                                            rgb(0x94a3b8)
                                        })
                                        .child(format!("{:+.1}% DPS", ab.dps_delta_pct)),
                                )
                                .child(
                                    div()
                                        .h(px(8.0))
                                        .w(px(dps_w))
                                        .rounded(px(2.0))
                                        .bg(if ab.dps_delta_pct <= 0.0 {
                                            rgb(0xeab308)
                                        } else {
                                            rgb(0xef4444)
                                        }),
                                ),
                        )
                        .child(
                            div()
                                .flex()
                                .items_center()
                                .gap_2()
                                .flex_1()
                                .child(
                                    div()
                                        .w(px(86.0))
                                        .whitespace_nowrap()
                                        .text_xs()
                                        .text_color(if ab.ehp_delta_pct <= -1.0 {
                                            rgb(0x38bdf8)
                                        } else {
                                            rgb(0x94a3b8)
                                        })
                                        .child(format!("{:+.1}% EHP", ab.ehp_delta_pct)),
                                )
                                .child(
                                    div()
                                        .h(px(8.0))
                                        .w(px(ehp_w))
                                        .rounded(px(2.0))
                                        .bg(rgb(0x38bdf8)),
                                )
                                .child(if is_dead {
                                    div()
                                        .text_xs()
                                        .whitespace_nowrap()
                                        .text_color(rgb(0xfb923c))
                                        .child("DEAD SLOT")
                                } else {
                                    div()
                                }),
                        ),
                );
            }
        }

        div()
            .flex()
            .flex_col()
            .flex_1()
            .p_3()
            .bg(rgb(0x090d14))
            .overflow_hidden()
            .child(filter_bar)
            .child(rows)
    }

    fn render_right_inspector(
        &self,
        active_report: Option<&VerifiedBuildReport>,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let Some(rep) = active_report else {
            return div()
                .w(px(336.0))
                .p_3()
                .bg(rgb(0x0e1420))
                .border_l_1()
                .border_color(rgb(0x1e293b))
                .child("Loading verified PoE 2 build report...");
        };

        let e = &rep.eval_result;

        let stats_grid = div()
            .flex()
            .flex_col()
            .gap_1()
            .p_2()
            .rounded(px(6.0))
            .bg(rgb(0x111827))
            .border_1()
            .border_color(rgb(0x1e293b))
            .child(
                div()
                    .flex()
                    .justify_between()
                    .child(stat_tile(
                        "Combined DPS",
                        &format!("{:.1}", e.combined_dps),
                        0xfacc15,
                    ))
                    .child(stat_tile(
                        "Total EHP",
                        &format!("{:.0}", e.total_ehp),
                        0x38bdf8,
                    ))
                    .child(stat_tile(
                        "Spirit Free",
                        &format!("{:.0}/{:.0}", e.spirit_unreserved, e.spirit_total),
                        0x4ade80,
                    )),
            )
            .child(
                div()
                    .flex()
                    .justify_between()
                    .child(stat_tile(
                        "Life / ES",
                        &format!("{:.0} / {:.0}", e.life, e.energy_shield),
                        0xf87171,
                    ))
                    .child(stat_tile(
                        "Armour / Eva",
                        &format!("{:.0} / {:.0}", e.armour, e.evasion),
                        0xcbd5e1,
                    ))
                    .child(stat_tile(
                        "Crit / Speed",
                        &format!("{:.1}% @ {:.2}/s", e.crit_chance, e.speed),
                        0xc084fc,
                    )),
            )
            .child(
                div()
                    .pt_1()
                    .border_t_1()
                    .border_color(rgb(0x1e293b))
                    .flex()
                    .justify_between()
                    .text_xs()
                    .child(res_pill("Fire", e.fire_res, 0xf87171))
                    .child(res_pill("Cold", e.cold_res, 0x38bdf8))
                    .child(res_pill("Light", e.lightning_res, 0xfacc15))
                    .child(res_pill("Chaos", e.chaos_res, 0xc084fc)),
            )
            .child(
                div()
                    .flex()
                    .justify_between()
                    .text_xs()
                    .text_color(rgb(0x94a3b8))
                    .child(format!("STR {:.0}/{:.0}", e.str_total, e.str_req))
                    .child(format!("DEX {:.0}/{:.0}", e.dex_total, e.dex_req))
                    .child(format!("INT {:.0}/{:.0}", e.int_total, e.int_req)),
            );

        let subtabs = div()
            .flex()
            .gap_1()
            .child(tab_button(
                "insp-conflicts",
                "Conflicts",
                self.inspector_tab == InspectorTab::Conflicts,
                cx.listener(|this, _, _, cx| {
                    this.inspector_tab = InspectorTab::Conflicts;
                    cx.notify();
                }),
            ))
            .child(tab_button(
                "insp-gear",
                &format!("Gear ({})", rep.spec.items.len()),
                self.inspector_tab == InspectorTab::Equipment,
                cx.listener(|this, _, _, cx| {
                    this.inspector_tab = InspectorTab::Equipment;
                    this.center_tab = CenterTab::GearCrafting;
                    cx.notify();
                }),
            ))
            .child(tab_button(
                "insp-gems",
                &format!("Gems ({})", rep.spec.gem_groups.len()),
                self.inspector_tab == InspectorTab::Gems,
                cx.listener(|this, _, _, cx| {
                    this.inspector_tab = InspectorTab::Gems;
                    cx.notify();
                }),
            ));

        let detail = match self.inspector_tab {
            InspectorTab::Conflicts => {
                let mut col = div().flex().flex_col().gap_1();
                col = col.child(section_header("ENGINE-PROVED SYNERGIES"));
                for syn in rep.conflict_audit.synergies.iter().take(4) {
                    col = col.child(
                        div()
                            .p(px(6.0))
                            .rounded(px(4.0))
                            .bg(rgb(0x0b1f17))
                            .border_1()
                            .border_color(rgb(0x166534))
                            .text_xs()
                            .line_height(gpui::relative(1.3))
                            .text_color(rgb(0xdcfce7))
                            .child(syn.clone()),
                    );
                }
                col = col.child(
                    div()
                        .mt_1()
                        .child(section_header("OFFENSIVE / DEFENSIVE CONFLICTS")),
                );
                for conf in rep.conflict_audit.conflicts.iter().take(4) {
                    col = col.child(
                        div()
                            .p(px(6.0))
                            .rounded(px(4.0))
                            .bg(rgb(0x27150f))
                            .border_1()
                            .border_color(rgb(0x9a3412))
                            .text_xs()
                            .line_height(gpui::relative(1.3))
                            .text_color(rgb(0xffedd5))
                            .child(conf.clone()),
                    );
                }
                col
            }
            InspectorTab::Equipment => {
                let mut col = div().flex().flex_col().gap_1();
                let safe_idx = self
                    .selected_item_idx
                    .min(rep.spec.items.len().saturating_sub(1));
                for (idx, item) in rep.spec.items.iter().take(9).enumerate() {
                    let is_uniq = item.rarity == "UNIQUE";
                    let selected = idx == safe_idx;
                    let step_badge = if is_uniq {
                        "Unique".to_string()
                    } else if let Some(cp) = &item.crafting_plan {
                        format!("{} steps • 0.5.5", cp.steps.len())
                    } else {
                        format!("{}P/{}S Rare", item.prefixes.len(), item.suffixes.len())
                    };
                    col = col.child(
                        div()
                            .id(SharedString::from(format!("insp-item-row-{idx}")))
                            .flex()
                            .flex_col()
                            .p(px(5.0))
                            .rounded(px(4.0))
                            .cursor_pointer()
                            .bg(if selected {
                                rgb(0x1e293b)
                            } else {
                                rgb(0x111827)
                            })
                            .border_1()
                            .border_color(if selected {
                                rgb(0xeab308)
                            } else if is_uniq {
                                rgb(0x9a3412)
                            } else {
                                rgb(0x1e293b)
                            })
                            .on_mouse_down(
                                MouseButton::Left,
                                cx.listener(move |this, _, _, cx| {
                                    this.selected_item_idx = idx;
                                    this.center_tab = CenterTab::GearCrafting;
                                    cx.notify();
                                }),
                            )
                            .child(
                                div()
                                    .flex()
                                    .justify_between()
                                    .text_xs()
                                    .child(
                                        div()
                                            .font_weight(gpui::FontWeight::SEMIBOLD)
                                            .text_color(if is_uniq {
                                                rgb(0xfb923c)
                                            } else {
                                                rgb(0xfef08a)
                                            })
                                            .truncate()
                                            .max_w(px(195.0))
                                            .child(format!("{}: {}", item.slot, item.name)),
                                    )
                                    .child(
                                        div()
                                            .whitespace_nowrap()
                                            .text_color(if selected {
                                                rgb(0x4ade80)
                                            } else {
                                                rgb(0x64748b)
                                            })
                                            .child(step_badge),
                                    ),
                            )
                            .child(
                                div()
                                    .truncate()
                                    .text_xs()
                                    .text_color(rgb(0x94a3b8))
                                    .child(
                                        item.prefixes
                                            .first()
                                            .or_else(|| item.suffixes.first())
                                            .and_then(|m| m.rendered_text.clone())
                                            .unwrap_or_else(|| item.base_name.clone()),
                                    ),
                            ),
                    );
                }
                col
            }
            InspectorTab::Gems => {
                let mut col = div().flex().flex_col().gap_1();
                for grp in &rep.spec.gem_groups {
                    let sups: Vec<String> = grp
                        .supports
                        .iter()
                        .map(|s| {
                            if s.kind == "lineage_support" {
                                format!("{} [Lineage]", s.name)
                            } else {
                                s.name.clone()
                            }
                        })
                        .collect();
                    col = col.child(
                        div()
                            .flex()
                            .flex_col()
                            .gap(px(2.0))
                            .p_2()
                            .rounded(px(4.0))
                            .bg(rgb(0x111827))
                            .border_1()
                            .border_color(rgb(0x1e293b))
                            .child(
                                div()
                                    .font_weight(gpui::FontWeight::SEMIBOLD)
                                    .text_xs()
                                    .text_color(rgb(0x38bdf8))
                                    .child(format!("{}: {}", grp.label, grp.active_gem.name)),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(rgb(0xcbd5e1))
                                    .child(if sups.is_empty() {
                                        "Persistent Spirit Reservation".into()
                                    } else {
                                        sups.join(" • ")
                                    }),
                            ),
                    );
                }
                col
            }
        };

        div()
            .w(px(336.0))
            .flex()
            .flex_col()
            .gap_2()
            .p_2()
            .bg(rgb(0x0e1420))
            .border_l_1()
            .border_color(rgb(0x1e293b))
            .overflow_hidden()
            .child(section_header("PINNACLE BOSS COMBAT SHEET"))
            .child(stats_grid)
            .child(subtabs)
            .child(detail)
    }
}

fn render_crafting_step_row(st: &CraftingStepSpec) -> impl IntoElement {
    let prob_pct = (st.success_prob * 100.0).clamp(0.0, 100.0);
    let bar_w = ((prob_pct as f32) * 0.56).max(3.0);
    let (phase_label, phase_hex) = short_phase_badge(&st.phase);

    let curr_line = if let Some(omen) = &st.omen_used {
        if !omen.is_empty() {
            format!("{} + {}", st.currencies_used.join(" + "), omen)
        } else {
            st.currencies_used.join(" + ")
        }
    } else {
        st.currencies_used.join(" + ")
    };

    div()
        .flex()
        .items_center()
        .gap_3()
        .px_2()
        .py(px(5.0))
        .rounded(px(4.0))
        .bg(rgb(0x111827))
        .border_1()
        .border_color(rgb(0x1e293b))
        // Step + Phase
        .child(
            div()
                .w(px(112.0))
                .flex_shrink_0()
                .flex()
                .flex_col()
                .gap(px(2.0))
                .child(
                    div()
                        .text_xs()
                        .font_weight(gpui::FontWeight::BOLD)
                        .whitespace_nowrap()
                        .text_color(rgb(phase_hex))
                        .child(format!("#{} {}", st.step_num, phase_label)),
                ),
        )
        // Action + Target Stat + Rule Note
        .child(
            div()
                .flex()
                .flex_col()
                .flex_1()
                .min_w(px(0.0))
                .overflow_hidden()
                .child(
                    div()
                        .whitespace_nowrap()
                        .truncate()
                        .text_xs()
                        .font_weight(gpui::FontWeight::SEMIBOLD)
                        .text_color(rgb(0xf8fafc))
                        .child(curr_line),
                )
                .child(
                    div()
                        .whitespace_nowrap()
                        .truncate()
                        .text_xs()
                        .text_color(rgb(0xfef08a))
                        .child(st.target_stat_text.clone()),
                )
                .child(if st.rule_note.is_empty() {
                    div()
                } else {
                    div()
                        .whitespace_nowrap()
                        .truncate()
                        .text_xs()
                        .text_color(rgb(0x64748b))
                        .child(st.rule_note.clone())
                }),
        )
        // Pool weight num/den
        .child(
            div()
                .w(px(68.0))
                .flex_shrink_0()
                .whitespace_nowrap()
                .text_xs()
                .text_color(rgb(0x94a3b8))
                .child(format!("{}/{}", st.pool_weight_num, st.pool_weight_den)),
        )
        // Hit probability % + mini bar
        .child(
            div()
                .w(px(68.0))
                .flex_shrink_0()
                .flex()
                .flex_col()
                .gap(px(2.0))
                .child(
                    div()
                        .whitespace_nowrap()
                        .text_xs()
                        .font_weight(gpui::FontWeight::SEMIBOLD)
                        .text_color(if prob_pct >= 50.0 {
                            rgb(0x4ade80)
                        } else if prob_pct >= 12.0 {
                            rgb(0xfacc15)
                        } else {
                            rgb(0xfb923c)
                        })
                        .child(format!("{prob_pct:.1}%")),
                )
                .child(
                    div()
                        .h(px(4.0))
                        .w(px(bar_w))
                        .rounded(px(2.0))
                        .bg(if prob_pct >= 50.0 {
                            rgb(0x22c55e)
                        } else if prob_pct >= 12.0 {
                            rgb(0xeab308)
                        } else {
                            rgb(0xf97316)
                        }),
                ),
        )
        // Expected & P90 tries
        .child(
            div()
                .w(px(102.0))
                .flex_shrink_0()
                .whitespace_nowrap()
                .text_xs()
                .text_color(rgb(0xe2e8f0))
                .child(format!("{:.1}x / P90:{}", st.expected_attempts, st.p90_attempts)),
        )
}

fn affix_chip(side: &str, mod_id: &str, stat_text: &str, color_hex: u32) -> impl IntoElement {
    div()
        .flex()
        .items_center()
        .gap_1()
        .px_2()
        .py(px(3.0))
        .rounded(px(4.0))
        .bg(rgb(0x0f172a))
        .border_1()
        .border_color(rgb(0x1e293b))
        .text_xs()
        .child(
            div()
                .font_weight(gpui::FontWeight::BOLD)
                .text_color(rgb(color_hex))
                .child(side.to_string()),
        )
        .child(
            div()
                .truncate()
                .flex_1()
                .text_color(rgb(0xe2e8f0))
                .child(format!("{stat_text} [{mod_id}]")),
        )
}

fn settings_field_box(
    id: &str,
    label: &str,
    value: &str,
    focused: bool,
    width: f32,
    on_click: impl Fn(&MouseDownEvent, &mut Window, &mut App) + 'static,
) -> impl IntoElement {
    div()
        .id(SharedString::from(id.to_string()))
        .w(px(width))
        .px_2()
        .py(px(3.0))
        .rounded(px(4.0))
        .cursor_text()
        .bg(rgb(0x090d14))
        .border_1()
        .border_color(if focused {
            rgb(0xeab308)
        } else {
            rgb(0x334155)
        })
        .on_mouse_down(MouseButton::Left, on_click)
        .child(
            div()
                .truncate()
                .text_color(rgb(0xe2e8f0))
                .child(format!("{label}: {value}")),
        )
}

fn short_phase_badge(phase: &str) -> (&'static str, u32) {
    match phase {
        "opener_essence" => ("ESSENCE", 0x4ade80),
        "fracture_lock" => ("FRACTURE", 0xf59e0b),
        "omen_exalt" => ("EXALT+OMEN", 0x38bdf8),
        "omen_whittle_chaos" => ("WHITTLE", 0xf97316),
        "omen_erasure_chaos" => ("ERASURE", 0xfb923c),
        "perfect_essence_crystallise" => ("CRYSTAL", 0xc084fc),
        "desecration_reveal" => ("DESECRATE", 0xa3e635),
        "rune_socket" => ("RUNE/CORE", 0x86efac),
        "verisium_runeforge" => ("ANVIL", 0xc4b5fd),
        "distilled_emotion" => ("EMOTION", 0xf9a8d4),
        _ => ("CRAFT", 0xe2e8f0),
    }
}

fn section_header(title: &str) -> impl IntoElement {
    div()
        .text_xs()
        .font_weight(gpui::FontWeight::BOLD)
        .text_color(rgb(0x94a3b8))
        .child(title.to_string())
}

fn tab_button(
    id: &str,
    label: &str,
    active: bool,
    on_click: impl Fn(&MouseDownEvent, &mut Window, &mut App) + 'static,
) -> impl IntoElement {
    div()
        .id(SharedString::from(id.to_string()))
        .px_2()
        .py(px(3.0))
        .rounded(px(4.0))
        .cursor_pointer()
        .whitespace_nowrap()
        .bg(if active {
            rgb(0x1e293b)
        } else {
            rgb(0x0f172a)
        })
        .border_1()
        .border_color(if active {
            rgb(0xeab308)
        } else {
            rgb(0x1e293b)
        })
        .text_xs()
        .font_weight(if active {
            gpui::FontWeight::SEMIBOLD
        } else {
            gpui::FontWeight::NORMAL
        })
        .text_color(if active {
            rgb(0xfef08a)
        } else {
            rgb(0x94a3b8)
        })
        .on_mouse_down(MouseButton::Left, on_click)
        .child(label.to_string())
}

fn legend_dot(color_hex: u32, label: &str) -> impl IntoElement {
    div()
        .flex()
        .items_center()
        .gap_1()
        .px_1()
        .text_xs()
        .whitespace_nowrap()
        .text_color(rgb(0x94a3b8))
        .child(
            div()
                .w(px(8.0))
                .h(px(8.0))
                .rounded(px(4.0))
                .bg(rgb(color_hex)),
        )
        .child(label.to_string())
}

fn stat_tile(label: &str, value: &str, color_hex: u32) -> impl IntoElement {
    div()
        .flex()
        .flex_col()
        .child(
            div()
                .text_xs()
                .text_color(rgb(0x64748b))
                .child(label.to_string()),
        )
        .child(
            div()
                .font_weight(gpui::FontWeight::BOLD)
                .text_color(rgb(color_hex))
                .child(value.to_string()),
        )
}

fn res_pill(name: &str, val: f64, color_hex: u32) -> impl IntoElement {
    div()
        .flex()
        .gap_1()
        .child(div().text_color(rgb(0x64748b)).child(name.to_string()))
        .child(
            div()
                .font_weight(gpui::FontWeight::SEMIBOLD)
                .text_color(rgb(color_hex))
                .child(format!("{val:.0}%")),
        )
}

fn short_model_name(m: &str) -> String {
    m.split('/').last().unwrap_or(m).to_string()
}

fn short_target_type(t: &str) -> &'static str {
    match t {
        "support_gem" => "Support",
        "item_slot" => "Equipment",
        "ascendancy_node" => "Ascendancy",
        "passive_node" => "Notable",
        _ => "Component",
    }
}
