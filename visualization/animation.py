"""Playback of a simulation: which step is showing and where each robot is drawn.

The positions come straight from core/simulator.py; this module only moves a
clock along that timeline and blends between two neighbouring steps.
"""
SPEEDS = (1, 2, 4, 8, 16, 32)   # simulation steps per second
DEFAULT_SPEED = 8


def next_speed(speed: int, step: int) -> int:
    """The speed `step` places faster (+) or slower (-), kept inside SPEEDS."""
    index = SPEEDS.index(speed) + step
    return SPEEDS[max(0, min(len(SPEEDS) - 1, index))]


class Animation:
    def __init__(self, simulation, speed: int = DEFAULT_SPEED):
        self.simulation = simulation
        self.speed = speed
        self.time = 0.0          # in simulation steps; a fraction is between two steps
        self.playing = False

    @property
    def last(self) -> int:
        return self.simulation.makespan

    @property
    def step(self) -> int:
        return int(self.time)

    @property
    def finished(self) -> bool:
        return self.time >= self.last

    def play(self):
        if self.finished:        # Play at the end starts again from step 0
            self.time = 0.0
        self.playing = self.last > 0

    def pause(self):
        self.playing = False

    def reset(self):
        self.time, self.playing = 0.0, False

    def update(self, seconds: float):
        """Advance the clock; stops by itself on the last step."""
        if self.playing:
            self.time = min(float(self.last), self.time + seconds * self.speed)
            self.playing = not self.finished

    def positions(self) -> dict:
        """Robot id -> (row, column); fractional while a robot is between two cells."""
        at, part = self.step, self.time - self.step
        placed = {}
        for robot_id, path in self.simulation.timeline.items():
            (r0, c0), (r1, c1) = path[at], path[min(at + 1, self.last)]
            placed[robot_id] = (r0 + (r1 - r0) * part, c0 + (c1 - c0) * part)
        return placed

    def collected(self) -> set:
        """Ids of the tasks already picked up at the current time."""
        return {task_id for task_id, step in self.simulation.pickups.items() if step <= self.time}
