"""A* shortest path on the warehouse grid. Try: python -m algorithms.astar"""
import heapq

from warehouse.entities import Position
from warehouse.grid import Warehouse


def manhattan(a: Position, b: Position) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(warehouse: Warehouse, start: Position, goal: Position):
    """Return (path, cost). path includes start and goal.

    Returns (None, None) if the goal cannot be reached.
    """
    for name, pos in (("start", start), ("goal", goal)):
        if not warehouse.is_free(pos):
            raise ValueError(f"{name} is not a free cell: {pos}")

    # Queue entries: (f = g + h, h, position). Smaller h breaks ties.
    queue = [(manhattan(start, goal), manhattan(start, goal), start)]
    cost = {start: 0}
    parent = {}
    closed = set()

    while queue:
        _, _, current = heapq.heappop(queue)
        if current == goal:
            path = [current]
            while current in parent:
                current = parent[current]
                path.append(current)
            path.reverse()
            return path, cost[goal]
        if current in closed:
            continue
        closed.add(current)
        for nxt in warehouse.neighbors(current):
            new_cost = cost[current] + 1
            if new_cost < cost.get(nxt, float("inf")):
                cost[nxt] = new_cost
                parent[nxt] = current
                h = manhattan(nxt, goal)
                heapq.heappush(queue, (new_cost + h, h, nxt))
    return None, None


if __name__ == "__main__":
    from warehouse.generator import generate

    w = generate("small")
    start, goal = w.robots[0].start, w.tasks[0].location
    path, steps = astar(w, start, goal)
    rows = [line.split() for line in w.render().splitlines()]
    for r, c in path[1:-1]:
        rows[r][c] = "*"
    print(f"Robot 1 {start} -> Task 1 {goal}: {steps} steps")
    print("\n".join(" ".join(row) for row in rows))
