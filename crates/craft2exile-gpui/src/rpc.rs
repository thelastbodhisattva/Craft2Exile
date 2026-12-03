//! Non-blocking background JSON-RPC 2.0 client connecting Zed GPUI to Craft2Exile's backend.
//!
//! Supports zero-prerequisite standalone sidecars across Windows (`craft2exile-server.exe`),
//! macOS (`Craft2Exile.app/Contents/Resources/craft2exile-server/craft2exile-server`), and
//! Linux (`craft2exile-server/craft2exile-server` / `$APPDIR`), with automatic developer
//! fallback to `python3 -m craft2exile.server` when running from a source checkout.

use crate::types::{GraphBundle, ToolCallTraceEvent, VerifiedBuildReport};
use anyhow::{anyhow, Context, Result};
use serde_json::{json, Value};
use std::fs;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc::{self, Receiver, Sender};
use std::thread;
use std::time::{Duration, Instant};

#[allow(dead_code)]
#[derive(Debug, Clone)]
pub enum RpcCommand {
    LoadBundle,
    GenerateBuild {
        prompt: String,
        use_llm: bool,
    },
    BranchBuild {
        prompt: String,
        rejected_report: VerifiedBuildReport,
        reason_code: String,
        use_llm: bool,
    },
    SaveLlmConfig {
        base_url: String,
        model: String,
        api_key: String,
    },
    Shutdown,
}

#[derive(Debug, Clone)]
pub enum RpcEvent {
    ServerReady {
        patch_version: String,
        tree_version: String,
        llm_model: String,
        llm_base_url: String,
        llm_configured: bool,
        config_path: String,
    },
    LlmConfigSaved {
        base_url: String,
        model: String,
        llm_configured: bool,
        config_path: String,
    },
    BundleLoaded(Box<GraphBundle>),
    ToolEvent(ToolCallTraceEvent),
    BuildReady {
        report: Box<VerifiedBuildReport>,
        tool_trace: Vec<ToolCallTraceEvent>,
        model: String,
        used_live_llm: bool,
        assistant_notes: String,
    },
    Error(String),
}

pub struct RpcBridge {
    pub cmd_tx: Sender<RpcCommand>,
    pub evt_rx: Receiver<RpcEvent>,
}

/// Locate the Craft2Exile resource or workspace root across standalone bundles and dev checkouts.
pub fn find_workspace_root() -> PathBuf {
    if let Ok(env_root) = std::env::var("CRAFT2EXILE_RUNTIME_ROOT") {
        let p = PathBuf::from(env_root);
        if p.is_dir() {
            return p;
        }
    }

    if let Ok(exe) = std::env::current_exe() {
        if let Some(exe_dir) = exe.parent() {
            // Standalone portable directory or macOS .app/Contents/Resources
            let candidates = [
                exe_dir.to_path_buf(),
                exe_dir.join("craft2exile-server").join("_internal"),
                exe_dir.join("craft2exile-server"),
                exe_dir.join("../Resources"),
                exe_dir.join("../Resources/craft2exile-server/_internal"),
                exe_dir.join("../lib/craft2exile-server/_internal"),
            ];
            for cand in candidates {
                if cand.join("data").join("craft2exile.db").is_file() {
                    return cand;
                }
            }
        }
    }

    let cwd = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let mut dir: &Path = &cwd;
    loop {
        if dir.join("craft2exile").is_dir() && dir.join("data").is_dir() {
            return dir.to_path_buf();
        }
        match dir.parent() {
            Some(p) => dir = p,
            None => return cwd,
        }
    }
}

