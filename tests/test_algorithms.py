import pytest

from algorithms.greedy import greedy
from core.plan import Planner
from warehouse.entities import Robot, Task
from warehouse.generator import generate
from warehouse.grid import Warehouse


@pytest.mark.parametrize("name", ["small", "medium", "large"])
def test_every_task_assigned_once_and_paths_valid(name):
    w = generate(name, 3)
    result = greedy(w)
    assigned = sorted(t for seq in result.sequences.values() for t in seq)
    assert assigned == [t.id for t in w.tasks]
    for path in result.paths.values():
        assert not set(path) & w.shelves
        assert all(b in w.neighbors(a) for a, b in zip(path, path[1:]))
    lengths = [len(p) - 1 for p in result.paths.values()]
    assert (result.total_distance, result.makespan) == (sum(lengths), max(lengths))
    assert result.cost == sum(lengths) + max(lengths)


def test_capacity_forces_return_to_dropoff():
    w = Warehouse(1, 5, [], [Robot(1, (0, 0))],
                  [Task(1, (0, 1)), Task(2, (0, 2))], (0, 4))
    assert Planner(w, capacity=2).route_length(1, [1, 2]) == 4
    assert Planner(w, capacity=1).route_length(1, [1, 2]) == 8


def test_unreachable_task_is_reported():
    w = Warehouse(3, 3, [(0, 1), (1, 0)], [Robot(1, (2, 0))],
                  [Task(1, (0, 0)), Task(2, (2, 1))], (2, 2))
    result = greedy(w)
    assert result.unreachable == [1]
    assert result.sequences == {1: [2]}


def test_same_input_same_output():
    assert greedy(generate("medium")) == greedy(generate("medium"))
