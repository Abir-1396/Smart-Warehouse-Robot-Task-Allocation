"""One way to run any allocation algorithm by name."""
import inspect

from algorithms.greedy import greedy
from algorithms.hill_climbing import hill_climbing
from algorithms.simulated_annealing import simulated_annealing
from config.settings import DEFAULT_SEED
from core.plan import AllocationResult, Planner

ALGORITHMS = {
    "Greedy": greedy,
    "Hill Climbing": hill_climbing,
    "Simulated Annealing": simulated_annealing,
}
_NOT_SETTINGS = ("warehouse", "planner", "initial")


def settings_for(algorithm: str, seed: int = DEFAULT_SEED, **overrides) -> dict:
    """Every setting the algorithm runs with: its defaults, then overrides.

    `seed` appears only for algorithms that use one (the stochastic ones), so
    the same call works for all of them.
    """
    if algorithm not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm: {algorithm}")
    params = inspect.signature(ALGORITHMS[algorithm]).parameters
    settings = {name: p.default for name, p in params.items() if name not in _NOT_SETTINGS}
    unknown = sorted(set(overrides) - set(settings))
    if unknown:
        raise ValueError(f"{algorithm} has no setting {unknown}")
    if "seed" in settings:
        settings["seed"] = seed
    return {**settings, **overrides}


def allocate(algorithm: str, warehouse, planner: Planner | None = None,
             seed: int = DEFAULT_SEED, **overrides) -> AllocationResult:
    """Run one algorithm and return the standard AllocationResult."""
    settings = settings_for(algorithm, seed, **overrides)
    return ALGORITHMS[algorithm](warehouse, planner, **settings)
