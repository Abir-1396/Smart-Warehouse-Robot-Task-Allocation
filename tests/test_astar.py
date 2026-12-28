from collections import deque

import pytest

from algorithms.astar import astar
from warehouse.generator import generate
from warehouse.grid import Warehouse


def empty(shelves=()):
    return Warehouse(5, 5, shelves, [], [], (4, 4))


def bfs_length(w, start, goal):
    """Independent shortest-path check."""
    queue, seen = deque([(start, 0)]), {start}
    while queue:
        pos, dist = queue.popleft()
        if pos == goal:
            return dist
        for nxt in w.neighbors(pos):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, dist + 1))
    return None


def test_straight_path():
    path, cost = astar(empty(), (0, 0), (0, 3))
    assert path == [(0, 0), (0, 1), (0, 2), (0, 3)]
    assert cost == 3


def test_detour_around_shelves():
    w = empty([(0, 2), (1, 2), (2, 2), (3, 2)])
    path, cost = astar(w, (0, 0), (0, 4))
    assert cost == 12
    assert not set(path) & w.shelves


def test_start_equals_goal():
    assert astar(empty(), (2, 2), (2, 2)) == ([(2, 2)], 0)


def test_unreachable():
    assert astar(empty([(0, 1), (1, 0)]), (0, 0), (4, 4)) == (None, None)


def test_shelf_goal_rejected():
    with pytest.raises(ValueError):
        astar(empty([(1, 1)]), (0, 0), (1, 1))


@pytest.mark.parametrize("seed", range(10))
def test_matches_bfs_on_random_layouts(seed):
    w = generate("medium", seed, shelf_density=0.3)
    start = w.robots[0].start
    for task in w.tasks:
        path, cost = astar(w, start, task.location)
        assert cost == bfs_length(w, start, task.location) == len(path) - 1
        assert all(b in w.neighbors(a) for a, b in zip(path, path[1:]))