/// Discover a packaged standalone `craft2exile-server` sidecar executable on Windows, macOS, or Linux.
pub fn find_sidecar_server_binary() -> Option<PathBuf> {
    if let Ok(explicit) = std::env::var("CRAFT2EXILE_SERVER_BIN") {
        let p = PathBuf::from(explicit);
        if p.is_file() {
            return Some(p);
        }
    }

    let sidecar_name = if cfg!(windows) {
        "craft2exile-server.exe"
    } else {
        "craft2exile-server"
    };

    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(appdir) = std::env::var("APPDIR") {
        let ad = PathBuf::from(appdir);
        candidates.push(ad.join("usr/lib/craft2exile-server").join(sidecar_name));
        candidates.push(ad.join("craft2exile-server").join(sidecar_name));
        candidates.push(ad.join(sidecar_name));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(exe_dir) = exe.parent() {
            candidates.push(exe_dir.join("craft2exile-server").join(sidecar_name));
            candidates.push(exe_dir.join(sidecar_name));
            // macOS .app/Contents/MacOS -> ../Resources/craft2exile-server/craft2exile-server
            candidates.push(
                exe_dir
                    .join("../Resources/craft2exile-server")
                    .join(sidecar_name),
            );
            candidates.push(exe_dir.join("../Resources").join(sidecar_name));
            // Linux FHS / portable bundle
            candidates.push(exe_dir.join("../lib/craft2exile-server").join(sidecar_name));
        }
    }

    candidates.into_iter().find(|p| p.is_file())
}

/// Fast local filesystem loader for pre-verified build reports under `exports/`.
pub fn load_reports_from_exports(root: &Path) -> Vec<VerifiedBuildReport> {
    let mut out = Vec::new();
    for sub in ["exports/live", "exports/benchmark", "exports/smoke"] {
        let base = root.join(sub);
        if !base.is_dir() {
            continue;
        }
        collect_report_jsons(&base, &mut out);
    }
    out
}

fn collect_report_jsons(dir: &Path, out: &mut Vec<VerifiedBuildReport>) {
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    let mut paths: Vec<PathBuf> = entries.filter_map(|e| e.ok().map(|x| x.path())).collect();
    paths.sort();
    for p in paths {
        if p.is_dir() {
            collect_report_jsons(&p, out);
        } else if p
            .file_name()
            .and_then(|n| n.to_str())
            .map_or(false, |s| s.ends_with(".report.json"))
        {
            if let Ok(raw) = fs::read_to_string(&p) {
                if let Ok(rep) = serde_json::from_str::<VerifiedBuildReport>(&raw) {
                    if !out.iter().any(|r| r.spec.build_id == rep.spec.build_id) {
                        out.push(rep);
                    }
                }
            }
        }
    }
}

impl RpcBridge {
    pub fn spawn() -> Self {
        let (cmd_tx, cmd_rx) = mpsc::channel::<RpcCommand>();
        let (evt_tx, evt_rx) = mpsc::channel::<RpcEvent>();

        thread::Builder::new()
            .name("c2e-rpc-worker".into())
            .spawn(move || {
                run_worker_loop(cmd_rx, evt_tx);
            })
            .expect("failed to spawn RPC worker thread");

        Self { cmd_tx, evt_rx }
    }
}

#[cfg(windows)]
fn apply_platform_flags(cmd: &mut Command) {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    cmd.creation_flags(CREATE_NO_WINDOW);
}

#[cfg(not(windows))]
fn apply_platform_flags(_cmd: &mut Command) {}

fn spawn_backend_server(root: &Path) -> Result<Child> {
    if let Some(sidecar) = find_sidecar_server_binary() {
        let mut cmd = Command::new(&sidecar);
        let work_dir = sidecar.parent().unwrap_or(root);
        cmd.current_dir(work_dir)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit());
        apply_platform_flags(&mut cmd);
        return cmd
            .spawn()
            .with_context(|| format!("failed to launch standalone sidecar {}", sidecar.display()));
    }

    let default_py = if cfg!(windows) { "python" } else { "python3" };
    let python_bin = std::env::var("CRAFT2EXILE_PYTHON").unwrap_or_else(|_| default_py.into());
    let mut cmd = Command::new(&python_bin);
    cmd.arg("-u")
        .arg("-m")
        .arg("craft2exile.server")
        .current_dir(root)
        .env("PYTHONPATH", root)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    apply_platform_flags(&mut cmd);
    cmd.spawn().with_context(|| {
        format!(
            "failed to launch `{python_bin} -m craft2exile.server` (and no standalone sidecar found)"
        )
    })
}

