"""Shared route, cost and result definitions used by every allocator.

A robot picks up at most `capacity` tasks in order, returns to the drop-off,
and repeats. Objective = total distance + makespan, where makespan is the
longest robot route (estimated: waiting and collisions are not included).
"""
from dataclasses import dataclass, field

from algorithms.astar import astar
from config.settings import ROBOT_CAPACITY


@dataclass
class AllocationResult:
    algorithm: str
    sequences: dict          # robot id -> ordered task ids
    paths: dict              # robot id -> list of (row, column)
    total_distance: int
    makespan: int
    cost: int
    unreachable: list = field(default_factory=list)  # task ids
    history: list = field(default_factory=list)      # best cost per iteration


class Planner:
    def __init__(self, warehouse, capacity: int = ROBOT_CAPACITY):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.warehouse = warehouse
        self.capacity = capacity
        self.robots = {r.id: r for r in warehouse.robots}
        self.tasks = {t.id: t for t in warehouse.tasks}
        self._cache = {}

    def path(self, a, b):
        """Cached A* (path, distance); (None, None) if unreachable."""
        if (a, b) not in self._cache:
            self._cache[(a, b)] = astar(self.warehouse, a, b)
        return self._cache[(a, b)]

    def stops(self, robot_id, task_ids):
        points = [self.robots[robot_id].start]
        for i, task_id in enumerate(task_ids, start=1):
            points.append(self.tasks[task_id].location)
            if i % self.capacity == 0 or i == len(task_ids):
                points.append(self.warehouse.dropoff)
        return points

    def route_length(self, robot_id, task_ids):
        """Distance of one robot's route, or None if any leg is unreachable."""
        total = 0
        points = self.stops(robot_id, task_ids)
        for a, b in zip(points, points[1:]):
            distance = self.path(a, b)[1]
            if distance is None:
                return None
            total += distance
        return total

    def result(self, algorithm, sequences, unreachable=(), history=()):
        lengths, paths = {}, {}
        for robot_id, task_ids in sequences.items():
            lengths[robot_id] = self.route_length(robot_id, task_ids)
            if lengths[robot_id] is None:
                raise ValueError(f"Robot {robot_id} has an unreachable route")
            route = [self.robots[robot_id].start]
            points = self.stops(robot_id, task_ids)
            for a, b in zip(points, points[1:]):
                route += self.path(a, b)[0][1:]
            paths[robot_id] = route
        total = sum(lengths.values())
        makespan = max(lengths.values(), default=0)
        return AllocationResult(
            algorithm, {k: list(v) for k, v in sequences.items()}, paths,
            total, makespan, total + makespan, list(unreachable), list(history))
