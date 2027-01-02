import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from matplotlib.colors import to_hex

from config import settings
from config.settings import SCENARIOS
from core.allocator import ALGORITHMS
from core.evaluator import compare
from visualization import charts, ui
from visualization.ui import App
from warehouse.generator import generate

NAMES = list(ALGORITHMS)


@pytest.fixture(scope="module")
def by_size():
    """Real evaluations of every algorithm on the generated layout of each size."""
    return {f"{spec.name}\n{spec.rows}x{spec.cols}": compare(generate(key))
            for key, spec in SCENARIOS.items()}


@pytest.fixture(scope="module")
def medium(by_size):
    return list(by_size.values())[1]


@pytest.fixture
def app():
    pygame.init()
    pygame.display.set_mode(settings.WINDOW_SIZE)
    yield App()
    pygame.quit()


def click(app, label):
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=app.button(label).rect.center, button=1))
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=app.button(label).rect.center, button=1))
    app.update()


def test_comparison_chart_plots_the_measured_values(medium):
    figure = charts.comparison_chart(medium, "subtitle")
    assert [ax.get_title(loc="left") for ax in figure.axes] == [label for label, _ in charts.METRICS]
    for ax, (_, field) in zip(figure.axes, charts.METRICS):
        values = [getattr(e, field) for e in medium]
        assert [t.get_text() for t in ax.texts] == [charts._number(v) for v in values]
        assert [patch.get_width() / 2 for patch in ax.patches] == pytest.approx(values)  # bar lengths
    assert [t.get_text() for t in figure.axes[0].get_yticklabels()] == NAMES
    assert [t.get_text() for t in figure.texts] == ["Algorithm comparison", "subtitle"]


@pytest.mark.parametrize("theme", charts.THEMES)
def test_each_algorithm_keeps_its_colour_in_every_chart(medium, by_size, theme):
    series = list(charts.THEMES[theme]["series"])
    shuffled = [medium[2], medium[0], medium[1]]                 # input order must not matter
    bars = charts.comparison_chart(shuffled, theme=theme).axes[0]
    assert [to_hex(patch.get_facecolor()) for patch in bars.patches] == series
    curves = charts.convergence_chart(shuffled, theme=theme).axes
    assert [to_hex(ax.lines[1].get_color()) for ax in curves] == series[1:]
    lines = charts.scaling_chart(by_size, theme=theme).axes[0].lines
    assert [to_hex(line.get_color()) for line in lines] == series


def test_convergence_chart_plots_each_history(medium):
    figure = charts.convergence_chart(medium)
    searching = [e for e in medium if e.history]
    assert [ax.get_title(loc="left") for ax in figure.axes] == ["Hill Climbing", "Simulated Annealing"]
    for ax, e in zip(figure.axes, searching):
        start, curve = ax.lines
        assert list(curve.get_ydata()) == e.history
        assert list(curve.get_xdata()) == list(range(len(e.history)))
        assert list(start.get_ydata()) == [e.history[0]] * 2     # dashed line at the Greedy start
        assert [t.get_text() for t in ax.texts] == [f"Greedy start {e.history[0]}", str(e.history[-1])]
        assert ax.get_xlabel() == "Iteration"
    assert figure.axes[0].get_ylabel() == "Best planning cost (steps)"


def test_convergence_chart_needs_a_searching_algorithm(medium):
    assert charts.convergence_chart([medium[0]]) is None         # Greedy has no history
    assert len(charts.convergence_chart([medium[0], medium[1]]).axes) == 1


def test_scaling_chart_plots_every_size(by_size):
    figure = charts.scaling_chart(by_size)
    for ax, (_, field) in zip(figure.axes, charts.METRICS):
        assert [line.get_label() for line in ax.lines] == NAMES
        for line, name in zip(ax.lines, NAMES):
            measured = [getattr(next(e for e in evaluations if e.algorithm == name), field)
                        for evaluations in by_size.values()]
            assert list(line.get_ydata()) == measured
        assert [t.get_text() for t in ax.get_xticklabels()] == list(by_size)
    assert [ax.get_yscale() for ax in figure.axes] == ["linear", "linear", "log"]
    assert figure.axes[2].get_title(loc="left") == "Planning time (ms, log)"
    assert [t.get_text() for t in figure.legends[0].get_texts()] == NAMES


@pytest.mark.parametrize("theme", charts.THEMES)
def test_charts_render_and_save(medium, by_size, theme, tmp_path):
    figures = (charts.comparison_chart(medium, theme=theme), charts.convergence_chart(medium, theme=theme),
               charts.scaling_chart(by_size, theme=theme))
    for i, figure in enumerate(figures):
        pixels, (width, height) = charts.to_rgba(figure)
        assert width == 600 and len(pixels) == width * height * 4
        path = tmp_path / f"{i}.png"
        charts.save_png(figure, path)
        assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


# ---- the charts inside the app's results view ----

def test_results_tabs_show_charts_of_the_apps_own_results(app):
    screen = pygame.display.get_surface()
    click(app, "Compare")
    assert app.tab == "Table"
    for tab in ("Comparison", "Convergence"):
        click(app, tab)
        app.draw(screen)
        assert app.tab == tab and app._charts[tab].get_width() == 600
    shown = app._figure("Comparison", "dark").axes[0]
    assert [t.get_text() for t in shown.texts] == [str(app.results[n].total_distance) for n in NAMES]


def test_sizes_tab_measures_all_three_sizes_once(app):
    click(app, "Compare")
    mouse_down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=app.button("Sizes").rect.center, button=1)
    app.handle_event(mouse_down)
    assert app._chart("Sizes") is None                           # not measured until the next update
    app.update()
    measured = app._sizes[app.seed]
    assert [len(evaluations) for evaluations in measured.values()] == [3, 3, 3]
    assert list(measured) == ["Small\n10x10", "Medium\n20x20", "Large\n30x30"]
    assert app._chart("Sizes").get_width() == 600
    app.update()
    assert app._sizes[app.seed] is measured                      # kept, not measured again


def test_tabs_without_data_say_what_to_do(app):
    screen = pygame.display.get_surface()
    click(app, "Run")                                            # Greedy only
    click(app, "Results")
    for tab in ("Comparison", "Convergence"):
        click(app, tab)
        app.draw(screen)
        assert app._charts[tab] is None


def test_save_png_writes_the_charts_that_have_data(app, tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "RESULTS_DIR", tmp_path / "results")
    click(app, "Run")
    click(app, "Results")
    click(app, "Save PNG")
    assert app.alert and not (tmp_path / "results").exists()     # one Greedy run: nothing to chart
    click(app, "Compare")
    click(app, "Save PNG")
    assert sorted(p.name for p in (tmp_path / "results").iterdir()) == ["comparison.png", "convergence.png"]
    assert "comparison.png" in app.message and not app.alert


def test_changing_the_layout_discards_old_charts(app):
    click(app, "Compare")
    click(app, "Comparison")
    app.draw(pygame.display.get_surface())
    click(app, "Generate")
    assert (app.tab, app._charts, app.show_results) == ("Table", {}, False)
