//! Typed data models and contiguous spatial graph index for Craft2Exile GPUI.

use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ModSelection {
    pub mod_id: String,
    #[serde(default)]
    pub tier: Option<i32>,
    #[serde(default)]
    pub roll_fraction: f64,
    #[serde(default)]
    pub rendered_text: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct CraftingStepSpec {
    pub step_num: i32,
    #[serde(default)]
    pub phase: String,
    #[serde(default)]
    pub action_label: String,
    #[serde(default)]
    pub currencies_used: Vec<String>,
    #[serde(default)]
    pub omen_used: Option<String>,
    #[serde(default)]
    pub target_mod_id: Option<String>,
    #[serde(default)]
    pub target_stat_text: String,
    #[serde(default)]
    pub pool_weight_num: i64,
    #[serde(default)]
    pub pool_weight_den: i64,
    #[serde(default)]
    pub success_prob: f64,
    #[serde(default)]
    pub expected_attempts: f64,
    #[serde(default)]
    pub p90_attempts: i64,
    #[serde(default)]
    pub rule_note: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ItemCraftingPlan {
    #[serde(default)]
    pub patch_version: String,
    #[serde(default)]
    pub crafted_slot_used: bool,
    #[serde(default)]
    pub whittling_lowest_req_level: Option<i32>,
    #[serde(default)]
    pub whittling_warning: Option<String>,
    #[serde(default)]
    pub steps: Vec<CraftingStepSpec>,
    #[serde(default)]
    pub recommended_runes: Vec<String>,
    #[serde(default)]
    pub verisium_option: Option<String>,
    #[serde(default)]
    pub emotion_instill_option: Option<String>,
    #[serde(default)]
    pub total_currency_budget: HashMap<String, i64>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ItemSpec {
    pub slot: String,
    pub rarity: String,
    pub name: String,
    pub base_name: String,
    #[serde(default)]
    pub item_level: i32,
    #[serde(default)]
    pub quality: i32,
    #[serde(default)]
    pub prefixes: Vec<ModSelection>,
    #[serde(default)]
    pub suffixes: Vec<ModSelection>,
    #[serde(default)]
    pub implicits: Vec<String>,
    #[serde(default)]
    pub runes: Vec<String>,
    #[serde(default)]
    pub crafting_plan: Option<ItemCraftingPlan>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct GemSelection {
    pub gem_id: String,
    pub name: String,
    pub kind: String,
    #[serde(default)]
    pub level: i32,
    #[serde(default)]
    pub quality: i32,
    #[serde(default = "default_true")]
    pub enabled: bool,
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct GemGroupSpec {
    pub label: String,
    pub active_gem: GemSelection,
    #[serde(default)]
    pub supports: Vec<GemSelection>,
    #[serde(default)]
    pub weapon_set: Option<i32>,
    #[serde(default = "default_true")]
    pub enabled: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct PassiveAllocation {
    pub class_name: String,
    pub ascendancy_name: String,
    #[serde(default)]
    pub node_ids: Vec<i64>,
    #[serde(default)]
    pub ascendancy_node_ids: Vec<i64>,
    #[serde(default)]
    pub weapon_set_1_node_ids: Vec<i64>,
    #[serde(default)]
    pub weapon_set_2_node_ids: Vec<i64>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct AtlasProfile {
    pub strategy_name: String,
    pub rationale: String,
    #[serde(default)]
    pub atlas_node_ids: Vec<i64>,
    #[serde(default)]
    pub atlas_node_names: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct BuildSpec {
    pub build_id: String,
    pub title: String,
    pub patch_version: String,
    pub archetype_summary: String,
    #[serde(default)]
    pub level: i32,
    pub passives: PassiveAllocation,
    #[serde(default)]
    pub items: Vec<ItemSpec>,
    #[serde(default)]
    pub gem_groups: Vec<GemGroupSpec>,
    #[serde(default)]
    pub main_socket_group: i32,
    pub atlas_profile: AtlasProfile,
    #[serde(default)]
    pub scaling_vectors: Vec<String>,
    #[serde(default)]
    pub config_profile: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct PobEvalResult {
    pub patch_version: String,
    pub tree_version: String,
    pub config_profile: String,
    pub combined_dps: f64,
    pub full_dps: f64,
    pub total_dps: f64,
    pub average_damage: f64,
    pub speed: f64,
    pub crit_chance: f64,
    pub crit_multiplier: f64,
    pub life: f64,
    pub energy_shield: f64,
    pub mana: f64,
    pub armour: f64,
    pub evasion: f64,
    pub total_ehp: f64,
    pub phys_max_hit: f64,
    pub fire_max_hit: f64,
    pub cold_max_hit: f64,
    pub lightning_max_hit: f64,
    pub chaos_max_hit: f64,
    pub fire_res: f64,
    pub cold_res: f64,
    pub lightning_res: f64,
    pub chaos_res: f64,
    pub str_total: f64,
    pub dex_total: f64,
    pub int_total: f64,
    pub str_req: f64,
    pub dex_req: f64,
    pub int_req: f64,
    pub spirit_total: f64,
    pub spirit_unreserved: f64,
    #[serde(default)]
    pub life_regen: f64,
    #[serde(default)]
    pub mana_regen: f64,
    #[serde(default)]
    pub pob_code: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct AblationDelta {
    pub target_type: String,
    pub target_id: String,
    pub target_name: String,
    pub dps_delta_pct: f64,
    pub ehp_delta_pct: f64,
    #[serde(default)]
    pub life_delta: f64,
    #[serde(default)]
    pub es_delta: f64,
    #[serde(default)]
    pub spirit_delta: f64,
    pub interpretation: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ConflictAudit {
    #[serde(default)]
    pub synergies: Vec<String>,
    #[serde(default)]
    pub conflicts: Vec<String>,
    #[serde(default)]
    pub bottlenecks: Vec<String>,
    #[serde(default)]
    pub ablations: Vec<AblationDelta>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ValidationViolation {
    pub category: String,
    pub severity: String,
    pub message: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct VerifiedBuildReport {
    pub spec: BuildSpec,
    pub eval_result: PobEvalResult,
    pub round_trip_eval: PobEvalResult,
    pub max_stat_drift_pct: f64,
    #[serde(default)]
    pub violations: Vec<ValidationViolation>,
    pub conflict_audit: ConflictAudit,
    pub passed_verification: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ToolCallTraceEvent {
    pub step: usize,
    pub tool_name: String,
    pub arguments_summary: String,
    pub result_summary: String,
    pub duration_ms: f64,
    pub ok: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct GraphNode {
    pub id: i64,
    pub name: String,
    pub node_type: String,
    #[serde(default)]
    pub ascendancy_name: String,
    #[serde(default)]
    pub category: String,
    pub x: f32,
    pub y: f32,
    #[serde(default)]
    pub stats: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct GraphBundle {
    #[serde(default)]
    pub meta: HashMap<String, String>,
    #[serde(default)]
    pub passive_nodes: Vec<GraphNode>,
    #[serde(default)]
    pub passive_edges: Vec<[i64; 2]>,
    #[serde(default)]
    pub atlas_nodes: Vec<GraphNode>,
    #[serde(default)]
    pub atlas_edges: Vec<[i64; 2]>,
    #[serde(default)]
    pub initial_reports: Vec<VerifiedBuildReport>,
}

/// Contiguous, cache-friendly spatial index for 60/120fps GPUI canvas rendering and hit-testing.
#[derive(Debug, Clone)]
pub struct SpatialGraph {
    pub nodes: Vec<GraphNode>,
    pub id_to_idx: HashMap<i64, usize>,
    pub edges_idx: Vec<(usize, usize)>,
    pub min_x: f32,
    pub max_x: f32,
    pub min_y: f32,
    pub max_y: f32,
}

impl Default for SpatialGraph {
    fn default() -> Self {
        Self {
            nodes: Vec::new(),
            id_to_idx: HashMap::new(),
            edges_idx: Vec::new(),
            min_x: -1000.0,
            max_x: 1000.0,
            min_y: -1000.0,
            max_y: 1000.0,
        }
    }
}

impl SpatialGraph {
    pub fn build(nodes: Vec<GraphNode>, raw_edges: &[[i64; 2]]) -> Self {
        if nodes.is_empty() {
            return Self::default();
        }
        let mut id_to_idx = HashMap::with_capacity(nodes.len());
        let mut min_x = f32::INFINITY;
        let mut max_x = f32::NEG_INFINITY;
        let mut min_y = f32::INFINITY;
        let mut max_y = f32::NEG_INFINITY;

        for (idx, n) in nodes.iter().enumerate() {
            id_to_idx.insert(n.id, idx);
            if n.x.is_finite() && n.y.is_finite() {
                min_x = min_x.min(n.x);
                max_x = max_x.max(n.x);
                min_y = min_y.min(n.y);
                max_y = max_y.max(n.y);
            }
        }
        if !min_x.is_finite() {
            min_x = -1000.0;
            max_x = 1000.0;
            min_y = -1000.0;
            max_y = 1000.0;
        }

        let mut edges_idx = Vec::with_capacity(raw_edges.len());
        for &[src, dst] in raw_edges {
            if let (Some(&si), Some(&di)) = (id_to_idx.get(&src), id_to_idx.get(&dst)) {
                edges_idx.push((si, di));
            }
        }

        Self {
            nodes,
            id_to_idx,
            edges_idx,
            min_x,
            max_x,
            min_y,
            max_y,
        }
    }

    pub fn center(&self) -> (f32, f32) {
        ((self.min_x + self.max_x) * 0.5, (self.min_y + self.max_y) * 0.5)
    }

    pub fn span(&self) -> (f32, f32) {
        (
            (self.max_x - self.min_x).max(1.0),
            (self.max_y - self.min_y).max(1.0),
        )
    }

    /// Center camera on the centroid of allocated nodes if non-empty, else graph center.
    pub fn allocated_centroid(&self, allocated: &HashSet<i64>) -> (f32, f32) {
        let mut sx = 0.0_f64;
        let mut sy = 0.0_f64;
        let mut count = 0usize;
        for &nid in allocated {
            if let Some(&idx) = self.id_to_idx.get(&nid) {
                let n = &self.nodes[idx];
                sx += n.x as f64;
                sy += n.y as f64;
                count += 1;
            }
        }
        if count > 0 {
            ((sx / count as f64) as f32, (sy / count as f64) as f32)
        } else {
            self.center()
        }
    }

    /// Return indices of nodes inside the world-space viewport box `[wx0..wx1, wy0..wy1]`.
    pub fn visible_nodes(&self, wx0: f32, wy0: f32, wx1: f32, wy1: f32) -> Vec<usize> {
        let mut out = Vec::with_capacity(512);
        for (idx, n) in self.nodes.iter().enumerate() {
            if n.node_type == "OnlyImage" {
                continue;
            }
            if n.x >= wx0 && n.x <= wx1 && n.y >= wy0 && n.y <= wy1 {
                out.push(idx);
            }
        }
        out
    }

    /// Nearest-node hit test in world space within `max_dist`.
    pub fn hit_test(&self, wx: f32, wy: f32, max_dist: f32) -> Option<&GraphNode> {
        let max_d2 = max_dist * max_dist;
        let mut best: Option<(f32, &GraphNode)> = None;
        for n in &self.nodes {
            if n.node_type == "OnlyImage" {
                continue;
            }
            let dx = n.x - wx;
            let dy = n.y - wy;
            let d2 = dx * dx + dy * dy;
            if d2 <= max_d2 {
                if best.map_or(true, |(bd2, _)| d2 < bd2) {
                    best = Some((d2, n));
                }
            }
        }
        best.map(|(_, n)| n)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn spatial_graph_culling_and_hit_test() {
        let nodes = vec![
            GraphNode {
                id: 1,
                name: "Start".into(),
                node_type: "ClassStart".into(),
                x: 0.0,
                y: 0.0,
                ..Default::default()
            },
            GraphNode {
                id: 2,
                name: "Beef".into(),
                node_type: "Notable".into(),
                x: 100.0,
                y: -50.0,
                ..Default::default()
            },
            GraphNode {
                id: 3,
                name: "Far".into(),
                node_type: "Normal".into(),
                x: 5000.0,
                y: 5000.0,
                ..Default::default()
            },
        ];
        let edges = vec![[1, 2], [2, 3]];
        let g = SpatialGraph::build(nodes, &edges);
        assert_eq!(g.edges_idx.len(), 2);

        let vis = g.visible_nodes(-200.0, -200.0, 200.0, 200.0);
        assert_eq!(vis.len(), 2);

        let hit = g.hit_test(98.0, -48.0, 10.0).expect("should hit Beef");
        assert_eq!(hit.id, 2);
        assert!(g.hit_test(900.0, 900.0, 10.0).is_none());
    }
}
