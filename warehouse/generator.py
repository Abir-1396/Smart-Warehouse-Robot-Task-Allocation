"""Seeded random warehouse layouts. Try: python -m warehouse.generator"""
import random

from config.settings import DEFAULT_SEED, SCENARIOS
from warehouse.entities import Robot, Task
from warehouse.grid import Warehouse

SHELF_DENSITY = 0.2
MAX_ATTEMPTS = 1000


def _connected(rows, cols, shelves) -> bool:
    """True if every free cell can be reached from every other free cell."""
    free = {(r, c) for r in range(rows) for c in range(cols)} - shelves
    if not free:
        return False
    stack = [min(free)]
    seen = set(stack)
    while stack:
        r, c = stack.pop()
        for nxt in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if nxt in free and nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return len(seen) == len(free)


def generate(scenario: str, seed: int = DEFAULT_SEED,
             shelf_density: float = SHELF_DENSITY) -> Warehouse:
    """Same scenario, seed and density always give the same warehouse."""
    spec = SCENARIOS[scenario]
    if not 0 <= shelf_density < 1:
        raise ValueError("shelf_density must be in [0, 1)")
    rng = random.Random(seed)
    cells = [(r, c) for r in range(spec.rows) for c in range(spec.cols)]
    shelf_count = int(len(cells) * shelf_density)
    needed = spec.robots + spec.tasks + 1
    if len(cells) - shelf_count < needed:
        raise ValueError("Not enough free cells for robots, tasks and drop-off")

    for _ in range(MAX_ATTEMPTS):
        shelves = set(rng.sample(cells, shelf_count))
        if not _connected(spec.rows, spec.cols, shelves):
            continue
        spots = rng.sample([p for p in cells if p not in shelves], needed)
        robots = [Robot(i + 1, p) for i, p in enumerate(spots[:spec.robots])]
        tasks = [Task(i + 1, p) for i, p in enumerate(spots[spec.robots:-1])]
        return Warehouse(spec.rows, spec.cols, shelves, robots, tasks, spots[-1])
    raise ValueError("Could not generate a connected layout; lower shelf_density")


if __name__ == "__main__":
    for name in SCENARIOS:
        print(f"\n{name} (seed {DEFAULT_SEED})")
        print(generate(name).render())
