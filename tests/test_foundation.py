import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from config.settings import SCENARIOS
from main import main


def test_scenarios_match_proposal():
    values = {k: (s.rows, s.cols, s.robots, s.tasks) for k, s in SCENARIOS.items()}
    assert values == {
        "small": (10, 10, 2, 5),
        "medium": (20, 20, 4, 20),
        "large": (30, 30, 6, 50),
    }


def test_app_starts_and_stops():
    assert main(max_frames=2) == 2
