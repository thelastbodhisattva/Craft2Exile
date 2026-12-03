"""Independent stochastic Monte Carlo simulator for PoE 2 crafting steps.

Used to cross-verify every analytical probability computed by
`CraftingProbabilitySolver` against 50,000 independent trials sampled directly
from raw item modifier pools (single-draw Omen Exalt/Chaos steps and 3-choice
without-replacement Desecration reveals).
"""

from __future__ import annotations

import bisect
import math
import random
from typing import Iterable, Sequence


def exact_without_replacement_hit_prob(
    pool_weights: Sequence[tuple[str, str, int]],
    target_mod_ids: set[str],
    draws_without_replacement: int = 3,
) -> float:
    """Exact probability of observing >= 1 target mod in k sequential draws without replacement.

    Each element of `pool_weights` is `(mod_id, mod_group, weight)` with `weight > 0`.
    """
    valid = [(mid, grp, int(w)) for mid, grp, w in pool_weights if int(w) > 0]
    if not valid or not target_mod_ids or draws_without_replacement <= 0:
        return 0.0

    k = min(draws_without_replacement, len(valid))
    total_w = sum(w for _, _, w in valid)
    target_w = sum(w for mid, _, w in valid if mid in target_mod_ids)
    if target_w <= 0 or total_w <= 0:
        return 0.0
    if k == 1:
        return min(1.0, target_w / total_w)

    non_targets = [w for mid, _, w in valid if mid not in target_mod_ids]
    if len(non_targets) < k:
        return 1.0

    # Fast exact closed form when all weights are equal (e.g. uniform PoE 2 client pool weights)
    first_w = valid[0][2]
    if all(w == first_w for _, _, w in valid):
        n_total = len(valid)
        n_miss = len(non_targets)
        p_miss = 1.0
        for step in range(k):
            p_miss *= (n_miss - step) / (n_total - step)
        return max(0.0, min(1.0, 1.0 - p_miss))

    # General exact sequential without-replacement miss probability for small k (e.g. k <= 3)
    if k == 2:
        p_miss = 0.0
        for i, wi in enumerate(non_targets):
            rem = total_w - wi
            if rem <= 0:
                continue
            other_non_target_w = (total_w - target_w) - wi
            p_miss += (wi / total_w) * (other_non_target_w / rem)
        return max(0.0, min(1.0, 1.0 - p_miss))

    if k == 3:
        non_target_sum = sum(non_targets)
        p_miss = 0.0
        n_nt = len(non_targets)
        for i in range(n_nt):
            wi = non_targets[i]
            rem1 = total_w - wi
            if rem1 <= 0:
                continue
            p1 = wi / total_w
            for j in range(n_nt):
                if j == i:
                    continue
                wj = non_targets[j]
                rem2 = rem1 - wj
                if rem2 <= 0:
                    continue
                rem_nt = non_target_sum - wi - wj
                if rem_nt > 0:
                    p_miss += p1 * (wj / rem1) * (rem_nt / rem2)
        return max(0.0, min(1.0, 1.0 - p_miss))

    # Fallback recursive exact calculation for larger k (rare)
    raise ValueError(f"Unsupported draws_without_replacement={k} for general unequal weights")


def simulate_crafting_step(
    pool_weights: Sequence[tuple[str, str, int]],
    target_mod_ids: set[str] | Iterable[str],
    n_trials: int = 50_000,
    draws_without_replacement: int = 1,
    seed: int = 42,
) -> float:
    """Estimate hit probability via independent Monte Carlo sampling.

    Args:
        pool_weights: Sequence of `(mod_id, mod_group, weight)` tuples with positive weights.
        target_mod_ids: Set of target mod IDs considered a success.
        n_trials: Number of independent stochastic trials (default 50,000).
        draws_without_replacement: Number of distinct mods drawn per trial (1 for Omen Exalt/Chaos,
            3 for Abyssal Bone Desecration reveal).
        seed: Deterministic RNG seed.

    Returns:
        Empirical probability in `[0.0, 1.0]`.
    """
    targets = set(target_mod_ids)
    valid = [(str(mid), str(grp), int(w)) for mid, grp, w in pool_weights if int(w) > 0]
    if not valid or not targets or n_trials <= 0 or draws_without_replacement <= 0:
        return 0.0

    k = min(int(draws_without_replacement), len(valid))
    rng = random.Random(seed)
    n_items = len(valid)
    is_target = [mid in targets for mid, _, _ in valid]

    # Build cumulative weight table once
    weights = [w for _, _, w in valid]
    cum_weights: list[int] = []
    running = 0
    for w in weights:
        running += w
        cum_weights.append(running)
    total_w = running

    hits = 0
    if k == 1:
        randrange = rng.randrange
        bisect_right = bisect.bisect_right
        for _ in range(n_trials):
            r = randrange(total_w)
            idx = bisect_right(cum_weights, r)
            if is_target[idx]:
                hits += 1
        return hits / n_trials

    # Multi-draw without replacement (e.g. 3-choice Desecration reveal)
    all_equal = all(w == weights[0] for w in weights)
    if all_equal:
        # Uniform sampling without replacement via partial Fisher-Yates / random.sample
        indices = range(n_items)
        sample = rng.sample
        for _ in range(n_trials):
            chosen = sample(indices, k)
            for idx in chosen:
                if is_target[idx]:
                    hits += 1
                    break
        return hits / n_trials

    # General weighted sampling without replacement (rejection on already-picked indices)
    randrange = rng.randrange
    bisect_right = bisect.bisect_right
    for _ in range(n_trials):
        picked: set[int] = set()
        hit = False
        while len(picked) < k:
            r = randrange(total_w)
            idx = bisect_right(cum_weights, r)
            if idx in picked:
                continue
            picked.add(idx)
            if is_target[idx]:
                hit = True
                break
        if hit:
            hits += 1
    return hits / n_trials
