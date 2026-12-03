//! GPU-accelerated passive & Atlas tree canvas renderer for Zed GPUI.
//!
//! Uses `gpui::canvas` + `window.paint_layer` + chunked `PathBuilder::stroke` (<= 1,000 segments
//! per Lyon batch to stay strictly within `u16` index bounds) + instanced `PaintQuad` circles
//! with viewport frustum culling so panning/zooming 4,914 PoE 2 passive nodes runs in <1ms.

use crate::types::SpatialGraph;
use gpui::{
    canvas, fill, point, prelude::*, px, rgb, rgba, size, App, BorderStyle, Bounds, PaintQuad,
    PathBuilder, Pixels, Window,
};
use std::cell::Cell;
use std::collections::HashSet;
use std::rc::Rc;
use std::time::Instant;

#[derive(Debug, Clone, Copy)]
pub struct Camera2D {
    pub center_x: f32,
    pub center_y: f32,
    pub zoom: f32, // screen pixels per world unit
}

impl Default for Camera2D {
    fn default() -> Self {
        Self {
            center_x: 0.0,
            center_y: 0.0,
            zoom: 0.045,
        }
    }
}

impl Camera2D {
    pub fn world_to_screen(&self, bounds: Bounds<Pixels>, wx: f32, wy: f32) -> (f32, f32) {
        let bx: f32 = bounds.origin.x.into();
        let by: f32 = bounds.origin.y.into();
        let bw: f32 = bounds.size.width.into();
        let bh: f32 = bounds.size.height.into();
        let sx = bx + bw * 0.5 + (wx - self.center_x) * self.zoom;
        let sy = by + bh * 0.5 + (wy - self.center_y) * self.zoom;
        (sx, sy)
    }

    pub fn screen_to_world(&self, bounds: Bounds<Pixels>, sx: f32, sy: f32) -> (f32, f32) {
        let bx: f32 = bounds.origin.x.into();
        let by: f32 = bounds.origin.y.into();
        let bw: f32 = bounds.size.width.into();
        let bh: f32 = bounds.size.height.into();
        let z = self.zoom.max(0.001);
        let wx = self.center_x + (sx - (bx + bw * 0.5)) / z;
        let wy = self.center_y + (sy - (by + bh * 0.5)) / z;
        (wx, wy)
    }

    pub fn viewport_world_rect(&self, bounds: Bounds<Pixels>, margin_px: f32) -> (f32, f32, f32, f32) {
        let bx: f32 = bounds.origin.x.into();
        let by: f32 = bounds.origin.y.into();
        let bw: f32 = bounds.size.width.into();
        let bh: f32 = bounds.size.height.into();
        let (wx0, wy0) = self.screen_to_world(bounds, bx - margin_px, by - margin_px);
        let (wx1, wy1) = self.screen_to_world(bounds, bx + bw + margin_px, by + bh + margin_px);
        (wx0.min(wx1), wy0.min(wy1), wx0.max(wx1), wy0.max(wy1))
    }
}

#[derive(Clone, Default)]
pub struct TreeRenderMetrics {
    pub last_bounds: Rc<Cell<Option<Bounds<Pixels>>>>,
    pub last_visible_nodes: Rc<Cell<usize>>,
    pub last_paint_us: Rc<Cell<u64>>,
}

pub struct TreePaintInput {
    pub graph: Rc<SpatialGraph>,
    pub camera: Camera2D,
    pub main_allocated: Rc<HashSet<i64>>,
    pub asc_allocated: Rc<HashSet<i64>>,
    pub ws1_allocated: Rc<HashSet<i64>>,
    pub ws2_allocated: Rc<HashSet<i64>>,
    pub selected_node_id: Option<i64>,
    pub hovered_node_id: Option<i64>,
    pub metrics: TreeRenderMetrics,
    pub is_atlas: bool,
}

const MAX_SEGMENTS_PER_BATCH: usize = 900;

fn flush_segments(
    window: &mut Window,
    segments: &mut Vec<(f32, f32, f32, f32)>,
    stroke_px: f32,
    color_hex: u32,
) {
    if segments.is_empty() {
        return;
    }
    for chunk in segments.chunks(MAX_SEGMENTS_PER_BATCH) {
        let mut pb = PathBuilder::stroke(px(stroke_px));
        for &(x0, y0, x1, y1) in chunk {
            pb.move_to(point(px(x0), px(y0)));
            pb.line_to(point(px(x1), px(y1)));
        }
        if let Ok(path) = pb.build() {
            window.paint_path(path, rgba(color_hex));
        }
    }
    segments.clear();
}

