"""Shared project settings. Grid coordinates are always (row, column)."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Scenario:
    name: str
    rows: int
    cols: int
    robots: int
    tasks: int


SCENARIOS = {
    "small": Scenario("Small", 10, 10, 2, 5),
    "medium": Scenario("Medium", 20, 20, 4, 20),
    "large": Scenario("Large", 30, 30, 6, 50),
}

DEFAULT_SEED = 42
WINDOW_SIZE = (1020, 680)  # 640 px grid + 320 px side panel
WINDOW_TITLE = "Smart Warehouse Robot & Task Allocation"
FPS = 30

# Items one robot can carry before it must return to the drop-off.
ROBOT_CAPACITY = 3

# Saved charts and experiment files go here; the folder's contents are not committed.
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
