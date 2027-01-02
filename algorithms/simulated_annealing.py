"""Simulated Annealing task allocation. Try: python -m algorithms.simulated_annealing"""
import math
import random

from algorithms.greedy import greedy
from config.settings import DEFAULT_SEED
from core.plan import AllocationResult, Planner

# With these defaults the temperature reaches the minimum after 10,594 iterations.
INITIAL_TEMPERATURE = 10.0
COOLING_RATE = 0.9995
MIN_TEMPERATURE = 0.05
MAX_ITERATIONS = 20000


def temperature(iteration: int, initial: float = INITIAL_TEMPERATURE,
                cooling_rate: float = COOLING_RATE) -> float:
    """Geometric cooling: T(k) = initial * cooling_rate ** k."""
    return initial * cooling_rate ** iteration


def accept(delta: float, temp: float, rng: random.Random) -> bool:
    """Metropolis rule. delta = new cost - current cost.

    A move that is not worse is always taken; a worse one is taken with
    probability exp(-delta / temp), so rarely once the temperature is low.
    """
    return delta <= 0 or rng.random() < math.exp(-delta / temp)


def random_neighbour(sequences, rng: random.Random):
    """One random move, as {robot id: new sequence} for the robots that change.

    Half the time two tasks swap places; otherwise one task moves to a random
    position on a random robot. Every task stays assigned exactly once.
    """
    robots = sorted(sequences)
    slots = [(r, i) for r in robots for i in range(len(sequences[r]))]
    if not slots:
        return {}
    r1, i = rng.choice(slots)
    changed = {r1: list(sequences[r1])}
    if rng.random() < 0.5:
        r2, j = rng.choice(slots)
        changed.setdefault(r2, list(sequences[r2]))
        changed[r1][i], changed[r2][j] = changed[r2][j], changed[r1][i]
    else:
        task = changed[r1].pop(i)
        r2 = rng.choice(robots)
        target = changed.setdefault(r2, list(sequences[r2]))
        target.insert(rng.randrange(len(target) + 1), task)
    return changed


def _cost(lengths) -> int:
    """Shared objective: total distance + makespan (see core/plan.py)."""
    return sum(lengths.values()) + max(lengths.values(), default=0)


def simulated_annealing(warehouse, planner: Planner | None = None, initial=None,
                        seed: int = DEFAULT_SEED,
                        initial_temperature: float = INITIAL_TEMPERATURE,
                        cooling_rate: float = COOLING_RATE,
                        min_temperature: float = MIN_TEMPERATURE,
                        max_iterations: int = MAX_ITERATIONS) -> AllocationResult:
    """Simulated annealing on the shared objective.

    Starts from `initial` ({robot id: task ids}, every task exactly once) or,
    by default, from the Greedy allocation. Each iteration tries one random
    neighbour and applies the Metropolis rule at the current temperature.
    Stops when the temperature falls below min_temperature or after
    max_iterations. The same seed always gives the same result.

    Returns the best allocation seen. history[i] is the best cost after i
    iterations; history[0] is the start.
    """
    if initial_temperature <= 0 or not 0 < cooling_rate < 1:
        raise ValueError("need initial_temperature > 0 and 0 < cooling_rate < 1")
    planner = planner or Planner(warehouse)
    if initial is None:
        start = greedy(warehouse, planner)
        sequences, unreachable = start.sequences, start.unreachable
    else:
        sequences = {r: list(initial.get(r, [])) for r in planner.robots}
        assigned = sorted(t for seq in sequences.values() for t in seq)
        if set(initial) - set(planner.robots) or assigned != sorted(planner.tasks):
            raise ValueError("initial must give every task once to known robots")
        unreachable = []
    lengths = {r: planner.route_length(r, seq) for r, seq in sequences.items()}
    if None in lengths.values():
        raise ValueError("initial has an unreachable route")

    rng = random.Random(seed)
    cost = _cost(lengths)
    best_sequences, best_cost = sequences, cost
    history = [cost]
    for iteration in range(max_iterations):
        temp = temperature(iteration, initial_temperature, cooling_rate)
        if temp < min_temperature:
            break
        changed = random_neighbour(sequences, rng)
        new = dict(lengths)
        for robot_id, seq in changed.items():
            new[robot_id] = planner.route_length(robot_id, seq)
        if None not in new.values():  # skip routes a robot cannot drive
            new_cost = _cost(new)
            if accept(new_cost - cost, temp, rng):
                sequences, lengths, cost = {**sequences, **changed}, new, new_cost
                if cost < best_cost:
                    best_sequences, best_cost = sequences, cost
        history.append(best_cost)

    return planner.result("Simulated Annealing", best_sequences, unreachable, history)


if __name__ == "__main__":
    from config.settings import SCENARIOS
    from warehouse.generator import generate

    for name in SCENARIOS:
        r = simulated_annealing(generate(name))
        print(f"\n{name}: greedy cost={r.history[0]} -> simulated annealing cost={r.cost} "
              f"after {len(r.history) - 1} iterations "
              f"(distance={r.total_distance} makespan={r.makespan})")
        for robot_id, tasks in r.sequences.items():
            print(f"  Robot {robot_id}: {tasks}")
