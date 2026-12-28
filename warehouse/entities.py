"""Basic warehouse objects. Positions are (row, column)."""
from dataclasses import dataclass

Position = tuple[int, int]


@dataclass(frozen=True)
class Robot:
    id: int
    start: Position


@dataclass(frozen=True)
class Task:
    id: int
    location: Position
