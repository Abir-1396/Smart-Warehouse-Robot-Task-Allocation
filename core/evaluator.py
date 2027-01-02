"""Measure every algorithm the same way. Try: python -m core.evaluator

Definitions (one move to an adjacent cell = 1 distance unit = 1 time step):
  total_distance  cells travelled by all robots together.
  makespan        time steps until the last robot finishes, with all robots
                  moving at once. Waiting and collisions are not simulated
                  yet, so this is the longest route.
  cost            total_distance + makespan, the objective the allocators
                  minimise.
  planning_ms     wall-clock milliseconds the algorithm took to produce its
                  plan. Every run starts with an empty path cache, so this
                  includes the algorithm's own A* searches; Hill Climbing and
                  Simulated Annealing also include building their Greedy start.

Distance and makespan are recomputed here from the returned paths, not taken
from the algorithm's own report. Planning time is never part of makespan.
"""
import time
from dataclasses import dataclass

from config.settings import DEFAULT_SEED, ROBOT_CAPACITY
from core.allocator import ALGORITHMS, settings_for
from core.plan import AllocationResult, Planner


@dataclass
class Evaluation:
    algorithm: str
    settings: dict           # everything needed to repeat the run
    total_distance: int
    makespan: int
    cost: int
    planning_ms: float
    assigned: int            # tasks given to a robot
    unreachable: list        # task ids no robot can reach
    history: list            # best cost per iteration; empty for Greedy
    result: AllocationResult


def validate(warehouse, result: AllocationResult, capacity: int = ROBOT_CAPACITY) -> None:
    """Raise ValueError unless the plan is one the robots can really drive."""
    planner = Planner(warehouse, capacity)
    if set(result.sequences) != set(planner.robots):
        raise ValueError("plan needs exactly one task sequence per robot")
    listed = [t for seq in result.sequences.values() for t in seq] + list(result.unreachable)
    if sorted(listed) != sorted(planner.tasks):
        raise ValueError("every task must be assigned once or reported unreachable")

    for robot_id, task_ids in result.sequences.items():
        path = result.paths[robot_id]
        stops = planner.stops(robot_id, task_ids)
        for a, b in zip(path, path[1:]):
            if b not in warehouse.neighbors(a):
                raise ValueError(f"Robot {robot_id} makes an illegal move {a} -> {b}")
        cells = iter(path)  # `stop in cells` consumes the path up to that stop
        if path[0] != stops[0] or path[-1] != stops[-1] or not all(s in cells for s in stops):
            raise ValueError(f"Robot {robot_id} does not visit its stops in order")

    lengths = [len(path) - 1 for path in result.paths.values()]
    if (result.total_distance, result.makespan) != (sum(lengths), max(lengths, default=0)):
        raise ValueError("reported distance or makespan does not match the paths")


def evaluate(algorithm: str, warehouse, seed: int = DEFAULT_SEED, **overrides) -> Evaluation:
    """Run one algorithm on the warehouse and measure its plan."""
    settings = settings_for(algorithm, seed, **overrides)
    started = time.perf_counter()
    result = ALGORITHMS[algorithm](warehouse, Planner(warehouse), **settings)
    planning_ms = (time.perf_counter() - started) * 1000

    validate(warehouse, result)
    lengths = [len(path) - 1 for path in result.paths.values()]
    distance, makespan = sum(lengths), max(lengths, default=0)
    return Evaluation(
        algorithm, settings, distance, makespan, distance + makespan, planning_ms,
        sum(len(seq) for seq in result.sequences.values()),
        list(result.unreachable), list(result.history), result)


def compare(warehouse, algorithms=None, seed: int = DEFAULT_SEED) -> list[Evaluation]:
    """Evaluate several algorithms (default: all) on the same warehouse."""
    return [evaluate(name, warehouse, seed) for name in algorithms or ALGORITHMS]


if __name__ == "__main__":
    from config.settings import SCENARIOS
    from warehouse.generator import generate

    for name in SCENARIOS:
        print(f"\n{name} (seed {DEFAULT_SEED})")
        print(f"  {'algorithm':<20}{'distance':>9}{'makespan':>9}{'cost':>6}{'planning ms':>13}")
        for e in compare(generate(name)):
            print(f"  {e.algorithm:<20}{e.total_distance:>9}{e.makespan:>9}"
                  f"{e.cost:>6}{e.planning_ms:>13.1f}")
