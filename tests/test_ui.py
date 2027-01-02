import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from config import settings
from config.settings import DEFAULT_SEED
from core.allocator import ALGORITHMS
from core.evaluator import evaluate
from visualization import ui
from visualization.ui import App
from warehouse.generator import generate


@pytest.fixture
def screen():
    pygame.init()
    yield pygame.display.set_mode(settings.WINDOW_SIZE)
    pygame.quit()


@pytest.fixture
def app(screen):
    return App()


def mouse(app, kind, pos, button=1):
    app.handle_event(pygame.event.Event(kind, pos=pos, button=button, buttons=(1, 0, 0)))


def click(app, label):
    """Click a panel button, then let the app run anything it queued."""
    mouse(app, pygame.MOUSEBUTTONDOWN, app.button(label).rect.center)
    mouse(app, pygame.MOUSEBUTTONUP, app.button(label).rect.center)
    app.update()


def click_cell(app, cell, button=1):
    mouse(app, pygame.MOUSEBUTTONDOWN, app.cell_rect(cell).center, button)
    mouse(app, pygame.MOUSEBUTTONUP, app.cell_rect(cell).center, button)


def layout(app):
    return app.rows, app.cols, set(app.shelves), list(app.robots), list(app.tasks), app.dropoff


def layout_of(warehouse):
    return (warehouse.rows, warehouse.cols, set(warehouse.shelves), [r.start for r in warehouse.robots],
            [t.location for t in warehouse.tasks], warehouse.dropoff)


def test_starts_with_the_seeded_small_layout(app):
    assert layout(app) == layout_of(generate("small", DEFAULT_SEED))
    assert app.to_warehouse().render() == generate("small", DEFAULT_SEED).render()


@pytest.mark.parametrize("label, key", [("Small", "small"), ("Medium", "medium"), ("Large", "large")])
def test_scenario_buttons_generate_that_size(app, label, key):
    click(app, label)
    assert layout(app) == layout_of(generate(key, DEFAULT_SEED))


def test_seed_buttons_and_generate_are_reproducible(app):
    click(app, "+")
    click(app, "+")
    click(app, "-")
    assert app.seed == DEFAULT_SEED + 1
    assert layout(app) == layout_of(generate("small", DEFAULT_SEED))  # not regenerated yet
    click(app, "Generate")
    assert layout(app) == layout_of(generate("small", DEFAULT_SEED + 1))
    for _ in range(DEFAULT_SEED + 5):
        click(app, "-")
    assert app.seed == 0  # never negative


def test_every_pixel_maps_back_to_its_cell(app):
    for label in ("Small", "Medium", "Large"):
        click(app, label)
        for cell in ((0, 0), (3, 7), (app.rows - 1, app.cols - 1)):
            rect = app.cell_rect(cell)
            assert app.cell_at(rect.center) == app.cell_at(rect.topleft) == cell
    assert app.cell_at(app.panel.center) is None
    assert app.cell_at((0, 0)) is None


def test_place_and_remove_objects_with_the_mouse(app):
    click(app, "Clear")
    assert layout(app)[2:] == (set(), [], [], None)
    for tool, cell in (("Shelf", (1, 1)), ("Robot", (2, 2)), ("Task", (3, 3)), ("Drop-off", (4, 4))):
        click(app, tool)
        click_cell(app, cell)
        assert app.at(cell) == tool
    assert layout(app)[2:] == ({(1, 1)}, [(2, 2)], [(3, 3)], (4, 4))

    click_cell(app, (5, 5))                  # a second drop-off moves the only one
    assert (app.dropoff, app.at((4, 4))) == ((5, 5), None)
    click(app, "Task")
    click_cell(app, (1, 1))                  # placing replaces what was there
    assert app.at((1, 1)) == "Task" and (1, 1) not in app.shelves
    click_cell(app, (1, 1))                  # clicking the same object again removes it
    assert app.at((1, 1)) is None
    click_cell(app, (2, 2), button=3)        # right click erases
    assert app.robots == []
    click(app, "Erase")
    click_cell(app, (3, 3))
    assert app.tasks == []
    app.to_warehouse()                       # the editor never builds an invalid layout


