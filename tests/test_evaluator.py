import pytest

from algorithms.hill_climbing import MAX_ITERATIONS
from core import evaluator
from core.allocator import ALGORITHMS, allocate, settings_for
from core.evaluator import compare, evaluate, validate
from core.plan import AllocationResult
from warehouse.entities import Robot, Task
from warehouse.generator import generate
from warehouse.grid import Warehouse


def corridor():
    """1 x 7 strip: R1 . . D . T1 .  -> pickup at 5, back to drop-off at 3."""
    return Warehouse(1, 7, [], [Robot(1, (0, 0))], [Task(1, (0, 5))], (0, 3))


def corridor_plan(**changes):
    path = [(0, c) for c in (0, 1, 2, 3, 4, 5, 4, 3)]
    fields = dict(algorithm="Test", sequences={1: [1]}, paths={1: path},
                  total_distance=7, makespan=7, cost=14)
    return AllocationResult(**{**fields, **changes})


@pytest.mark.parametrize("name", ALGORITHMS)
def test_every_algorithm_runs_through_one_interface(name):
    result = allocate(name, generate("small"))
    assert isinstance(result, AllocationResult)
    assert result.algorithm == name


def test_settings_record_defaults_seed_and_overrides():
    assert settings_for("Greedy", seed=7) == {}
    assert settings_for("Hill Climbing", seed=7) == {"max_iterations": MAX_ITERATIONS}
    sa = settings_for("Simulated Annealing", seed=7, cooling_rate=0.9)
    assert (sa["seed"], sa["cooling_rate"]) == (7, 0.9)
    assert {"initial_temperature", "min_temperature", "max_iterations"} <= set(sa)
    assert evaluate("Simulated Annealing", generate("small"), seed=7, cooling_rate=0.9).settings == sa


@pytest.mark.parametrize("call", [
    lambda: settings_for("Dijkstra"),
    lambda: settings_for("Greedy", cooling_rate=0.9),
    lambda: evaluate("Dijkstra", generate("small")),
])
def test_unknown_algorithm_or_setting_rejected(call):
    with pytest.raises(ValueError):
        call()


@pytest.mark.parametrize("name", ["small", "medium", "large"])
def test_metrics_come_from_the_simulation(name):
    w = generate(name, 3)
    for e in compare(w):
        timeline = e.simulation.timeline.values()
        moves = sum(a != b for path in timeline for a, b in zip(path, path[1:]))
        assert e.simulation.completed
        assert e.total_distance == moves >= e.result.total_distance
        assert {len(path) - 1 for path in timeline} == {e.makespan}
        assert e.makespan >= e.result.makespan      # waiting can only add time
        assert e.cost == e.total_distance + e.makespan
        assert e.assigned + len(e.unreachable) == len(w.tasks)
        assert e.planning_ms > 0


@pytest.mark.parametrize("name", ALGORITHMS)
def test_known_metrics_on_a_hand_checked_layout(name):
    # R1 T1 . D . T2 R2: each robot takes its near task, 1 step + 2 steps back.
    w = Warehouse(1, 7, [], [Robot(1, (0, 0)), Robot(2, (0, 6))],
                  [Task(1, (0, 1)), Task(2, (0, 5))], (0, 3))
    e = evaluate(name, w)
    assert (e.total_distance, e.makespan, e.cost, e.assigned) == (6, 3, 9, 2)
    assert e.result.sequences == {1: [1], 2: [2]}


def test_planning_time_is_wall_clock_ms_and_separate_from_makespan(monkeypatch):
    w = generate("small")
    normal = evaluate("Greedy", w)
    clock = iter([10.0, 10.25])
    monkeypatch.setattr(evaluator.time, "perf_counter", lambda: next(clock))
    slow = evaluate("Greedy", w)
    assert slow.planning_ms == pytest.approx(250.0)
    assert (slow.makespan, slow.total_distance) == (normal.makespan, normal.total_distance)


def test_every_algorithm_gets_the_same_scenario():
    w = generate("medium", 4)
    before = w.render()
    forward = compare(w)
    backward = compare(w, list(reversed(ALGORITHMS)))
    assert w.render() == before
    assert [e.algorithm for e in forward] == list(ALGORITHMS)
    # Results do not depend on which algorithm ran first.
    assert ({e.algorithm: (e.total_distance, e.makespan) for e in forward}
            == {e.algorithm: (e.total_distance, e.makespan) for e in backward})
    for e in forward:
        assert {r: path[0] for r, path in e.result.paths.items()} == {r.id: r.start for r in w.robots}


def test_convergence_histories_are_kept():
    greedy, hill, annealing = compare(generate("medium"))
    assert greedy.history == []
    for e in (hill, annealing):   # histories track the planning estimate the allocators minimise
        assert e.history[0] == greedy.result.cost
        assert e.history[-1] == e.result.cost <= greedy.result.cost
        assert all(b <= a for a, b in zip(e.history, e.history[1:]))


def test_same_seed_same_metrics():
    w = generate("medium")
    a, b = (evaluate("Simulated Annealing", w, seed=3) for _ in range(2))
    assert (a.result, a.settings) == (b.result, b.settings)


def test_plan_with_no_safe_schedule_is_flagged_not_invented():
    # R1 T1 R2 . D: Robot 1 gets the task and idle Robot 2 is parked on its only way out.
    w = Warehouse(1, 5, [], [Robot(1, (0, 0)), Robot(2, (0, 2))], [Task(1, (0, 1))], (0, 4))
    e = evaluate("Greedy", w)
    assert e.result.sequences == {1: [1], 2: []}
    assert not e.simulation.completed
    assert (e.total_distance, e.makespan) == (e.result.total_distance, e.result.makespan) == (4, 4)


def test_valid_plan_accepted():
    validate(corridor(), corridor_plan())


@pytest.mark.parametrize("changes", [
    {"paths": {1: [(0, 0), (0, 5), (0, 4), (0, 3)]}, "total_distance": 3, "makespan": 3},  # jumps
    {"paths": {1: [(0, 0), (0, 1), (0, 2), (0, 3)]}, "total_distance": 3, "makespan": 3},  # no pickup
    {"paths": {1: [(0, c) for c in range(6)]}, "total_distance": 5, "makespan": 5},        # no drop-off
    {"sequences": {1: [1, 1]}},                       # task twice
    {"sequences": {1: []}},                           # task dropped silently
    {"sequences": {1: [1], 2: []}},                   # robot that does not exist
    {"total_distance": 6},                            # report disagrees with path
    {"makespan": 8},
])
def test_invalid_plans_rejected(changes):
    with pytest.raises(ValueError):
        validate(corridor(), corridor_plan(**changes))


def test_path_through_a_shelf_rejected():
    w = Warehouse(2, 3, [(0, 1)], [Robot(1, (0, 0))], [Task(1, (0, 2))], (1, 2))
    path = [(0, 0), (0, 1), (0, 2), (1, 2)]
    plan = AllocationResult("Test", {1: [1]}, {1: path}, 3, 3, 6)
    with pytest.raises(ValueError, match="illegal move"):
        validate(w, plan)