fn send_rpc_line(stdin: &mut impl Write, id: u64, method: &str, params: Value) -> Result<()> {
    let req = json!({
        "jsonrpc": "2.0",
        "id": id,
        "method": method,
        "params": params,
    });
    let mut line = serde_json::to_string(&req)?;
    line.push('\n');
    stdin.write_all(line.as_bytes())?;
    stdin.flush()?;
    Ok(())
}

/// Read lines until the response matching `target_id` arrives, forwarding streaming `tool_event` notifications.
fn wait_rpc_response(
    reader: &mut BufReader<impl std::io::Read>,
    target_id: u64,
    evt_tx: &Sender<RpcEvent>,
) -> Result<Value> {
    let mut line = String::new();
    loop {
        line.clear();
        let n = reader.read_line(&mut line)?;
        if n == 0 {
            return Err(anyhow!("craft2exile.server closed stdout unexpectedly"));
        }
        let trimmed = line.trim();
        if trimmed.is_empty() || !trimmed.starts_with('{') {
            continue;
        }
        let msg: Value = match serde_json::from_str(trimmed) {
            Ok(v) => v,
            Err(_) => continue,
        };
        if msg.get("method").and_then(|m| m.as_str()) == Some("tool_event") {
            if let Some(params) = msg.get("params") {
                if let Ok(ev) = serde_json::from_value::<ToolCallTraceEvent>(params.clone()) {
                    let _ = evt_tx.send(RpcEvent::ToolEvent(ev));
                }
            }
            continue;
        }
        if msg.get("id").and_then(|v| v.as_u64()) == Some(target_id) {
            if let Some(err) = msg.get("error") {
                let err_msg = err
                    .get("message")
                    .and_then(|m| m.as_str())
                    .unwrap_or("Unknown RPC error");
                return Err(anyhow!("{}", err_msg));
            }
            return Ok(msg.get("result").cloned().unwrap_or(Value::Null));
        }
    }
}

