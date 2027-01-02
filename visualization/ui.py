"""Pygame interface: edit a warehouse, run the algorithms, view routes and results.

Interface only. Layouts come from warehouse/, plans and measurements from
core/evaluator.py; nothing shown here is computed by the UI itself.

Left click places the selected object (clicking the same object again removes
it); right click erases. Shelves and erasing can be dragged.

After a run the robots can be played back step by step. Their positions come
from core/simulator.py through visualization/animation.py.

The results view has a table and three charts drawn by visualization/charts.py
from the same measured results.
"""
from dataclasses import dataclass
from typing import Callable

import pygame

from config.settings import DEFAULT_SEED, RESULTS_DIR, SCENARIOS, WINDOW_SIZE
from core.allocator import ALGORITHMS
from core.evaluator import compare, evaluate
from visualization import charts
from visualization.animation import DEFAULT_SPEED, Animation, next_speed
from warehouse.entities import Robot, Task
from warehouse.generator import generate
from warehouse.grid import Warehouse

MARGIN = 20
TOOLS = ("Shelf", "Robot", "Task", "Drop-off", "Erase")
TABS = ("Table", "Comparison", "Convergence", "Sizes")
NO_CHART = {"Comparison": "Click Compare to chart the algorithms side by side.",
            "Convergence": "Run Hill Climbing or Simulated Annealing to see how the cost falls.",
            "Sizes": "Measuring all three warehouse sizes..."}

BACKGROUND = (30, 34, 42)
CELL = (44, 49, 60)
SHELF = (112, 120, 138)
TASK = (240, 180, 60)
TASK_DONE = (104, 88, 58)
DROPOFF = (70, 190, 120)
TEXT = (235, 235, 235)
MUTED = (150, 158, 172)
DARK = (24, 27, 34)
BUTTON = (58, 64, 78)
BUTTON_HOVER = (72, 79, 96)
BUTTON_ON = (70, 125, 210)
WARNING = (240, 95, 95)
ROBOT_COLOURS = [(86, 156, 255), (236, 110, 190), (60, 205, 220),
                 (255, 120, 90), (165, 135, 255), (200, 150, 110)]


@dataclass
class Button:
    label: str
    rect: pygame.Rect
    action: Callable[[], None]
    selected: Callable[[], bool] = lambda: False


