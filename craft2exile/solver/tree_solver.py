"""Connected passive skill tree, Ascendancy, Weapon Set, and Atlas graph solver/validator.

Uses networkx to construct and verify legal connected subgraphs from each class's
canonical start node, enforcing exact PoE 2 level/quest passive budgets,
Weapon Set I/II split budgets, the 8-point Ascendancy cap, and strict isolation
of the Atlas Skill Tree from character combat passives.
"""

from __future__ import annotations

from typing import Iterable
import networkx as nx

from craft2exile.schemas import AtlasProfile, PassiveAllocation, ValidationViolation

# PoE 2 campaign/endgame quest passive skill points (24 points from campaign + 99 from level 100 = 123 max).
QUEST_PASSIVE_POINTS = 24
MAX_ASCENDANCY_POINTS = 8
MAX_WEAPON_SET_POINTS = 24


def max_passive_points_for_level(level: int) -> int:
    """Return the exact maximum character passive skill points available at a given level."""
    return max(0, level - 1) + QUEST_PASSIVE_POINTS


class PassiveTreeSolver:
    """Graph solver & validator over PoE 2 Character Passive Tree + Ascendancy + Atlas graphs."""

    def __init__(
        self,
        nodes: dict[int, dict],
        edges: list[tuple[int, int]],
        classes: dict[str, dict],
        ascendancies: dict[str, dict],
        atlas_nodes: dict[int, dict] | None = None,
        atlas_edges: list[tuple[int, int]] | None = None,
    ) -> None:
        self.nodes = nodes
        self.classes = {k.lower(): v for k, v in classes.items()}
        self.ascendancies = {k.lower(): v for k, v in ascendancies.items()}

        # Build main character tree graph (excluding ascendancy-only nodes from main pathing)
        self.main_graph = nx.Graph()
        self.asc_graph = nx.Graph()
        for nid, nd in nodes.items():
            asc = nd.get("ascendancy_name") or ""
            if asc:
                self.asc_graph.add_node(nid, **nd)
            else:
                self.main_graph.add_node(nid, **nd)

        for src, dst in edges:
            if src in self.main_graph and dst in self.main_graph:
                self.main_graph.add_edge(src, dst)
            elif src in self.asc_graph and dst in self.asc_graph:
                self.asc_graph.add_edge(src, dst)

        # Build strictly separate Atlas Skill Tree graph
        self.atlas_nodes = atlas_nodes or {}
        self.atlas_graph = nx.Graph()
        for nid, nd in self.atlas_nodes.items():
            self.atlas_graph.add_node(nid, **nd)
        for src, dst in (atlas_edges or []):
            if src in self.atlas_graph and dst in self.atlas_graph:
                self.atlas_graph.add_edge(src, dst)

    def get_class_start_node(self, class_name: str) -> int | None:
        cls = self.classes.get(class_name.lower())
        return int(cls["start_node_id"]) if cls and cls.get("start_node_id") is not None else None

    def get_ascendancy_start_node(self, ascendancy_name: str) -> int | None:
        asc = self.ascendancies.get(ascendancy_name.lower())
        return int(asc["start_node_id"]) if asc and asc.get("start_node_id") is not None else None

    def solve_connected_tree(
        self,
        class_name: str,
        target_node_ids: Iterable[int],
        max_points: int,
        exclude_node_ids: set[int] | None = None,
    ) -> list[int]:
        """Connect target notables/keystones to the class root via greedy Steiner shortest-path expansion.

        Never allocates class-start nodes as spent points (the root is free) and guarantees
        that the returned node list forms a single connected component anchored at the class start
        with len(result) <= max_points.
        """
        root = self.get_class_start_node(class_name)
        if root is None or root not in self.main_graph:
            raise ValueError(f"Unknown or unmapped PoE 2 class start node for '{class_name}'")

        exclude = set(exclude_node_ids or ())
        # Avoid traversing through other classes' start nodes or excluded nodes
        other_starts = {
            int(c["start_node_id"])
            for k, c in self.classes.items()
            if k != class_name.lower() and c.get("start_node_id") is not None
        }
        blocked = other_starts | exclude

        # Filter graph view to legal traversable nodes
        valid_nodes = [
            n
            for n in self.main_graph.nodes
            if n == root or (n not in blocked and not self.nodes.get(n, {}).get("is_mastery"))
        ]
        g = self.main_graph.subgraph(valid_nodes)

        allocated: set[int] = {root}
        targets = [int(t) for t in target_node_ids if int(t) in g and int(t) != root]

        # Greedily connect the nearest remaining target to the current allocated tree
        remaining = list(dict.fromkeys(targets))
        while remaining:
            best_target = None
            best_path: list[int] | None = None
            # Multi-source shortest path from current allocated tree
            lengths, paths = nx.multi_source_dijkstra(g, allocated)
            for t in remaining:
                if t in lengths:
                    path = paths[t]
                    if best_path is None or len(path) < len(best_path):
                        best_path = path
                        best_target = t
            if best_target is None or best_path is None:
                break
            new_nodes = [n for n in best_path if n not in allocated]
            if (len(allocated) - 1) + len(new_nodes) <= max_points:
                allocated.update(new_nodes)
            remaining.remove(best_target)

        # Return allocated nodes excluding the free class-start root
        return sorted(n for n in allocated if n != root)

    def solve_ascendancy_tree(
        self,
        ascendancy_name: str,
        target_node_ids: Iterable[int],
        max_points: int = MAX_ASCENDANCY_POINTS,
    ) -> list[int]:
        """Connect Ascendancy notables to the Ascendancy start node within the 8-point cap."""
        root = self.get_ascendancy_start_node(ascendancy_name)
        if root is None or root not in self.asc_graph:
            return []

        asc_nodes = [
            n
            for n, d in self.asc_graph.nodes(data=True)
            if (d.get("ascendancy_name") or "").lower() == ascendancy_name.lower()
        ]
        g = self.asc_graph.subgraph(asc_nodes)
        allocated: set[int] = {root}
        remaining = [int(t) for t in dict.fromkeys(target_node_ids) if int(t) in g and int(t) != root]

        while remaining:
            lengths, paths = nx.multi_source_dijkstra(g, allocated)
            best_target = None
            best_path = None
            for t in remaining:
                if t in lengths:
                    p = paths[t]
                    if best_path is None or len(p) < len(best_path):
                        best_path = p
                        best_target = t
            if best_target is None or best_path is None:
                break
            new_nodes = [n for n in best_path if n not in allocated]
            if (len(allocated) - 1) + len(new_nodes) <= max_points:
                allocated.update(new_nodes)
            remaining.remove(best_target)

        return sorted(n for n in allocated if n != root)

    def validate_allocation(
        self,
        allocation: PassiveAllocation,
        level: int,
        atlas_profile: AtlasProfile | None = None,
    ) -> list[ValidationViolation]:
        """Validate connectivity, point budgets, Ascendancy cap, Weapon Set splits, and Atlas isolation."""
        violations: list[ValidationViolation] = []

        root = self.get_class_start_node(allocation.class_name)
        if root is None:
            violations.append(
                ValidationViolation(
                    category="passive_tree",
                    severity="error",
                    message=f"Unknown PoE 2 class '{allocation.class_name}'.",
                )
            )
            return violations

        # 1. Check all main nodes exist and are not Ascendancy/Atlas nodes
        unknown_nodes = [nid for nid in allocation.node_ids if nid not in self.nodes]
        if unknown_nodes:
            violations.append(
                ValidationViolation(
                    category="passive_tree",
                    severity="error",
                    message=f"Unknown passive node IDs not in pinned PoE 2 tree: {unknown_nodes[:10]}",
                )
            )
            return violations

        # 2. Check main passive point budget (main + max(ws1, ws2))
        ws1 = set(allocation.weapon_set_1_node_ids)
        ws2 = set(allocation.weapon_set_2_node_ids)
        main_set = set(allocation.node_ids)
        if ws1 & main_set or ws2 & main_set:
            violations.append(
                ValidationViolation(
                    category="weapon_set",
                    severity="error",
                    message="Weapon Set passive nodes must not overlap with always-active main passive nodes.",
                )
            )
        if len(ws1) > MAX_WEAPON_SET_POINTS or len(ws2) > MAX_WEAPON_SET_POINTS:
            violations.append(
                ValidationViolation(
                    category="weapon_set",
                    severity="error",
                    message=(
                        f"Weapon Set point budget exceeded (WS1={len(ws1)}, WS2={len(ws2)}, "
                        f"max={MAX_WEAPON_SET_POINTS})."
                    ),
                )
            )

        max_pts = max_passive_points_for_level(level)
        spent_pts = len(main_set) + max(len(ws1), len(ws2))
        if spent_pts > max_pts:
            violations.append(
                ValidationViolation(
                    category="passive_tree",
                    severity="error",
                    message=f"Passive point budget exceeded: spent {spent_pts} > max {max_pts} for level {level}.",
                )
            )

        # 3. Verify main tree connectivity anchored at class root
        tree_nodes = main_set | {root}
        sub = self.main_graph.subgraph(tree_nodes)
        if root not in sub:
            violations.append(
                ValidationViolation(
                    category="passive_tree",
                    severity="error",
                    message=f"Class start node {root} missing from passive graph.",
                )
            )
        else:
            reachable = nx.node_connected_component(sub, root)
            orphans = sorted(tree_nodes - reachable)
            if orphans:
                violations.append(
                    ValidationViolation(
                        category="passive_tree",
                        severity="error",
                        message=f"Disconnected/orphan passive nodes unreachable from {allocation.class_name} start: {orphans[:10]}",
                    )
                )

        # 4. Verify Weapon Set 1 and Weapon Set 2 each form connected extensions of main tree
        for ws_idx, ws_nodes in ((1, ws1), (2, ws2)):
            if not ws_nodes:
                continue
            ws_sub = self.main_graph.subgraph(tree_nodes | ws_nodes)
            reachable = nx.node_connected_component(ws_sub, root)
            ws_orphans = sorted(ws_nodes - reachable)
            if ws_orphans:
                violations.append(
                    ValidationViolation(
                        category="weapon_set",
                        severity="error",
                        message=f"Weapon Set {ws_idx} nodes disconnected from main tree: {ws_orphans[:10]}",
                    )
                )
            non_eligible = [
                nid
                for nid in ws_nodes
                if not self.nodes.get(nid, {}).get("is_weapon_set_eligible", 1)
            ]
            if non_eligible:
                violations.append(
                    ValidationViolation(
                        category="weapon_set",
                        severity="error",
                        message=f"Weapon Set {ws_idx} contains non-eligible nodes (e.g., Keystones/Jewel sockets): {non_eligible[:10]}",
                    )
                )

        # 5. Verify Ascendancy belongs to class, respects 8-point cap, and is connected to ascendancy start
        asc_meta = self.ascendancies.get(allocation.ascendancy_name.lower())
        if asc_meta is None:
            violations.append(
                ValidationViolation(
                    category="ascendancy",
                    severity="error",
                    message=f"Unknown Ascendancy '{allocation.ascendancy_name}'.",
                )
            )
        else:
            if (asc_meta.get("class_name") or "").lower() != allocation.class_name.lower():
                violations.append(
                    ValidationViolation(
                        category="ascendancy",
                        severity="error",
                        message=(
                            f"Ascendancy '{allocation.ascendancy_name}' belongs to "
                            f"'{asc_meta.get('class_name')}', not '{allocation.class_name}'."
                        ),
                    )
                )
            asc_ids = set(allocation.ascendancy_node_ids)
            if len(asc_ids) > MAX_ASCENDANCY_POINTS:
                violations.append(
                    ValidationViolation(
                        category="ascendancy",
                        severity="error",
                        message=f"Ascendancy point cap exceeded: {len(asc_ids)} > {MAX_ASCENDANCY_POINTS}.",
                    )
                )
            asc_root = self.get_ascendancy_start_node(allocation.ascendancy_name)
            if asc_ids and asc_root is not None:
                asc_sub = self.asc_graph.subgraph(asc_ids | {asc_root})
                if asc_root in asc_sub:
                    asc_reach = nx.node_connected_component(asc_sub, asc_root)
                    asc_orphans = sorted(asc_ids - asc_reach)
                    if asc_orphans:
                        violations.append(
                            ValidationViolation(
                                category="ascendancy",
                                severity="error",
                                message=f"Disconnected Ascendancy nodes: {asc_orphans}",
                            )
                        )

        # 6. Verify Atlas Skill Tree nodes live strictly in atlas_nodes (isolated from character passives)
        if atlas_profile and atlas_profile.atlas_node_ids:
            if self.atlas_nodes:
                bad_atlas = [nid for nid in atlas_profile.atlas_node_ids if nid not in self.atlas_nodes]
                if bad_atlas:
                    violations.append(
                        ValidationViolation(
                            category="passive_tree",
                            severity="error",
                            message=f"Unknown Atlas Skill Tree node IDs: {bad_atlas[:10]}",
                        )
                    )
            overlap = set(atlas_profile.atlas_node_ids) & (main_set | set(allocation.ascendancy_node_ids))
            if overlap:
                violations.append(
                    ValidationViolation(
                        category="passive_tree",
                        severity="error",
                        message=f"Atlas Skill Tree nodes must not be mixed into character passives: {sorted(overlap)}",
                    )
                )

        return violations
