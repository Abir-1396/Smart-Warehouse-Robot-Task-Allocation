"""Time-step simulation of all robots driving their planned routes at once.

Movement model
- Time advances in steps. In one step a robot moves to an adjacent cell or waits.
- Picking up and dropping off take no extra time.

Safety rules, enforced with a reservation table of every (cell, step) in use
- Two robots are never on the same cell at the same step.
- Two robots never swap cells in one step.
- Exception: the drop-off is a station that holds any number of robots, and
  robots that have finished stay docked there.
- A robot without tasks stays parked on its start cell; the others drive around it.
- Robots never enter shelves.

How conflicts are resolved
- Robots are scheduled one at a time in priority order (lower id first).
- A robot drives each leg of its planned route exactly as planned when that
  breaks no rule against the robots scheduled before it.
- Otherwise that leg is re-planned with A* over (cell, step): the robot may
  wait or detour and takes the earliest safe arrival.
- A robot that cannot be scheduled is moved to top priority and scheduling
  starts again. If that does not help, the result has completed = False rather
  than an invented outcome.
"""
import heapq
from collections import deque
from dataclasses import dataclass

from config.settings import ROBOT_CAPACITY
from core.plan import AllocationResult, Planner


@dataclass
class Simulation:
    timeline: dict        # robot id -> position at every step, 0..makespan
    finish: dict          # robot id -> step at which it finished (0 if it has no tasks)
    pickups: dict         # task id -> step at which it was collected
    total_distance: int   # moves actually made by all robots
    makespan: int         # steps until the last robot finished
    waits: int            # steps robots spent waiting for another robot
    reroutes: int         # legs that could not be driven as planned
    completed: bool       # False if no safe schedule was found


def _legs(route, stops):
    """Split a planned route at its stops: [(cells of the leg, task id or None)]."""
    legs, at = [], 0
    for cell, task_id in stops:
        end = route.index(cell, at + 1)
        legs.append((route[at:end + 1], task_id))
        at = end
    return legs


class _Scheduler:
    def __init__(self, warehouse, parked):
        self.warehouse, self.parked = warehouse, parked
        self.reserved = set()    # (cell, step) taken by a scheduled robot
        self.moves = set()       # (from cell, to cell, step the move starts)
        self._distances = {}

    def distances(self, goal):
        """Steps from every cell to `goal`, around shelves and parked robots."""
        if goal not in self._distances:
            dist, queue = {goal: 0}, deque([goal])
            while queue:
                cell = queue.popleft()
                for nxt in self.warehouse.neighbors(cell):
                    if nxt not in dist and nxt not in self.parked:
                        dist[nxt] = dist[cell] + 1
                        queue.append(nxt)
            self._distances[goal] = dist
        return self._distances[goal]

    def allowed(self, cell, nxt, step) -> bool:
        """May a robot on `cell` at `step` be on `nxt` at step + 1?"""
        if nxt in self.parked or (nxt, cell, step) in self.moves:
            return False
        return nxt == self.warehouse.dropoff or (nxt, step + 1) not in self.reserved

    def plan_leg(self, start, step, goal):
        """Earliest safe way from `start` at `step` to `goal`, one cell per step, or None.

        Among equally early arrivals it takes the one with the fewest moves, so a
        robot that has to lose time waits instead of pacing up and down.
        """
        dist = self.distances(goal)
        if start not in dist:
            return None
        horizon = step + dist[start] + 4 * (self.warehouse.rows + self.warehouse.cols)
        queue = [(step + dist[start], dist[start], start, step, 0)]
        fewest = {(start, step): 0}      # moves used to be on a cell at a step
        parent = {(start, step): None}
        while queue:
            _, _, cell, at, moved = heapq.heappop(queue)
            if moved > fewest[(cell, at)]:
                continue
            if cell == goal:
                path, node = [], (cell, at)
                while node:
                    path.append(node[0])
                    node = parent[node]
                return path[::-1]
            if at >= horizon:
                continue
            for nxt in (*self.warehouse.neighbors(cell), cell):  # move, or wait on the cell
                state, cost = (nxt, at + 1), moved + (nxt != cell)
                if nxt in dist and cost < fewest.get(state, cost + 1) and self.allowed(cell, nxt, at):
                    fewest[state], parent[state] = cost, (cell, at)
                    heapq.heappush(queue, (at + 1 + dist[nxt], cost + dist[nxt], nxt, at + 1, cost))
        return None

    def schedule(self, legs):
        """Timed path for one robot, its pickups and re-planned legs; None if impossible."""
        path, pickups, reroutes = [legs[0][0][0]], {}, 0
        for cells, task_id in legs:
            step = len(path) - 1
            as_planned = all(self.allowed(a, b, step + i) for i, (a, b) in enumerate(zip(cells, cells[1:])))
            leg = cells if as_planned else self.plan_leg(cells[0], step, cells[-1])
            if leg is None:
                return None
            reroutes += not as_planned
            path += leg[1:]
            if task_id is not None:
                pickups[task_id] = len(path) - 1
        for step, cell in enumerate(path):
            self.reserved.add((cell, step))
        for step, (a, b) in enumerate(zip(path, path[1:])):
            if a != b:
                self.moves.add((a, b, step))
        return path, pickups, reroutes


def simulate(warehouse, result: AllocationResult, capacity: int = ROBOT_CAPACITY) -> Simulation:
    """Run a valid plan step by step and return what really happens."""
    planner = Planner(warehouse, capacity)
    legs = {}
    for robot_id, task_ids in result.sequences.items():
        cells = planner.stops(robot_id, task_ids)[1:]
        tasks = iter(task_ids)
        stops = [(cell, None if cell == warehouse.dropoff else next(tasks)) for cell in cells]
        legs[robot_id] = _legs(result.paths[robot_id], stops)
    starts = {robot_id: result.paths[robot_id][0] for robot_id in legs}
    parked = {starts[robot_id] for robot_id in legs if not legs[robot_id]}

    order = sorted(robot_id for robot_id in legs if legs[robot_id])
    promoted = set()
    while True:
        scheduler = _Scheduler(warehouse, parked)
        paths, pickups, reroutes, failed = {}, {}, 0, None
        for robot_id in order:
            scheduled = scheduler.schedule(legs[robot_id])
            if scheduled is None:
                failed = robot_id
                break
            paths[robot_id] = scheduled[0]
            pickups.update(scheduled[1])
            reroutes += scheduled[2]
        if failed is None:
            break
        if failed in promoted:  # already tried with top priority: no safe schedule found
            return Simulation({r: [cell] for r, cell in starts.items()}, {}, {}, 0, 0, 0, 0, False)
        promoted.add(failed)
        order.remove(failed)
        order.insert(0, failed)

    makespan = max((len(path) - 1 for path in paths.values()), default=0)
    finish = {robot_id: len(paths[robot_id]) - 1 if robot_id in paths else 0 for robot_id in legs}
    timeline = {robot_id: (paths.get(robot_id) or [starts[robot_id]]) for robot_id in legs}
    timeline = {robot_id: path + [path[-1]] * (makespan + 1 - len(path)) for robot_id, path in timeline.items()}
    stayed = sum(a == b for path in paths.values() for a, b in zip(path, path[1:]))
    moved = sum(len(path) - 1 for path in paths.values()) - stayed
    return Simulation(timeline, finish, pickups, moved, makespan, stayed, reroutes, True)
