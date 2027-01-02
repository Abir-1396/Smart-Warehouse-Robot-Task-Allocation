import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from config import settings
from core.simulator import Simulation
from visualization import ui
from visualization.animation import DEFAULT_SPEED, SPEEDS, Animation, next_speed
from visualization.ui import App


def simulation():
    """Robot 1 drives two cells right and one down; Robot 2 waits a step, then moves."""
    return Simulation(
        timeline={1: [(0, 0), (0, 1), (0, 2), (1, 2)], 2: [(3, 3), (3, 3), (2, 3), (2, 3)]},
        finish={1: 3, 2: 2}, pickups={7: 2, 8: 3}, total_distance=4, makespan=3,
        waits=1, reroutes=0, completed=True)


@pytest.fixture
def app():
    pygame.init()
    pygame.display.set_mode(settings.WINDOW_SIZE)
    yield App()
    pygame.quit()


def click(app, label, seconds=0.0):
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=app.button(label).rect.center, button=1))
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=app.button(label).rect.center, button=1))
    app.update(seconds)


def test_starts_paused_on_step_zero():
    a = Animation(simulation())
    assert (a.time, a.step, a.last, a.playing, a.speed) == (0.0, 0, 3, False, DEFAULT_SPEED)
    a.update(1.0)
    assert a.time == 0.0                               # the clock only runs while playing
    assert a.positions() == {1: (0, 0), 2: (3, 3)}


def test_play_advances_by_speed_and_pause_holds():
    a = Animation(simulation(), speed=2)
    a.play()
    a.update(0.25)                                     # 0.25 s at 2 steps per second
    assert a.time == pytest.approx(0.5) and a.step == 0
    a.pause()
    a.update(5.0)
    assert a.time == pytest.approx(0.5)
    a.play()
    a.update(0.5)
    assert a.time == pytest.approx(1.5) and a.step == 1


def test_positions_blend_between_steps_and_waiting_robot_stays():
    a = Animation(simulation(), speed=1)
    a.play()
    a.update(0.5)
    assert a.positions() == {1: (0, 0.5), 2: (3, 3)}
    a.update(1.0)                                      # time 1.5: robot 2 is now moving up
    assert a.positions() == {1: (0, 1.5), 2: (2.5, 3)}


def test_stops_on_the_last_step_and_play_starts_over():
    a = Animation(simulation(), speed=32)
    a.play()
    a.update(10.0)
    assert (a.time, a.finished, a.playing) == (3.0, True, False)
    assert a.positions() == {1: (1, 2), 2: (2, 3)}
    a.play()
    assert (a.time, a.playing) == (0.0, True)


def test_reset_returns_to_the_start():
    a = Animation(simulation())
    a.play()
    a.update(0.2)
    a.reset()
    assert (a.time, a.playing) == (0.0, False)
    assert a.positions() == {1: (0, 0), 2: (3, 3)}


def test_tasks_count_as_collected_from_their_pickup_step():
    a = Animation(simulation(), speed=1)
    a.play()
    a.update(1.9)
    assert a.collected() == set()
    a.update(0.1)
    assert a.collected() == {7}
    a.update(5.0)
    assert a.collected() == {7, 8}


def test_speed_steps_stay_inside_the_allowed_range():
    assert next_speed(8, 1) == 16 and next_speed(8, -1) == 4
    assert next_speed(SPEEDS[-1], 1) == SPEEDS[-1] and next_speed(SPEEDS[0], -1) == SPEEDS[0]


def test_nothing_to_play_for_a_run_that_did_not_complete():
    stuck = Simulation({1: [(0, 0)]}, {}, {}, 0, 0, 0, 0, False)
    a = Animation(stuck)
    a.play()
    assert not a.playing and a.positions() == {1: (0, 0)}


# ---- the controls in the interface ----

def test_playback_controls_need_a_run_first(app):
    click(app, "Play")
    assert app.animation is None and app.alert


def test_run_then_play_pause_restart(app):
    click(app, "Medium")
    click(app, "Run")
    expected = app.results["Greedy"].simulation
    assert app.animation.simulation is expected and not app.animation.playing
    click(app, "Play")
    app.update(1.0)
    assert app.animation.playing and app.animation.time == pytest.approx(DEFAULT_SPEED)
    moving = app.animation.positions()
    assert moving == {r: expected.timeline[r][DEFAULT_SPEED] for r in expected.timeline}
    click(app, "Pause")
    app.update(1.0)
    assert not app.animation.playing and app.animation.positions() == moving
    click(app, "Restart")
    assert app.animation.time == 0.0
    assert app.animation.positions() == {i: cell for i, cell in enumerate(app.robots, 1)}


def test_speed_buttons_apply_now_and_to_later_runs(app):
    click(app, "Faster")
    click(app, "Faster")
    assert app.speed == 32
    click(app, "Run")
    assert app.animation.speed == 32
    click(app, "Slower")
    assert app.speed == app.animation.speed == 16


def test_switching_algorithm_shows_that_algorithms_run(app):
    click(app, "Compare")
    click(app, "Results")
    for name in ("Hill Climbing", "Simulated Annealing", "Greedy"):
        click(app, name)
        assert app.animation.simulation is app.results[name].simulation
        assert app.animation.time == 0.0


def test_editing_the_layout_ends_the_playback(app):
    click(app, "Run")
    click(app, "Play")
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=app.cell_rect((0, 0)).center, button=1))
    assert app.animation is None


def test_robots_are_drawn_where_the_simulation_puts_them(app):
    screen = pygame.display.get_surface()
    click(app, "Run")
    click(app, "Play")
    app.animation.time = float(app.animation.last)     # jump to the final step
    app.draw(screen)
    start = app.cell_rect(app.robots[0]).center
    assert screen.get_at(start)[:3] == ui.CELL         # robot 1 has left its start cell
    assert app.animation.collected() == set(range(1, len(app.tasks) + 1))
