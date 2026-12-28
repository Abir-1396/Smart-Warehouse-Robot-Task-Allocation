"""Warehouse layout with validation."""
from warehouse.entities import Position, Robot, Task


class Warehouse:
    def __init__(self, rows: int, cols: int, shelves, robots, tasks, dropoff: Position):
        self.rows = rows
        self.cols = cols
        self.shelves = frozenset(shelves)
        self.robots: tuple[Robot, ...] = tuple(robots)
        self.tasks: tuple[Task, ...] = tuple(tasks)
        self.dropoff = dropoff
        self.validate()

    def in_bounds(self, pos: Position) -> bool:
        row, col = pos
        return 0 <= row < self.rows and 0 <= col < self.cols

    def is_free(self, pos: Position) -> bool:
        """True if a robot may move through this cell."""
        return self.in_bounds(pos) and pos not in self.shelves

    def neighbors(self, pos: Position) -> list[Position]:
        """Free cells up, down, left and right of pos."""
        row, col = pos
        candidates = [(row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)]
        return [p for p in candidates if self.is_free(p)]

    def validate(self) -> None:
        """Raise ValueError for an invalid layout."""
        if self.rows <= 0 or self.cols <= 0:
            raise ValueError("Grid size must be positive")
        for shelf in self.shelves:
            if not self.in_bounds(shelf):
                raise ValueError(f"Shelf out of bounds: {shelf}")
        for label, items in (("robot", self.robots), ("task", self.tasks)):
            if len({item.id for item in items}) != len(items):
                raise ValueError(f"Duplicate {label} id")

        placed = [("drop-off", self.dropoff)]
        placed += [(f"robot {r.id}", r.start) for r in self.robots]
        placed += [(f"task {t.id}", t.location) for t in self.tasks]
        used = {}
        for name, pos in placed:
            if not self.in_bounds(pos):
                raise ValueError(f"{name} out of bounds: {pos}")
            if pos in self.shelves:
                raise ValueError(f"{name} overlaps a shelf: {pos}")
            if pos in used:
                raise ValueError(f"{name} overlaps {used[pos]}: {pos}")
            used[pos] = name

    def render(self) -> str:
        """Text view: # shelf, R robot, T task, D drop-off, . free."""
        cells = [["#" if (r, c) in self.shelves else "." for c in range(self.cols)]
                 for r in range(self.rows)]
        for symbol, positions in (("R", [r.start for r in self.robots]),
                                  ("T", [t.location for t in self.tasks]),
                                  ("D", [self.dropoff])):
            for row, col in positions:
                cells[row][col] = symbol
        return "\n".join(" ".join(row) for row in cells)