fn run_worker_loop(cmd_rx: Receiver<RpcCommand>, evt_tx: Sender<RpcEvent>) {
    let root = find_workspace_root();

    // Immediately pre-emit local disk reports so UI renders verified builds within milliseconds.
    let initial_disk_reports = load_reports_from_exports(&root);
    if !initial_disk_reports.is_empty() {
        let mut quick_bundle = GraphBundle::default();
        quick_bundle.initial_reports = initial_disk_reports;
        let _ = evt_tx.send(RpcEvent::BundleLoaded(Box::new(quick_bundle)));
    }

    let mut child = match spawn_backend_server(&root) {
        Ok(c) => c,
        Err(e) => {
            let _ = evt_tx.send(RpcEvent::Error(format!("Backend startup error: {e}")));
            return;
        }
    };

    let Some(mut stdin) = child.stdin.take() else {
        let _ = evt_tx.send(RpcEvent::Error("Missing child stdin".into()));
        return;
    };
    let Some(stdout) = child.stdout.take() else {
        let _ = evt_tx.send(RpcEvent::Error("Missing child stdout".into()));
        return;
    };
    let mut reader = BufReader::new(stdout);
    let mut req_id: u64 = 1;

    // Handshake ping
    if send_rpc_line(&mut stdin, req_id, "ping", json!({})).is_ok() {
        if let Ok(res) = wait_rpc_response(&mut reader, req_id, &evt_tx) {
            let _ = evt_tx.send(RpcEvent::ServerReady {
                patch_version: res
                    .get("patch_version")
                    .and_then(|v| v.as_str())
                    .unwrap_or("0.5.5.10")
                    .to_string(),
                tree_version: res
                    .get("tree_version")
                    .and_then(|v| v.as_str())
                    .unwrap_or("0_5")
                    .to_string(),
                llm_model: res
                    .get("llm_model")
                    .and_then(|v| v.as_str())
                    .unwrap_or("gpt-4.1-mini")
                    .to_string(),
                llm_base_url: res
                    .get("llm_base_url")
                    .and_then(|v| v.as_str())
                    .unwrap_or("https://api.openai.com/v1")
                    .to_string(),
                llm_configured: res
                    .get("llm_configured")
                    .and_then(|v| v.as_bool())
                    .unwrap_or(false),
                config_path: res
                    .get("config_path")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .to_string(),
            });
        }
        req_id += 1;
    }

    // Automatically load full graph bundle (4,914 passive nodes + 537 Atlas nodes + reports)
    if send_rpc_line(&mut stdin, req_id, "get_graph_bundle", json!({})).is_ok() {
        match wait_rpc_response(&mut reader, req_id, &evt_tx) {
            Ok(res) => match serde_json::from_value::<GraphBundle>(res) {
                Ok(bundle) => {
                    let _ = evt_tx.send(RpcEvent::BundleLoaded(Box::new(bundle)));
                }
                Err(e) => {
                    let _ = evt_tx.send(RpcEvent::Error(format!("GraphBundle parse error: {e}")));
                }
            },
            Err(e) => {
                let _ = evt_tx.send(RpcEvent::Error(format!("get_graph_bundle failed: {e}")));
            }
        }
        req_id += 1;
    }

    while let Ok(cmd) = cmd_rx.recv() {
        match cmd {
            RpcCommand::Shutdown => break,
            RpcCommand::LoadBundle => {
                if send_rpc_line(&mut stdin, req_id, "get_graph_bundle", json!({})).is_ok() {
                    if let Ok(res) = wait_rpc_response(&mut reader, req_id, &evt_tx) {
                        if let Ok(bundle) = serde_json::from_value::<GraphBundle>(res) {
                            let _ = evt_tx.send(RpcEvent::BundleLoaded(Box::new(bundle)));
                        }
                    }
                    req_id += 1;
                }
            }
            RpcCommand::SaveLlmConfig {
                base_url,
                model,
                api_key,
            } => {
                let params = json!({
                    "base_url": base_url,
                    "model": model,
                    "api_key": api_key,
                });
                if let Err(e) = send_rpc_line(&mut stdin, req_id, "set_llm_config", params) {
                    let _ = evt_tx.send(RpcEvent::Error(format!("Save config error: {e}")));
                    continue;
                }
                match wait_rpc_response(&mut reader, req_id, &evt_tx) {
                    Ok(res) => {
                        let _ = evt_tx.send(RpcEvent::LlmConfigSaved {
                            base_url: res
                                .get("base_url")
                                .and_then(|v| v.as_str())
                                .unwrap_or(&base_url)
                                .to_string(),
                            model: res
                                .get("model")
                                .and_then(|v| v.as_str())
                                .unwrap_or(&model)
                                .to_string(),
                            llm_configured: res
                                .get("has_api_key")
                                .and_then(|v| v.as_bool())
                                .unwrap_or(false),
                            config_path: res
                                .get("config_path")
                                .and_then(|v| v.as_str())
                                .unwrap_or("")
                                .to_string(),
                        });
                    }
                    Err(e) => {
                        let _ = evt_tx.send(RpcEvent::Error(format!("Save config error: {e}")));
                    }
                }
                req_id += 1;
            }
            RpcCommand::GenerateBuild { prompt, use_llm } => {
                let params = json!({ "prompt": prompt, "use_llm": use_llm });
                if let Err(e) = send_rpc_line(&mut stdin, req_id, "generate_build", params) {
                    let _ = evt_tx.send(RpcEvent::Error(format!("Send error: {e}")));
                    continue;
                }
                handle_build_response(&mut reader, req_id, &evt_tx);
                req_id += 1;
            }
            RpcCommand::BranchBuild {
                prompt,
                rejected_report,
                reason_code,
                use_llm,
            } => {
                let params = json!({
                    "prompt": prompt,
                    "rejected_report": rejected_report,
                    "reason_code": reason_code,
                    "use_llm": use_llm,
                });
                if let Err(e) = send_rpc_line(&mut stdin, req_id, "branch_build", params) {
                    let _ = evt_tx.send(RpcEvent::Error(format!("Send error: {e}")));
                    continue;
                }
                handle_build_response(&mut reader, req_id, &evt_tx);
                req_id += 1;
            }
        }
    }

    let _ = child.kill();
    let _ = child.wait();
}

