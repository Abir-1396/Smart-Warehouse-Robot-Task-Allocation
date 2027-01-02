"""Hill Climbing task allocation. Try: python -m algorithms.hill_climbing"""
from algorithms.greedy import greedy
from core.plan import AllocationResult, Planner

MAX_ITERATIONS = 200


def neighbours(sequences):
    """Yield every allocation one move away from `sequences`.

    A move puts one task at another position (on the same or another robot)
    or swaps two tasks. Each neighbour is {robot id: new sequence} for only
    the robots that change, so every task stays assigned exactly once.
    """
    robots = sorted(sequences)
    slots = [(r, i) for r in robots for i in range(len(sequences[r]))]
    for r1, i in slots:
        task = sequences[r1][i]
        rest = sequences[r1][:i] + sequences[r1][i + 1:]
        for r2 in robots:
            base = rest if r2 == r1 else sequences[r2]
            for j in range(len(base) + 1):
                if r2 == r1 and j == i:
                    continue  # back where it started
                moved = base[:j] + [task] + base[j:]
                yield {r1: moved} if r2 == r1 else {r1: rest, r2: moved}
    for n, (r1, i) in enumerate(slots):
        for r2, j in slots[n + 1:]:
            changed = {r1: list(sequences[r1])}
            changed.setdefault(r2, list(sequences[r2]))
            changed[r1][i], changed[r2][j] = changed[r2][j], changed[r1][i]
            yield changed


def _cost(lengths) -> int:
    """Shared objective: total distance + makespan (see core/plan.py)."""
    return sum(lengths.values()) + max(lengths.values(), default=0)


def hill_climbing(warehouse, planner: Planner | None = None, initial=None,
                  max_iterations: int = MAX_ITERATIONS) -> AllocationResult:
    """Steepest-ascent hill climbing on the shared objective.

    Starts from `initial` ({robot id: task ids}, every task exactly once) or,
    by default, from the Greedy allocation. Each iteration scores every
    neighbour and moves to the best one if it lowers the cost. Stops at a
    local optimum (no neighbour is better) or after max_iterations.

    history[i] is the best cost after i iterations; history[0] is the start.
    """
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

    cost = _cost(lengths)
    history = [cost]
    for _ in range(max_iterations):
        best = None
        for changed in neighbours(sequences):
            new = dict(lengths)
            for robot_id, seq in changed.items():
                new[robot_id] = planner.route_length(robot_id, seq)
            if None in new.values():
                continue  # this robot cannot reach that task
            new_cost = _cost(new)
            if new_cost < (best[0] if best else cost):
                best = (new_cost, changed, new)
        if best is None:  # local optimum
            break
        cost, changed, lengths = best
        sequences = {**sequences, **changed}
        history.append(cost)

    return planner.result("Hill Climbing", sequences, unreachable, history)


if __name__ == "__main__":
    from config.settings import SCENARIOS
    from warehouse.generator import generate

    for name in SCENARIOS:
        r = hill_climbing(generate(name))
        print(f"\n{name}: greedy cost={r.history[0]} -> hill climbing cost={r.cost} "
              f"in {len(r.history) - 1} steps "
              f"(distance={r.total_distance} makespan={r.makespan})")
        for robot_id, tasks in r.sequences.items():
            print(f"  Robot {robot_id}: {tasks}")
