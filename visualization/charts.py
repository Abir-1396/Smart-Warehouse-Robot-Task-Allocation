"""Matplotlib charts of measured results.

Every number plotted is read from Evaluation objects made by core/evaluator.py;
nothing here is typed in by hand. Figures are built without pyplot, so no
window opens: the app shows them as images and save_png() writes files.

Each algorithm keeps one colour in every chart. The two themes use the same
three hues, stepped for a white page ("light", for reports) or for the app's
dark results view ("dark"); both sets were checked for colour-blind safety.
"""
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MaxNLocator

from core.allocator import ALGORITHMS

THEMES = {
    "light": {"surface": "#ffffff", "text": "#191919", "muted": "#666666", "grid": "#e7e7e7",
              "axis": "#c2c2c2", "series": ("#257de0", "#f47230", "#00b894")},
    "dark": {"surface": "#181b22", "text": "#efefef", "muted": "#9c9c9c", "grid": "#303030",
             "axis": "#474747", "series": ("#338ced", "#e76624", "#00a888")},
}
METRICS = (("Total distance (steps)", "total_distance"), ("Makespan (steps)", "makespan"),
           ("Planning time (ms)", "planning_ms"))
WIDTH = 6.0  # inches at 100 dpi, so a figure is 600 px wide inside the app


def _colour(algorithm: str, theme: dict) -> str:
    return theme["series"][list(ALGORITHMS).index(algorithm)]


def _ordered(evaluations) -> list:
    """Evaluations in the fixed algorithm order, whatever order they arrive in."""
    return sorted(evaluations, key=lambda e: list(ALGORITHMS).index(e.algorithm))


def _number(value) -> str:
    return f"{value:.1f}" if isinstance(value, float) else str(value)


def _figure(height: float, title: str, subtitle: str, theme: dict) -> Figure:
    figure = Figure(figsize=(WIDTH, height), dpi=100, facecolor=theme["surface"])
    figure.text(0.03, 1 - 0.16 / height, title, color=theme["text"], fontsize=11,
                fontweight="bold", va="top")
    figure.text(0.03, 1 - 0.40 / height, subtitle, color=theme["muted"], fontsize=8, va="top")
    return figure


def _style(ax, theme: dict, grid: bool = True):
    ax.set_facecolor(theme["surface"])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(theme["axis"])
    ax.tick_params(colors=theme["muted"], labelsize=8, length=0)
    ax.set_axisbelow(True)
    if grid:
        ax.grid(axis="y", color=theme["grid"], linewidth=0.8)


def _bar(ax, row: int, value: float, colour: str):
    """Horizontal bar from the axis to `value`: square at the axis, rounded at the data end."""
    box = ax.get_window_extent()
    x_per_px = (ax.get_xlim()[1] - ax.get_xlim()[0]) / box.width
    y_per_px = abs(ax.get_ylim()[1] - ax.get_ylim()[0]) / box.height
    thickness = min(0.6, 22 * y_per_px)      # at most 22 px thick, so the rows keep air
    radius = min(4 * x_per_px, value)        # 4 px corners
    # Drawn twice as long, centred on the axis; the half left of the axis is clipped away.
    ax.add_patch(FancyBboxPatch((-value, row - thickness / 2), 2 * value, thickness,
                                boxstyle=f"round,pad=0,rounding_size={radius}",
                                mutation_aspect=y_per_px / x_per_px, facecolor=colour, edgecolor="none"))


def comparison_chart(evaluations, subtitle: str = "", theme: str = "light") -> Figure:
    """Total distance, makespan and planning time of each algorithm, one panel per measure."""
    look, shown = THEMES[theme], _ordered(evaluations)
    figure = _figure(1.0 + 0.45 * len(shown), "Algorithm comparison", subtitle, look)
    figure.subplots_adjust(left=0.27, right=0.97, bottom=0.06, top=1 - 0.95 / figure.get_figheight(),
                           wspace=0.22)
    axes = figure.subplots(1, len(METRICS), sharey=True)
    for ax, (label, field) in zip(axes, METRICS):
        values = [getattr(e, field) for e in shown]
        _style(ax, look, grid=False)
        ax.spines["bottom"].set_visible(False)
        ax.spines["left"].set_visible(True)
        ax.spines["left"].set_color(look["axis"])
        ax.set_xlim(0, max(values) * 1.32 or 1)       # room for the value at each bar's tip
        ax.set_ylim(len(shown) - 0.5, -0.5)           # first algorithm on top
        ax.set_xticks([])
        ax.set_yticks(range(len(shown)), [e.algorithm for e in shown], color=look["text"], fontsize=9)
        ax.set_title(label, loc="left", fontsize=9, color=look["text"])
        pad = 5 * ax.get_xlim()[1] / ax.get_window_extent().width
        for row, (e, value) in enumerate(zip(shown, values)):
            _bar(ax, row, value, _colour(e.algorithm, look))
            ax.text(value + pad, row, _number(value), va="center", color=look["text"], fontsize=9)
    return figure