fn handle_build_response(
    reader: &mut BufReader<impl std::io::Read>,
    req_id: u64,
    evt_tx: &Sender<RpcEvent>,
) {
    match wait_rpc_response(reader, req_id, evt_tx) {
        Ok(res) => {
            let Some(rep_val) = res.get("report") else {
                let _ = evt_tx.send(RpcEvent::Error("Missing report in RPC response".into()));
                return;
            };
            match serde_json::from_value::<VerifiedBuildReport>(rep_val.clone()) {
                Ok(report) => {
                    let tool_trace = res
                        .get("tool_trace")
                        .and_then(|v| {
                            serde_json::from_value::<Vec<ToolCallTraceEvent>>(v.clone()).ok()
                        })
                        .unwrap_or_default();
                    let model = res
                        .get("model")
                        .and_then(|v| v.as_str())
                        .unwrap_or("planner")
                        .to_string();
                    let used_live_llm = res
                        .get("used_live_llm")
                        .and_then(|v| v.as_bool())
                        .unwrap_or(false);
                    let assistant_notes = res
                        .get("assistant_notes")
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .to_string();
                    let _ = evt_tx.send(RpcEvent::BuildReady {
                        report: Box::new(report),
                        tool_trace,
                        model,
                        used_live_llm,
                        assistant_notes,
                    });
                }
                Err(e) => {
                    let _ = evt_tx.send(RpcEvent::Error(format!("Report decode error: {e}")));
                }
            }
        }
        Err(e) => {
            let _ = evt_tx.send(RpcEvent::Error(format!("RPC error: {e}")));
        }
    }
}

/// Execute an automated standalone clean-room self-test verifying SQLite graph load + live PoB2 round-trip.
pub fn run_headless_self_test() -> Result<Value> {
    let sidecar_used = find_sidecar_server_binary().map(|p| p.display().to_string());
    let bridge = RpcBridge::spawn();
    let deadline = Instant::now() + Duration::from_secs(90);

    let mut patch_version = String::new();
    let mut passive_nodes = 0usize;
    let mut atlas_nodes = 0usize;
    let mut sent_gen = false;

    while Instant::now() < deadline {
        match bridge.evt_rx.recv_timeout(Duration::from_millis(250)) {
            Ok(RpcEvent::ServerReady {
                patch_version: pv, ..
            }) => {
                patch_version = pv;
            }
            Ok(RpcEvent::BundleLoaded(bundle)) => {
                if !bundle.passive_nodes.is_empty() && !sent_gen {
                    passive_nodes = bundle.passive_nodes.len();
                    atlas_nodes = bundle.atlas_nodes.len();
                    sent_gen = true;
                    bridge.cmd_tx.send(RpcCommand::GenerateBuild {
                        prompt: "Mercenary stat-stacking with Quarterstaff".into(),
                        use_llm: false,
                    })?;
                }
            }
            Ok(RpcEvent::BuildReady { report, .. }) => {
                let _ = bridge.cmd_tx.send(RpcCommand::Shutdown);
                let rare_crafts = report
                    .spec
                    .items
                    .iter()
                    .filter(|it| {
                        it.crafting_plan
                            .as_ref()
                            .map_or(false, |cp| !cp.steps.is_empty())
                    })
                    .count();
                if !report.passed_verification || report.max_stat_drift_pct > 1e-6 {
                    return Err(anyhow!(
                        "PoB2 verification failed: passed={}, drift={}",
                        report.passed_verification,
                        report.max_stat_drift_pct
                    ));
                }
                return Ok(json!({
                    "self_test_ok": true,
                    "sidecar_binary": sidecar_used,
                    "patch_version": patch_version,
                    "passive_nodes": passive_nodes,
                    "atlas_nodes": atlas_nodes,
                    "build_title": report.spec.title,
                    "combined_dps": report.eval_result.combined_dps,
                    "total_ehp": report.eval_result.total_ehp,
                    "max_stat_drift_pct": report.max_stat_drift_pct,
                    "rare_items_with_crafting_plan": rare_crafts,
                }));
            }
            Ok(RpcEvent::Error(e)) => {
                let _ = bridge.cmd_tx.send(RpcCommand::Shutdown);
                return Err(anyhow!("RPC self-test error: {e}"));
            }
            _ => {}
        }
    }
    let _ = bridge.cmd_tx.send(RpcCommand::Shutdown);
    Err(anyhow!("Standalone self-test timed out after 90s"))
}
