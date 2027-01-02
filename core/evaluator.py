"""Measure every algorithm the same way. Try: python -m core.evaluator

Definitions (one move to an adjacent cell = 1 distance unit = 1 time step):
  total_distance  moves made by all robots together when the plan is driven
                  in the simulator, including detours around other robots.
  makespan        simulated time steps until the last robot finishes, with
                  all robots moving at once under the collision rules in
                  core/simulator.py. Waiting for another robot counts.
  cost            total_distance + makespan as measured. The allocators
                  minimise the same sum estimated with no other robot in the
                  way; result.cost and history hold that planning estimate.
  planning_ms     wall-clock milliseconds the algorithm took to produce its
                  plan. Every run starts with an empty path cache, so this
                  includes the algorithm's own A* searches; Hill Climbing and
                  Simulated Annealing also include building their Greedy start.

Every algorithm's plan is checked and then driven by the same simulator.
Planning time is never part of makespan.
"""
import time
from dataclasses import dataclass

from config.settings import DEFAULT_SEED, ROBOT_CAPACITY
from core.allocator import ALGORITHMS, settings_for
from core.plan import AllocationResult, Planner
from core.simulator import Simulation, simulate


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
    history: list            # best planning cost per iteration; empty for Greedy
    result: AllocationResult
    simulation: Simulation   # step-by-step run; completed is False if it found no safe schedule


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
    simulation = simulate(warehouse, result)
    if simulation.completed:
        distance, makespan = simulation.total_distance, simulation.makespan
    else:  # no safe schedule: report the plan's own figures, which ignore waiting
        distance, makespan = result.total_distance, result.makespan
    return Evaluation(
        algorithm, settings, distance, makespan, distance + makespan, planning_ms,
        sum(len(seq) for seq in result.sequences.values()),
        list(result.unreachable), list(result.history), result, simulation)


def compare(warehouse, algorithms=None, seed: int = DEFAULT_SEED) -> list[Evaluation]:
    """Evaluate several algorithms (default: all) on the same warehouse."""
    return [evaluate(name, warehouse, seed) for name in algorithms or ALGORITHMS]


if __name__ == "__main__":
    from config.settings import SCENARIOS
    from warehouse.generator import generate

    for name in SCENARIOS:
        print(f"\n{name} (seed {DEFAULT_SEED})")
        print(f"  {'algorithm':<20}{'distance':>9}{'makespan':>9}{'cost':>6}{'waits':>7}{'planning ms':>13}")
        for e in compare(generate(name)):
            print(f"  {e.algorithm:<20}{e.total_distance:>9}{e.makespan:>9}"
                  f"{e.cost:>6}{e.simulation.waits:>7}{e.planning_ms:>13.1f}")