def test_dragging_paints_and_erases_shelves(app):
    click(app, "Clear")
    click(app, "Robot")
    click_cell(app, (0, 2))
    click(app, "Shelf")
    mouse(app, pygame.MOUSEBUTTONDOWN, app.cell_rect((0, 0)).center)
    for col in range(1, 5):
        mouse(app, pygame.MOUSEMOTION, app.cell_rect((0, col)).center)
    mouse(app, pygame.MOUSEBUTTONUP, app.cell_rect((0, 4)).center)
    assert app.shelves == {(0, 0), (0, 1), (0, 3), (0, 4)}   # the robot is not painted over
    mouse(app, pygame.MOUSEMOTION, app.cell_rect((1, 0)).center)
    assert (1, 0) not in app.shelves                          # nothing happens once released

    mouse(app, pygame.MOUSEBUTTONDOWN, app.cell_rect((0, 0)).center, button=3)
    for col in range(1, 5):
        mouse(app, pygame.MOUSEMOTION, app.cell_rect((0, col)).center)
    mouse(app, pygame.MOUSEBUTTONUP, app.cell_rect((0, 4)).center, button=3)
    assert (app.shelves, app.robots) == (set(), [])


@pytest.mark.parametrize("name", ALGORITHMS)
def test_run_shows_the_real_backend_result(app, name):
    click(app, "Medium")
    click(app, name)
    click(app, "Run")
    shown, expected = app.results[name], evaluate(name, generate("medium", DEFAULT_SEED), DEFAULT_SEED)
    assert list(app.results) == [name]
    assert (shown.total_distance, shown.makespan, shown.cost) == \
           (expected.total_distance, expected.makespan, expected.cost)
    assert shown.result.sequences == expected.result.sequences
    assert name in app.message


def test_run_waits_for_the_next_update(app):
    mouse(app, pygame.MOUSEBUTTONDOWN, app.button("Run").rect.center)
    assert app.results == {} and app.message.startswith("Running")
    app.update()
    assert list(app.results) == ["Greedy"]


def test_compare_results_and_reset(app):
    click(app, "Results")
    assert not app.show_results and app.alert      # nothing to show yet
    click(app, "Compare")
    assert list(app.results) == list(ALGORITHMS)
    assert app.show_results
    lowest = min(app.results.values(), key=lambda e: e.cost)
    assert lowest.algorithm in app.message
    click(app, "Results")
    assert not app.show_results
    click(app, "Reset")
    assert app.results == {} and layout(app) == layout_of(generate("small", DEFAULT_SEED))


def test_results_view_blocks_editing(app):
    click(app, "Compare")
    before = layout(app)
    click_cell(app, (0, 0))
    assert layout(app) == before and app.results


@pytest.mark.parametrize("change", [
    lambda app: click_cell(app, (0, 0)),
    lambda app: click(app, "+"),
    lambda app: click(app, "Generate"),
    lambda app: click(app, "Large"),
])
def test_changing_the_layout_or_seed_drops_old_results(app, change):
    click(app, "Run")
    assert app.results
    change(app)
    assert app.results == {}


@pytest.mark.parametrize("tools, missing", [
    ((), "a drop-off, a robot and a task"),
    (("Robot",), "a drop-off and a task"),
    (("Robot", "Task"), "a drop-off"),
])
def test_incomplete_layout_is_not_run(app, tools, missing):
    click(app, "Clear")
    for col, tool in enumerate(tools):
        click(app, tool)
        click_cell(app, (0, col))
    click(app, "Run")
    assert app.results == {} and app.alert
    assert f"Add {missing} before" in app.message


def test_unreachable_task_is_reported_not_hidden(app):
    click(app, "Clear")
    for tool, cells in (("Shelf", [(0, 1), (1, 0), (1, 1)]), ("Task", [(0, 0), (5, 5)]),
                        ("Robot", [(9, 9)]), ("Drop-off", [(9, 0)])):
        click(app, tool)
        for cell in cells:
            click_cell(app, cell)
    click(app, "Run")
    assert app.results["Greedy"].unreachable == [1]
    assert app.results["Greedy"].assigned == 1
    assert app.alert and "cannot be reached" in app.message


def test_draws_every_view(app, screen):
    app.draw(screen)
    shelf = next(iter(app.shelves))
    free = next((r, c) for r in range(app.rows) for c in range(app.cols) if app.at((r, c)) is None)
    assert screen.get_at(app.cell_rect(shelf).center)[:3] == ui.SHELF
    assert screen.get_at(app.cell_rect(free).center)[:3] == ui.CELL
    assert screen.get_at(app.cell_rect(app.dropoff).topleft + pygame.Vector2(4, 4))[:3] == ui.DROPOFF
    assert screen.get_at(app.button("Greedy").rect.topleft + pygame.Vector2(8, 3))[:3] == ui.BUTTON_ON

    click(app, "Large")
    click(app, "Compare")
    app.draw(screen)                           # results table
    assert screen.get_at(app.cell_rect((15, 29)).center)[:3] not in (ui.CELL, ui.SHELF)
    click(app, "Results")
    app.draw(screen)                           # routes on the grid
    click(app, "Clear")
    click(app, "Run")
    app.draw(screen)                           # empty grid with a warning