def _wrap(font, text, width):
    """Split text into lines no wider than `width` pixels."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and font.size(trial)[0] > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


class App:
    def __init__(self, scenario: str = "small", seed: int = DEFAULT_SEED):
        pygame.font.init()
        self.font = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 18)
        self.big = pygame.font.Font(None, 30)
        self._cell_fonts = {}
        width, height = WINDOW_SIZE
        side = height - 2 * MARGIN
        self.grid = pygame.Rect(MARGIN, MARGIN, side, side)
        self.panel = pygame.Rect(side + 2 * MARGIN, MARGIN, width - side - 3 * MARGIN, side)

        self.scenario, self.seed = scenario, seed
        self.tool, self.algorithm = "Shelf", "Greedy"
        self.results = {}           # algorithm name -> Evaluation of the current layout
        self.show_results = False
        self.message, self.alert = "", False
        self.pending = None         # algorithm names to run on the next update()
        self.speed = DEFAULT_SPEED  # playback speed, kept between runs
        self.animation = None       # playback of the selected algorithm's simulation
        self.tab = "Table"          # which part of the results view is open
        self._charts = {}           # tab -> chart image of the current results
        self._sizes = {}            # seed -> {size label: evaluations}, for the Sizes chart
        self._drag = None           # "add-shelf", "remove-shelf" or "erase" while a button is held
        self._build_buttons()
        self.generate()

    def say(self, message: str, alert: bool = False):
        """Set the status line; alert=True shows it as a warning."""
        self.message, self.alert = message, alert

    # ---- layout -----------------------------------------------------------

    def generate(self):
        """Replace the layout with the seeded random one for this scenario."""
        w = generate(self.scenario, self.seed)
        self._load(w.rows, w.cols, set(w.shelves), [r.start for r in w.robots],
                   [t.location for t in w.tasks], w.dropoff)
        self.say(f"{SCENARIOS[self.scenario].name} layout generated with seed {self.seed}")

    def clear(self):
        spec = SCENARIOS[self.scenario]
        self._load(spec.rows, spec.cols, set(), [], [], None)
        self.say("Empty grid. Place shelves, robots, tasks and a drop-off.")

    def _load(self, rows, cols, shelves, robots, tasks, dropoff):
        self.rows, self.cols = rows, cols
        self.shelves, self.robots, self.tasks, self.dropoff = shelves, robots, tasks, dropoff
        self._changed()

    def _changed(self):
        """Old results describe another layout or seed, so drop them."""
        self.results, self.show_results, self.pending, self.animation = {}, False, None, None
        self.tab, self._charts = "Table", {}

    def set_scenario(self, scenario: str):
        self.scenario = scenario
        self.generate()

    def change_seed(self, step: int):
        self.seed = max(0, self.seed + step)
        self._changed()
        self.say(f"Seed {self.seed}. Click Generate for its layout.")

    def at(self, cell):
        """Name of the object on a cell, or None if it is free."""
        if cell in self.shelves:
            return "Shelf"
        if cell in self.robots:
            return "Robot"
        if cell in self.tasks:
            return "Task"
        return "Drop-off" if cell == self.dropoff else None

    def erase(self, cell):
        self.shelves.discard(cell)
        self.robots = [p for p in self.robots if p != cell]
        self.tasks = [p for p in self.tasks if p != cell]
        if self.dropoff == cell:
            self.dropoff = None
        self._changed()

    def place(self, cell, kind: str):
        """Put one object on the cell, replacing whatever was there."""
        self.erase(cell)
        if kind == "Shelf":
            self.shelves.add(cell)
        elif kind == "Robot":
            self.robots.append(cell)
        elif kind == "Task":
            self.tasks.append(cell)
        elif kind == "Drop-off":
            self.dropoff = cell   # there is only one, so this moves it

    def to_warehouse(self):
        """The edited layout as a validated Warehouse, or None with a message."""
        missing = [name for name, present in (("a drop-off", self.dropoff), ("a robot", self.robots),
                                              ("a task", self.tasks)) if not present]
        if missing:
            listed = " and ".join(filter(None, (", ".join(missing[:-1]), missing[-1])))
            self.say(f"Add {listed} before running.", alert=True)
            return None
        return Warehouse(self.rows, self.cols, self.shelves,
                         [Robot(i, p) for i, p in enumerate(self.robots, 1)],
                         [Task(i, p) for i, p in enumerate(self.tasks, 1)], self.dropoff)

    # ---- running ----------------------------------------------------------

    def request(self, names):
        """Queue algorithms to run; update() runs them after the next frame is drawn."""
        if self.to_warehouse() is not None:
            self.pending = list(names)
            self.say(f"Running {', '.join(names)}...")

    def select_algorithm(self, name: str):
        """Choose an algorithm; if it already ran, its routes and playback are shown."""
        self.algorithm = name
        shown = self.results.get(name)
        self.animation = Animation(shown.simulation, self.speed) if shown else None

    def update(self, seconds: float = 0.0):
        """Run anything queued, then move the playback clock on by `seconds`."""
        if self.animation:
            self.animation.update(seconds)
        if self.show_results and self.tab == "Sizes" and self.seed not in self._sizes:
            self._sizes[self.seed] = {   # the generated layout of every size, same seed
                f"{spec.name}\n{spec.rows}x{spec.cols}": compare(generate(key, self.seed), seed=self.seed)
                for key, spec in SCENARIOS.items()}
            self._charts.pop("Sizes", None)
        if not self.pending:
            return
        names, self.pending = self.pending, None
        self._charts = {}
        warehouse = self.to_warehouse()
        for name in names:
            self.results[name] = evaluate(name, warehouse, self.seed)
        best = min((self.results[n] for n in names), key=lambda e: e.cost)
        message = (f"{best.algorithm}: cost {best.cost} in {best.planning_ms:.1f} ms."
                   if len(names) == 1 else
                   f"Compared {len(names)} algorithms. Lowest cost: {best.algorithm} ({best.cost}).")
        if best.unreachable:
            message += f" {len(best.unreachable)} task(s) cannot be reached."
        unsafe = [self.results[n].algorithm for n in names if not self.results[n].simulation.completed]
        if unsafe:
            message += (f" No collision-free schedule for {', '.join(unsafe)}:"
                        " its figures are the plan's estimate.")
        self.say(message, alert=bool(best.unreachable or unsafe))
        if len(names) > 1:
            self.show_results = True
        self.select_algorithm(self.algorithm)

    def playback(self, action: str):
        """Play, Pause or Restart the animation of the selected algorithm's run."""
        if not self.animation:
            self.say("Run an algorithm first, then play its plan.", alert=True)
        elif not self.animation.simulation.completed:
            self.say("This plan has no collision-free schedule to play.", alert=True)
        else:
            {"Play": self.animation.play, "Pause": self.animation.pause,
             "Restart": self.animation.reset}[action]()

    def change_speed(self, step: int):
        self.speed = next_speed(self.speed, step)
        if self.animation:
            self.animation.speed = self.speed

    def reset(self):
        self._changed()
        self.say("Results cleared. The layout is unchanged.")

    def toggle_results(self):
        if self.results:
            self.show_results = not self.show_results
        else:
            self.say("Nothing to show yet. Click Run or Compare.", alert=True)

    def _figure(self, tab: str, theme: str):
        """The chart for a results tab, from the measured results; None if there is no data yet."""
        evaluations = list(self.results.values())
        about = (f"{self.rows} x {self.cols} grid, {len(self.robots)} robots, "
                 f"{len(self.tasks)} tasks, seed {self.seed}")
        if tab == "Comparison" and len(evaluations) > 1:
            return charts.comparison_chart(evaluations, about, theme)
        if tab == "Convergence":
            return charts.convergence_chart(evaluations, about, theme)
        if tab == "Sizes" and self.seed in self._sizes:
            return charts.scaling_chart(self._sizes[self.seed], f"Generated layouts, seed {self.seed}", theme)
        return None

    def _chart(self, tab: str):
        """The tab's chart as an image, drawn once per set of results."""
        if tab not in self._charts:
            figure = self._figure(tab, "dark")
            self._charts[tab] = figure and pygame.image.frombytes(*charts.to_rgba(figure), "RGBA")
        return self._charts[tab]

    def save_charts(self):
        """Write every chart that has data to results/ as a PNG on a white page."""
        saved = []
        for tab in TABS[1:]:
            figure = self._figure(tab, "light")
            if figure:
                RESULTS_DIR.mkdir(exist_ok=True)
                charts.save_png(figure, RESULTS_DIR / f"{tab.lower()}.png")
                saved.append(f"{tab.lower()}.png")
        if saved:
            self.say(f"Saved {', '.join(saved)} in {RESULTS_DIR.name}/.")
        else:
            self.say("No chart has data yet. Click Compare first.", alert=True)

    # ---- input ------------------------------------------------------------

    def _build_buttons(self):
        self.buttons, self.titles = [], []
        x, y, width, gap = self.panel.x, self.panel.y, self.panel.width, 6

        def title(text):
            nonlocal y
            y += 8 if self.titles else 0
            self.titles.append((text, (x, y)))
            y += 22

        def row(*specs, widths=None):
            """Each spec is (label, action[, selected]); None leaves a gap for a label."""
            nonlocal y
            widths = widths or [(width - gap * (len(specs) - 1)) // len(specs)] * len(specs)
            left, rects = x, []
            for spec, w in zip(specs, widths):
                rects.append(pygame.Rect(left, y, w, 28))
                if spec:
                    self.buttons.append(Button(spec[0], rects[-1], *spec[1:]))
                left += w + gap
            y += 34
            return rects

        title("Layout")
        row(*[(spec.name, lambda k=key: self.set_scenario(k), lambda k=key: self.scenario == k)
              for key, spec in SCENARIOS.items()])
        self.seed_rect = row(("-", lambda: self.change_seed(-1)), None, ("+", lambda: self.change_seed(1)),
                             ("Generate", self.generate), ("Clear", self.clear),
                             widths=[30, 76, 30, 96, 64])[1]
        title("Place (right click erases)")
        row(*[(tool, lambda t=tool: setattr(self, "tool", t), lambda t=tool: self.tool == t)
              for tool in TOOLS])
        title("Algorithm")
        for name in ALGORITHMS:
            row((name, lambda n=name: self.select_algorithm(n), lambda n=name: self.algorithm == n))
        title("Actions")
        row(("Run", lambda: self.request([self.algorithm])), ("Compare", lambda: self.request(ALGORITHMS)),
            ("Reset", self.reset), ("Results", self.toggle_results, lambda: self.show_results))
        title("Animation")
        row(("Play", lambda: self.playback("Play"), lambda: bool(self.animation and self.animation.playing)),
            ("Pause", lambda: self.playback("Pause")), ("Restart", lambda: self.playback("Restart")),
            ("Slower", lambda: self.change_speed(-1)), ("Faster", lambda: self.change_speed(1)))
        self.playback_top = y
        self.summary_top = y + 30

        labels = (*TABS, "Save PNG")   # shown only inside the results view
        left, top = self.grid.x + 24, self.grid.y + 86
        each = (self.grid.width - 48 - gap * (len(labels) - 1)) // len(labels)
        self.tabs = [Button(label, pygame.Rect(left + i * (each + gap), top, each, 28),
                            lambda t=label: setattr(self, "tab", t), lambda t=label: self.tab == t)
                     for i, label in enumerate(TABS)]
        self.tabs.append(Button("Save PNG", pygame.Rect(left + len(TABS) * (each + gap), top, each, 28),
                                self.save_charts))

    def button(self, label: str) -> Button:
        return next(b for b in self.buttons + self.tabs if b.label == label)

    @property
    def cell_size(self) -> int:
        return min(self.grid.width // self.cols, self.grid.height // self.rows)

    def cell_rect(self, cell) -> pygame.Rect:
        size = self.cell_size
        left = self.grid.x + (self.grid.width - size * self.cols) // 2
        top = self.grid.y + (self.grid.height - size * self.rows) // 2
        return pygame.Rect(left + cell[1] * size, top + cell[0] * size, size, size)

    def cell_at(self, pos):
        """Grid cell under a pixel position, or None outside the grid."""
        origin = self.cell_rect((0, 0))
        row, col = (pos[1] - origin.y) // self.cell_size, (pos[0] - origin.x) // self.cell_size
        return (row, col) if 0 <= row < self.rows and 0 <= col < self.cols else None

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            active = self.buttons + (self.tabs if self.show_results else [])
            hit = next((b for b in active if b.rect.collidepoint(event.pos)), None)
            if hit and event.button == 1:
                hit.action()
            elif not hit and not self.show_results and (cell := self.cell_at(event.pos)):
                self._press(cell, erasing=event.button == 3 or self.tool == "Erase")
        elif event.type == pygame.MOUSEMOTION and self._drag:
            if cell := self.cell_at(event.pos):
                self._drag_to(cell)
        elif event.type == pygame.MOUSEBUTTONUP:
            self._drag = None

    def _press(self, cell, erasing: bool):
        removing = erasing or self.at(cell) == self.tool
        if removing:
            self.erase(cell)
        else:
            self.place(cell, self.tool)
        if erasing:
            self._drag = "erase"
        elif self.tool == "Shelf":
            self._drag = "remove-shelf" if removing else "add-shelf"
        self.say("")

    def _drag_to(self, cell):
        kind = self.at(cell)
        if self._drag == "add-shelf" and kind is None:
            self.place(cell, "Shelf")
        elif kind and (self._drag == "erase" or (self._drag == "remove-shelf" and kind == "Shelf")):
            self.erase(cell)

    # ---- drawing ----------------------------------------------------------

    def _text(self, screen, text, pos, font=None, colour=TEXT, anchor="topleft"):
        image = (font or self.font).render(str(text), True, colour)
        screen.blit(image, image.get_rect(**{anchor: pos}))

    def draw(self, screen):
        screen.fill(BACKGROUND)
        self._draw_grid(screen)
        if self.show_results:
            self._draw_results(screen)
        self._draw_panel(screen)

    def _draw_grid(self, screen):
        size = self.cell_size
        font = self._cell_fonts.setdefault(size, pygame.font.Font(None, max(14, int(size * 0.6))))
        for row in range(self.rows):
            for col in range(self.cols):
                colour = SHELF if (row, col) in self.shelves else CELL
                pygame.draw.rect(screen, colour, self.cell_rect((row, col)).inflate(-2, -2), border_radius=2)

        ring = {}  # task id -> colour of the robot that collects it
        evaluation = self.results.get(self.algorithm)
        if evaluation:
            for robot_id, path in evaluation.result.paths.items():
                colour = ROBOT_COLOURS[(robot_id - 1) % len(ROBOT_COLOURS)]
                shift = ((robot_id - 1) % 3 - 1) * max(2, size // 10)  # keeps shared corridors readable
                points = [(x + shift, y + shift) for x, y in (self.cell_rect(p).center for p in path)]
                if len(points) > 1:
                    pygame.draw.lines(screen, colour, False, points, max(2, size // 12))
                ring.update({task_id: colour for task_id in evaluation.result.sequences[robot_id]})
            ring.update({task_id: WARNING for task_id in evaluation.unreachable})

        if self.dropoff:
            rect = self.cell_rect(self.dropoff).inflate(-2, -2)
            pygame.draw.rect(screen, DROPOFF, rect, border_radius=2)
            self._text(screen, "D", rect.center, font, DARK, "center")
        collected = self.animation.collected() if self.animation else set()
        for task_id, cell in enumerate(self.tasks, 1):
            rect = self.cell_rect(cell).inflate(-size // 4, -size // 4)
            pygame.draw.rect(screen, TASK_DONE if task_id in collected else TASK, rect, border_radius=3)
            if task_id in ring:
                pygame.draw.rect(screen, ring[task_id], self.cell_rect(cell).inflate(-2, -2),
                                 max(2, size // 12), border_radius=3)
            self._text(screen, task_id, rect.center, font, DARK, "center")
        placed = self.animation.positions() if self.animation else {}
        origin = self.cell_rect((0, 0))
        for robot_id, cell in enumerate(self.robots, 1):
            row, col = placed.get(robot_id, cell)   # fractional while moving between two cells
            centre = (origin.x + (col + 0.5) * size, origin.y + (row + 0.5) * size)
            pygame.draw.circle(screen, DARK, centre, size // 2 - 1)
            pygame.draw.circle(screen, ROBOT_COLOURS[(robot_id - 1) % len(ROBOT_COLOURS)], centre, size // 2 - 3)
            self._text(screen, robot_id, centre, font, DARK, "center")

    def _draw_button(self, screen, b: Button):
        hover = b.rect.collidepoint(pygame.mouse.get_pos())
        colour = BUTTON_ON if b.selected() else BUTTON_HOVER if hover else BUTTON
        pygame.draw.rect(screen, colour, b.rect, border_radius=5)
        self._text(screen, b.label, b.rect.center, self.small, anchor="center")

    def _draw_results(self, screen):
        pygame.draw.rect(screen, DARK, self.grid)
        x, y, right = self.grid.x + 24, self.grid.y + 24, self.grid.right - 24
        self._text(screen, "Results", (x, y), self.big)
        self._text(screen, f"{self.rows} x {self.cols} grid, {len(self.robots)} robots, "
                           f"{len(self.tasks)} tasks, seed {self.seed}", (x, y + 34), self.small, MUTED)
        for b in self.tabs:
            self._draw_button(screen, b)
        y = self.tabs[0].rect.bottom + 22
        if self.tab != "Table":
            image = self._chart(self.tab)
            if image:
                screen.blit(image, (self.grid.centerx - image.get_width() // 2, y - 8))
            else:
                self._text(screen, NO_CHART[self.tab], (x, y), self.small, MUTED)
            return
        columns = [("Distance", 335), ("Makespan", 245), ("Cost", 180), ("Planning ms", 75), ("Tasks", 0)]
        self._text(screen, "Algorithm", (x, y), self.small, MUTED)
        for heading, offset in columns:
            self._text(screen, heading, (right - offset, y), self.small, MUTED, "topright")
        best = min(e.cost for e in self.results.values())
        for name in ALGORITHMS:
            if name not in self.results:
                continue
            e = self.results[name]
            y += 32
            colour = BUTTON_ON if e.cost == best else TEXT
            self._text(screen, name, (x, y), colour=colour)
            values = (e.total_distance, e.makespan, e.cost, f"{e.planning_ms:.1f}",
                      f"{e.assigned}/{len(self.tasks)}")
            for value, (_, offset) in zip(values, columns):
                self._text(screen, value, (right - offset, y), colour=colour, anchor="topright")
        notes = ("Lowest cost is highlighted. Cost = distance + makespan, in grid steps.",
                 "Every algorithm ran on this same layout and seed.",
                 "Click Results to go back to the grid.")
        for i, note in enumerate(notes):
            self._text(screen, note, (x, y + 52 + i * 20), self.small, MUTED)

    def _draw_panel(self, screen):
        for text, pos in self.titles:
            self._text(screen, text, pos, self.small, MUTED)
        for b in self.buttons:
            self._draw_button(screen, b)
        self._text(screen, f"Seed {self.seed}", self.seed_rect.center, self.small, anchor="center")

        x = self.panel.x
        if self.animation:
            self._text(screen, f"Step {self.animation.step} of {self.animation.last}",
                       (x, self.playback_top), self.small)
        self._text(screen, f"{self.speed} steps per second", (self.panel.right, self.playback_top),
                   self.small, MUTED, "topright")
        y = self.summary_top
        e = self.results.get(self.algorithm)
        if e:
            self._text(screen, e.algorithm, (x, y))
            rows = (("Total distance", e.total_distance), ("Makespan", e.makespan), ("Cost", e.cost),
                    ("Steps spent waiting", e.simulation.waits),
                    ("Planning time", f"{e.planning_ms:.1f} ms"),
                    ("Tasks assigned", f"{e.assigned} of {len(self.tasks)}"))
            for i, (label, value) in enumerate(rows):
                self._text(screen, label, (x, y + 28 + i * 21), self.small, MUTED)
                self._text(screen, value, (self.panel.right, y + 28 + i * 21), self.small, anchor="topright")
        else:
            self._text(screen, f"{self.algorithm} has not run on this layout.", (x, y), self.small, MUTED)
        lines = _wrap(self.small, self.message, self.panel.width)[-3:]
        for i, line in enumerate(lines):
            self._text(screen, line, (x, self.panel.bottom - 18 * (len(lines) - i)), self.small,
                       WARNING if self.alert else TEXT)