pub fn render_skill_tree_canvas(input: TreePaintInput) -> impl IntoElement {
    canvas(
        move |bounds: Bounds<Pixels>, _window: &mut Window, _cx: &mut App| {
            input.metrics.last_bounds.set(Some(bounds));
            input
        },
        move |bounds: Bounds<Pixels>, state: TreePaintInput, window: &mut Window, _cx: &mut App| {
            let t0 = Instant::now();
            window.paint_layer(bounds, |window| {
                // Subtle deep space canvas background
                window.paint_quad(fill(
                    bounds,
                    if state.is_atlas {
                        rgb(0x0b1020)
                    } else {
                        rgb(0x090d14)
                    },
                ));

                if state.graph.nodes.is_empty() {
                    return;
                }

                let (wx0, wy0, wx1, wy1) = state.camera.viewport_world_rect(bounds, 80.0);

                // 1. Batch edges into unallocated, main-allocated, ascendancy, WS1, and WS2 strokes
                let mut dim_segs = Vec::with_capacity(2048);
                let mut main_segs = Vec::with_capacity(256);
                let mut asc_segs = Vec::with_capacity(64);
                let mut ws1_segs = Vec::with_capacity(64);
                let mut ws2_segs = Vec::with_capacity(64);

                for &(si, di) in &state.graph.edges_idx {
                    let a = &state.graph.nodes[si];
                    let b = &state.graph.nodes[di];
                    if a.node_type == "OnlyImage" || b.node_type == "OnlyImage" {
                        continue;
                    }
                    // Fast world-space AABB reject
                    let min_ex = a.x.min(b.x);
                    let max_ex = a.x.max(b.x);
                    let min_ey = a.y.min(b.y);
                    let max_ey = a.y.max(b.y);
                    if max_ex < wx0 || min_ex > wx1 || max_ey < wy0 || min_ey > wy1 {
                        continue;
                    }
                    // Skip giant cross-map Ascendancy connector lines (> 2600 world units)
                    let dx = a.x - b.x;
                    let dy = a.y - b.y;
                    if dx * dx + dy * dy > 2600.0 * 2600.0 {
                        continue;
                    }

                    let (x0, y0) = state.camera.world_to_screen(bounds, a.x, a.y);
                    let (x1, y1) = state.camera.world_to_screen(bounds, b.x, b.y);

                    let a_main = state.main_allocated.contains(&a.id) || a.node_type == "ClassStart";
                    let b_main = state.main_allocated.contains(&b.id) || b.node_type == "ClassStart";
                    let a_asc = state.asc_allocated.contains(&a.id) || a.node_type == "AscendClassStart";
                    let b_asc = state.asc_allocated.contains(&b.id) || b.node_type == "AscendClassStart";

                    if state.asc_allocated.contains(&a.id) && a_asc && b_asc {
                        asc_segs.push((x0, y0, x1, y1));
                    } else if (state.ws1_allocated.contains(&a.id) || a_main)
                        && (state.ws1_allocated.contains(&b.id) || b_main)
                        && (state.ws1_allocated.contains(&a.id) || state.ws1_allocated.contains(&b.id))
                    {
                        ws1_segs.push((x0, y0, x1, y1));
                    } else if (state.ws2_allocated.contains(&a.id) || a_main)
                        && (state.ws2_allocated.contains(&b.id) || b_main)
                        && (state.ws2_allocated.contains(&a.id) || state.ws2_allocated.contains(&b.id))
                    {
                        ws2_segs.push((x0, y0, x1, y1));
                    } else if state.main_allocated.contains(&a.id) && b_main
                        || state.main_allocated.contains(&b.id) && a_main
                    {
                        main_segs.push((x0, y0, x1, y1));
                    } else {
                        dim_segs.push((x0, y0, x1, y1));
                    }
                }

                flush_segments(window, &mut dim_segs, 1.0, 0x263244aa);
                flush_segments(window, &mut main_segs, 2.6, 0xeab308ff);
                flush_segments(window, &mut asc_segs, 2.8, 0xf97316ff);
                flush_segments(window, &mut ws1_segs, 2.5, 0x38bdf8ff);
                flush_segments(window, &mut ws2_segs, 2.5, 0xc084fcff);

                // 2. Instanced rounded PaintQuad circles for visible nodes
                let visible = state.graph.visible_nodes(wx0, wy0, wx1, wy1);
                state.metrics.last_visible_nodes.set(visible.len());

                let zoom_scale = (state.camera.zoom / 0.05).clamp(0.55, 2.4);

                for idx in visible {
                    let n = &state.graph.nodes[idx];
                    let is_main = state.main_allocated.contains(&n.id);
                    let is_asc = state.asc_allocated.contains(&n.id);
                    let is_ws1 = state.ws1_allocated.contains(&n.id);
                    let is_ws2 = state.ws2_allocated.contains(&n.id);
                    let is_alloc = is_main || is_asc || is_ws1 || is_ws2;
                    let is_sel = state.selected_node_id == Some(n.id);
                    let is_hov = state.hovered_node_id == Some(n.id);

                    let base_r = match n.node_type.as_str() {
                        "Keystone" | "ClassStart" | "AscendClassStart" => 7.5,
                        "Notable" => 5.4,
                        "Socket" => 5.0,
                        _ => 3.1,
                    };
                    let r = (base_r * zoom_scale + if is_alloc { 1.4 } else { 0.0 }).clamp(2.0, 16.0);
                    let (sx, sy) = state.camera.world_to_screen(bounds, n.x, n.y);

                    // Outer halo for allocated or selected nodes
                    if is_sel || is_hov || (is_alloc && n.node_type != "Normal") {
                        let hr = r + if is_sel { 5.0 } else { 3.0 };
                        let halo_col = if is_sel || is_hov {
                            rgba(0xffffff55)
                        } else if is_asc {
                            rgba(0xf9731644)
                        } else if is_ws1 {
                            rgba(0x38bdf844)
                        } else if is_ws2 {
                            rgba(0xc084fc44)
                        } else {
                            rgba(0xeab30840)
                        };
                        window.paint_quad(PaintQuad {
                            bounds: Bounds::new(
                                point(px(sx - hr), px(sy - hr)),
                                size(px(hr * 2.0), px(hr * 2.0)),
                            ),
                            corner_radii: px(hr).into(),
                            background: halo_col.into(),
                            border_widths: px(0.0).into(),
                            border_color: rgba(0x00000000).into(),
                            border_style: BorderStyle::default(),
                        });
                    }

                    let (fill_col, border_col, bw) = if is_sel {
                        (rgb(0xfef08a), rgb(0xffffff), 2.0)
                    } else if is_asc {
                        (rgb(0xf97316), rgb(0xffedd5), 1.5)
                    } else if is_ws1 {
                        (rgb(0x38bdf8), rgb(0xe0f2fe), 1.4)
                    } else if is_ws2 {
                        (rgb(0xc084fc), rgb(0xf3e8ff), 1.4)
                    } else if is_main {
                        (rgb(0xeab308), rgb(0xfef9c3), 1.4)
                    } else {
                        match n.node_type.as_str() {
                            "Keystone" => (rgb(0x3b2f4a), rgb(0xa78bfa), 1.2),
                            "Notable" => {
                                if !n.ascendancy_name.is_empty() {
                                    (rgb(0x3b2316), rgb(0x9a3412), 1.0)
                                } else {
                                    (rgb(0x1e293b), rgb(0x64748b), 1.0)
                                }
                            }
                            "ClassStart" | "AscendClassStart" => (rgb(0x334155), rgb(0x94a3b8), 1.5),
                            _ => (rgb(0x162032), rgb(0x293548), 0.5),
                        }
                    };

                    window.paint_quad(PaintQuad {
                        bounds: Bounds::new(
                            point(px(sx - r), px(sy - r)),
                            size(px(r * 2.0), px(r * 2.0)),
                        ),
                        corner_radii: px(r).into(),
                        background: fill_col.into(),
                        border_widths: px(bw).into(),
                        border_color: border_col.into(),
                        border_style: BorderStyle::default(),
                    });
                }
            });
            state
                .metrics
                .last_paint_us
                .set(t0.elapsed().as_micros() as u64);
        },
    )
    .size_full()
}