def convergence_chart(evaluations, subtitle: str = "", theme: str = "light"):
    """Best planning cost per iteration for the algorithms that search (None if there are none)."""
    look = THEMES[theme]
    shown = [e for e in _ordered(evaluations) if e.history]
    if not shown:
        return None
    figure = _figure(3.3, "Convergence", subtitle, look)
    figure.subplots_adjust(left=0.11, right=0.97, bottom=0.15, top=0.74, wspace=0.08)
    axes = figure.subplots(1, len(shown), sharey=True, squeeze=False)[0]
    low = min(e.history[-1] for e in shown)
    high = max(e.history[0] for e in shown)
    margin = max(1.0, (high - low) * 0.18)
    for ax, e in zip(axes, shown):
        _style(ax, look)
        last = len(e.history) - 1
        ax.axhline(e.history[0], color=look["muted"], linewidth=1.1, linestyle=(0, (5, 3.5)))
        ax.plot(range(len(e.history)), e.history, color=_colour(e.algorithm, look), linewidth=1.5,
                drawstyle="steps-post", solid_joinstyle="round", solid_capstyle="round",
                marker="o" if last <= 40 else None, markersize=6,
                markeredgecolor=look["surface"], markeredgewidth=1.5)
        ax.annotate(f"Greedy start {e.history[0]}", (0, e.history[0]), (0, 4), textcoords="offset points",
                    color=look["muted"], fontsize=8, va="bottom")
        ax.annotate(f"{e.history[-1]}", (last, e.history[-1]), (0, -6), textcoords="offset points",
                    color=look["text"], fontsize=9, ha="right", va="top")
        ax.set_xlim(-0.03 * max(last, 1), max(last, 1) * 1.03)
        ax.set_ylim(low - margin, high + margin)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        ax.set_title(e.algorithm, loc="left", fontsize=9, color=look["text"])
        ax.set_xlabel("Iteration", color=look["muted"], fontsize=8)
    axes[0].set_ylabel("Best planning cost (steps)", color=look["muted"], fontsize=8)
    return figure


def scaling_chart(by_scenario: dict, subtitle: str = "", theme: str = "light") -> Figure:
    """The three measures across warehouse sizes. by_scenario: {size label: [Evaluation, ...]}."""
    look = THEMES[theme]
    labels = list(by_scenario)
    names = [e.algorithm for e in _ordered(next(iter(by_scenario.values())))]
    figure = _figure(3.6, "Results across warehouse sizes", subtitle, look)
    figure.subplots_adjust(left=0.08, right=0.98, bottom=0.14, top=0.66, wspace=0.34)
    axes = figure.subplots(1, len(METRICS))
    for ax, (label, field) in zip(axes, METRICS):
        _style(ax, look)
        for name in names:
            values = [getattr(next(e for e in evaluations if e.algorithm == name), field)
                      for evaluations in by_scenario.values()]
            ax.plot(range(len(labels)), values, color=_colour(name, look), linewidth=1.5, marker="o",
                    markersize=6, markeredgecolor=look["surface"], markeredgewidth=1.5, label=name,
                    solid_joinstyle="round", solid_capstyle="round")
        if field == "planning_ms":   # spans three orders of magnitude between sizes
            ax.set_yscale("log")
            label = "Planning time (ms, log)"
        ax.set_xlim(-0.3, len(labels) - 0.7)
        ax.set_xticks(range(len(labels)), labels)
        ax.set_title(label, loc="left", fontsize=9, color=look["text"])
    handles, legend_labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, legend_labels, loc="upper left", bbox_to_anchor=(0.02, 0.84), ncols=len(names),
                  frameon=False, fontsize=8, labelcolor=look["text"], handlelength=1.6, columnspacing=1.6)
    return figure


def to_rgba(figure: Figure):
    """(pixel bytes, (width, height)) of the drawn figure, for showing it inside the app."""
    canvas = FigureCanvasAgg(figure)
    canvas.draw()
    return bytes(canvas.buffer_rgba()), canvas.get_width_height()


def save_png(figure: Figure, path, dpi: int = 160):
    FigureCanvasAgg(figure)
    figure.savefig(path, dpi=dpi, facecolor=figure.get_facecolor())
