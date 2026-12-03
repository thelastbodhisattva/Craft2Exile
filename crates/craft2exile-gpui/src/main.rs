#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod app;
mod canvas_tree;
mod rpc;
mod types;

use app::{CenterTab, Craft2ExileApp};
use gpui::{
    px, size, App, AppContext, Application, Bounds, TitlebarOptions, WindowBounds, WindowOptions,
};

struct CliOptions {
    self_test: bool,
    tab: CenterTab,
    build_idx: usize,
    item_idx: Option<usize>,
}

fn parse_cli_args() -> CliOptions {
    let mut opts = CliOptions {
        self_test: false,
        tab: CenterTab::PassiveTree,
        build_idx: 0,
        item_idx: None,
    };
    let args: Vec<String> = std::env::args().collect();
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--self-test" => {
                opts.self_test = true;
                i += 1;
            }
            "--tab" if i + 1 < args.len() => {
                opts.tab = match args[i + 1].as_str() {
                    "ablations" => CenterTab::Ablations,
                    "atlas" => CenterTab::AtlasTree,
                    "gear" | "crafting" => CenterTab::GearCrafting,
                    _ => CenterTab::PassiveTree,
                };
                i += 2;
            }
            "--build-index" if i + 1 < args.len() => {
                opts.build_idx = args[i + 1].parse().unwrap_or(0);
                i += 2;
            }
            "--item-index" if i + 1 < args.len() => {
                opts.item_idx = args[i + 1].parse().ok();
                i += 2;
            }
            _ => {
                i += 1;
            }
        }
    }
    opts
}

fn main() {
    let opts = parse_cli_args();
    if opts.self_test {
        match rpc::run_headless_self_test() {
            Ok(summary) => {
                println!(
                    "{}",
                    serde_json::to_string_pretty(&summary).unwrap_or_default()
                );
                std::process::exit(0);
            }
            Err(err) => {
                eprintln!("Craft2Exile standalone self-test FAILED: {err:#}");
                std::process::exit(1);
            }
        }
    }

    let initial_tab = opts.tab;
    let initial_build_idx = opts.build_idx;
    let initial_item_idx = opts.item_idx;

    Application::new().run(move |cx: &mut App| {
        let bounds = Bounds::centered(None, size(px(1440.0), px(880.0)), cx);
        let window = cx
            .open_window(
                WindowOptions {
                    window_bounds: Some(WindowBounds::Windowed(bounds)),
                    titlebar: Some(TitlebarOptions {
                        title: Some(
                            "Craft2Exile v0.3.0 - Neuro-Symbolic PoE 2 GPUI Workbench".into(),
                        ),
                        ..Default::default()
                    }),
                    ..Default::default()
                },
                move |_, cx| {
                    cx.new(|cx| {
                        Craft2ExileApp::new(
                            initial_tab,
                            initial_build_idx,
                            initial_item_idx,
                            cx,
                        )
                    })
                },
            )
            .expect("failed to open Craft2Exile GPUI window");

        let _ = window.update(cx, |view, window, cx| {
            let fh = gpui::Focusable::focus_handle(view, cx);
            window.focus(&fh);
        });
    });
}

#[cfg(test)]
mod tests {
    use crate::rpc::{find_workspace_root, load_reports_from_exports, RpcBridge, RpcEvent};
    use crate::types::SpatialGraph;
    use std::time::{Duration, Instant};

    #[test]
    fn loads_verified_benchmark_reports_from_workspace() {
        let root = find_workspace_root();
        let reports = load_reports_from_exports(&root);
        assert!(
            !reports.is_empty(),
            "expected pre-verified benchmark reports under exports/"
        );
        for r in &reports {
            assert!(r.passed_verification);
            assert!(r.max_stat_drift_pct <= 1e-4);
            assert!(r.eval_result.combined_dps > 0.0);
        }
    }

    #[test]
    fn rpc_bridge_loads_full_poe2_graph_bundle_into_spatial_index() {
        let bridge = RpcBridge::spawn();
        let deadline = Instant::now() + Duration::from_secs(20);
        let mut got_ready = false;
        let mut passive_count = 0usize;
        let mut atlas_count = 0usize;

        while Instant::now() < deadline {
            if let Ok(evt) = bridge.evt_rx.recv_timeout(Duration::from_millis(500)) {
                match evt {
                    RpcEvent::ServerReady { patch_version, .. } => {
                        assert!(!patch_version.is_empty());
                        got_ready = true;
                    }
                    RpcEvent::BundleLoaded(bundle) => {
                        if !bundle.passive_nodes.is_empty() {
                            let t0 = Instant::now();
                            let pg =
                                SpatialGraph::build(bundle.passive_nodes, &bundle.passive_edges);
                            let ag = SpatialGraph::build(bundle.atlas_nodes, &bundle.atlas_edges);
                            let build_ms = t0.elapsed().as_secs_f64() * 1000.0;
                            assert!(build_ms < 100.0, "SpatialGraph build took {build_ms:.2}ms");
                            passive_count = pg.nodes.len();
                            atlas_count = ag.nodes.len();
                            break;
                        }
                    }
                    RpcEvent::Error(e) => panic!("RPC bridge error: {e}"),
                    _ => {}
                }
            }
        }
        assert!(got_ready, "did not receive ServerReady from craft2exile.server");
        assert!(
            passive_count >= 4900,
            "expected >=4900 passive nodes, got {passive_count}"
        );
        assert!(
            atlas_count >= 500,
            "expected >=500 atlas nodes, got {atlas_count}"
        );
    }
}
