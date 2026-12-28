"""Greedy task allocation. Try: python -m algorithms.greedy"""
from core.plan import AllocationResult, Planner


def greedy(warehouse, planner: Planner | None = None) -> AllocationResult:
    """Repeatedly add the (robot, task) pair that raises the objective least.

    Ties go to the lower added distance, then lower robot id, then task id.
    """
    planner = planner or Planner(warehouse)
    sequences = {robot_id: [] for robot_id in planner.robots}
    lengths = {robot_id: 0 for robot_id in planner.robots}
    remaining = set(planner.tasks)

    while remaining:
        best = None
        total = sum(lengths.values())
        for robot_id in sorted(sequences):
            for task_id in sorted(remaining):
                length = planner.route_length(robot_id, sequences[robot_id] + [task_id])
                if length is None:
                    continue
                added = length - lengths[robot_id]
                longest = max(length, *(v for k, v in lengths.items() if k != robot_id), 0)
                key = (total + added + longest, added, robot_id, task_id)
                if best is None or key < best[0]:
                    best = (key, length)
        if best is None:  # no robot can serve any remaining task
            break
        (_, _, robot_id, task_id), length = best
        sequences[robot_id].append(task_id)
        lengths[robot_id] = length
        remaining.remove(task_id)

    return planner.result("Greedy", sequences, unreachable=sorted(remaining))


if __name__ == "__main__":
    from config.settings import SCENARIOS
    from warehouse.generator import generate

    for name in SCENARIOS:
        r = greedy(generate(name))
        print(f"\n{name}: distance={r.total_distance} makespan={r.makespan} cost={r.cost}")
        for robot_id, tasks in r.sequences.items():
            print(f"  Robot {robot_id}: {tasks}")
