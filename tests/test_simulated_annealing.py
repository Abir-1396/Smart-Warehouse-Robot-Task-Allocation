import math
import random

import pytest

from algorithms.greedy import greedy
from algorithms.simulated_annealing import (
    accept, random_neighbour, simulated_annealing, temperature)
from warehouse.entities import Robot, Task
from warehouse.generator import generate
from warehouse.grid import Warehouse


@pytest.mark.parametrize("name", ["small", "medium", "large"])
def test_valid_plan_never_worse_than_greedy(name):
    w = generate(name, 3)
    result = simulated_annealing(w)
    assigned = sorted(t for seq in result.sequences.values() for t in seq)
    assert assigned == [t.id for t in w.tasks]
    for path in result.paths.values():
        assert not set(path) & w.shelves
        assert all(b in w.neighbors(a) for a, b in zip(path, path[1:]))
    lengths = [len(p) - 1 for p in result.paths.values()]
    assert (result.total_distance, result.makespan) == (sum(lengths), max(lengths))
    assert result.history[0] == greedy(w).cost
    assert result.history[-1] == result.cost == sum(lengths) + max(lengths)
    assert all(b <= a for a, b in zip(result.history, result.history[1:]))


def test_temperature_cools_geometrically():
    temps = [temperature(k, 8.0, 0.5) for k in range(4)]
    assert temps == [8.0, 4.0, 2.0, 1.0]
    assert all(temperature(k + 1) < temperature(k) for k in range(100))


def test_better_moves_always_accepted():
    rng = random.Random(0)
    assert all(accept(delta, 0.001, rng) for delta in (-5, 0))


def test_worse_moves_accepted_with_metropolis_probability():
    rng = random.Random(0)
    hot = sum(accept(5, 10.0, rng) for _ in range(10000)) / 10000
    assert hot == pytest.approx(math.exp(-0.5), abs=0.02)
    assert not any(accept(5, 0.01, rng) for _ in range(1000))


def test_stops_at_minimum_temperature_or_iteration_limit():
    w = generate("small")
    # Temperatures 1, 0.5, 0.25, 0.125 run; 0.0625 is below the minimum.
    cooled = simulated_annealing(w, initial_temperature=1.0, cooling_rate=0.5,
                                 min_temperature=0.1)
    assert len(cooled.history) == 5
    assert len(simulated_annealing(w, max_iterations=30).history) == 31
    assert simulated_annealing(w, max_iterations=0).sequences == greedy(w).sequences


def test_same_seed_same_result():
    w = generate("medium")
    assert simulated_annealing(w, seed=7) == simulated_annealing(w, seed=7)
    assert simulated_annealing(w, seed=7).history != simulated_annealing(w, seed=8).history


def test_improves_a_bad_start():
    w = generate("medium", 2)
    bad = {r.id: [] for r in w.robots}
    bad[w.robots[0].id] = [t.id for t in w.tasks]  # one robot does everything
    result = simulated_annealing(w, initial=bad)
    assert result.cost < result.history[0]
    assert sorted(t for seq in result.sequences.values() for t in seq) == sorted(bad[1])


@pytest.mark.parametrize("kwargs", [
    {"initial": {1: [1, 1, 2, 3, 4, 5]}},   # task twice
    {"initial": {1: [1, 2, 3]}},            # tasks missing
    {"initial": {9: [1, 2, 3, 4, 5]}},      # unknown robot
    {"initial_temperature": 0},
    {"cooling_rate": 1.0},
])
def test_invalid_settings_rejected(kwargs):
    with pytest.raises(ValueError):
        simulated_annealing(generate("small"), **kwargs)


def test_random_neighbour_keeps_every_task_exactly_once():
    rng = random.Random(1)
    sequences = {1: [1, 2, 3], 2: [4], 3: []}
    kinds = set()
    for _ in range(500):
        changed = random_neighbour(sequences, rng)
        merged = {**sequences, **changed}
        assert sorted(t for seq in merged.values() for t in seq) == [1, 2, 3, 4]
        kinds.add(tuple(len(merged[r]) for r in (1, 2, 3)))
    assert len(kinds) > 1  # tasks really change robots
    assert sequences == {1: [1, 2, 3], 2: [4], 3: []}  # input untouched
    assert random_neighbour({1: []}, rng) == {}


def test_unreachable_task_is_reported():
    w = Warehouse(3, 3, [(0, 1), (1, 0)], [Robot(1, (2, 0))],
                  [Task(1, (0, 0)), Task(2, (2, 1))], (2, 2))
    result = simulated_annealing(w)
    assert result.unreachable == [1]
    assert result.sequences == {1: [2]}
