import pytest

from config.settings import SCENARIOS
from warehouse.entities import Robot, Task
from warehouse.generator import _connected, generate
from warehouse.grid import Warehouse


def make(shelves=(), robots=None, tasks=None, dropoff=(4, 4)):
    robots = [Robot(1, (0, 0))] if robots is None else robots
    tasks = [Task(1, (2, 2))] if tasks is None else tasks
    return Warehouse(5, 5, shelves, robots, tasks, dropoff)


@pytest.mark.parametrize("name", SCENARIOS)
def test_generated_sizes_and_counts(name):
    spec = SCENARIOS[name]
    for seed in range(20):
        w = generate(name, seed)
        assert (w.rows, w.cols) == (spec.rows, spec.cols)
        assert (len(w.robots), len(w.tasks)) == (spec.robots, spec.tasks)
        assert _connected(w.rows, w.cols, set(w.shelves))


def test_seed_is_reproducible():
    assert generate("medium", 7).render() == generate("medium", 7).render()
    assert generate("medium", 7).render() != generate("medium", 8).render()


@pytest.mark.parametrize("kwargs", [
    {"shelves": [(0, 0)]},
    {"shelves": [(9, 9)]},
    {"tasks": [Task(1, (0, 0))]},
    {"tasks": [Task(1, (4, 4))]},
    {"tasks": [Task(1, (5, 0))]},
    {"tasks": [Task(1, (1, 1)), Task(1, (2, 2))]},
    {"robots": [Robot(1, (0, 0)), Robot(2, (0, 0))]},
])
def test_invalid_layouts_rejected(kwargs):
    with pytest.raises(ValueError):
        make(**kwargs)


def test_neighbors_skip_shelves_and_edges():
    assert make(shelves=[(0, 1)]).neighbors((0, 0)) == [(1, 0)]
