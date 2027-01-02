import pytest

from algorithms.greedy import greedy
from algorithms.hill_climbing import hill_climbing, neighbours
from core.plan import Planner
from warehouse.entities import Robot, Task
from warehouse.generator import generate
from warehouse.grid import Warehouse


def cost_of(planner, sequences):
    lengths = [planner.route_length(r, seq) for r, seq in sequences.items()]
    return sum(lengths) + max(lengths)


@pytest.mark.parametrize("name", ["small", "medium", "large"])
def test_valid_plan_never_worse_than_greedy(name):
    w = generate(name, 3)
    result = hill_climbing(w)
    assigned = sorted(t for seq in result.sequences.values() for t in seq)
    assert assigned == [t.id for t in w.tasks]
    for path in result.paths.values():
        assert not set(path) & w.shelves
        assert all(b in w.neighbors(a) for a, b in zip(path, path[1:]))
    lengths = [len(p) - 1 for p in result.paths.values()]
    assert (result.total_distance, result.makespan) == (sum(lengths), max(lengths))
    assert result.history[0] == greedy(w).cost
    assert result.history[-1] == result.cost == sum(lengths) + max(lengths)


@pytest.mark.parametrize("name", ["small", "medium"])
def test_history_strictly_improves_and_ends_at_local_optimum(name):
    w = generate(name, 5)
    planner = Planner(w)
    result = hill_climbing(w, planner)
    assert all(b < a for a, b in zip(result.history, result.history[1:]))
    for changed in neighbours(result.sequences):
        assert cost_of(planner, {**result.sequences, **changed}) >= result.cost


def test_iteration_limit_stops_early():
    w = generate("medium", 1)
    full = hill_climbing(w)
    assert len(full.history) > 2  # this layout needs several steps
    assert hill_climbing(w, max_iterations=0).sequences == greedy(w).sequences
    limited = hill_climbing(w, max_iterations=1)
    assert limited.history == full.history[:2]


def test_improves_a_bad_start():
    w = generate("medium", 2)
    bad = {r.id: [] for r in w.robots}
    bad[w.robots[0].id] = [t.id for t in w.tasks]  # one robot does everything
    result = hill_climbing(w, initial=bad)
    assert result.cost < result.history[0]
    assert sorted(t for seq in result.sequences.values() for t in seq) == sorted(bad[1])


@pytest.mark.parametrize("initial", [
    {1: [1, 1, 2, 3, 4, 5]},    # task twice
    {1: [1, 2, 3]},             # tasks missing
    {9: [1, 2, 3, 4, 5]},       # unknown robot
])
def test_invalid_start_rejected(initial):
    with pytest.raises(ValueError):
        hill_climbing(generate("small"), initial=initial)


def test_neighbours_keep_every_task_exactly_once():
    sequences = {1: [1, 2, 3], 2: [4], 3: []}
    found = list(neighbours(sequences))
    assert found
    for changed in found:
        merged = {**sequences, **changed}
        assert sorted(t for seq in merged.values() for t in seq) == [1, 2, 3, 4]
        assert merged != sequences
    assert sequences == {1: [1, 2, 3], 2: [4], 3: []}  # input untouched


def test_unreachable_task_is_reported():
    w = Warehouse(3, 3, [(0, 1), (1, 0)], [Robot(1, (2, 0))],
                  [Task(1, (0, 0)), Task(2, (2, 1))], (2, 2))
    result = hill_climbing(w)
    assert result.unreachable == [1]
    assert result.sequences == {1: [2]}


def test_same_input_same_output():
    assert hill_climbing(generate("medium")) == hill_climbing(generate("medium"))
