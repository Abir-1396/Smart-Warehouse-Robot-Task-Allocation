import pytest

from core.allocator import ALGORITHMS, allocate
from core.plan import Planner
from core.simulator import simulate
from warehouse.entities import Robot, Task
from warehouse.generator import generate
from warehouse.grid import Warehouse


def plan(warehouse, sequences):
    """A plan with a fixed task assignment, built the way the allocators build theirs."""
    return Planner(warehouse).result("Test", sequences)


def strip(cols, robots, tasks, dropoff, shelves=(), rows=1):
    return Warehouse(rows, cols, shelves, [Robot(i, (0, c)) for i, c in enumerate(robots, 1)],
                     [Task(i, (0, c)) for i, c in enumerate(tasks, 1)], (0, dropoff))


def assert_safe(warehouse, sim):
    """No shelf, no jump, no shared cell (except the drop-off) and no swap, at every step."""
    ids = sorted(sim.timeline)
    assert {len(path) for path in sim.timeline.values()} == {sim.makespan + 1}
    for t in range(sim.makespan + 1):
        here = {i: sim.timeline[i][t] for i in ids}
        on_floor = [cell for cell in here.values() if cell != warehouse.dropoff]
        assert len(on_floor) == len(set(on_floor)), f"two robots on one cell at step {t}"
        assert all(warehouse.is_free(cell) for cell in here.values())
        if t == 0:
            continue
        before = {i: sim.timeline[i][t - 1] for i in ids}
        for i in ids:
            assert here[i] == before[i] or here[i] in warehouse.neighbors(before[i])
            for j in ids:
                swapped = here[i] == before[j] and here[j] == before[i] and here[i] != before[i]
                assert not (i < j and swapped), f"robots {i} and {j} swap at step {t}"


def test_one_robot_drives_exactly_its_planned_path():
    w = generate("small", 1)
    result = plan(w, {1: [t.id for t in w.tasks], 2: []})
    sim = simulate(w, result)
    assert sim.timeline[1] == result.paths[1]
    assert sim.timeline[2] == [w.robots[1].start] * len(result.paths[1])   # no tasks: stays parked
    assert (sim.makespan, sim.total_distance) == (result.makespan, result.total_distance)
    assert (sim.waits, sim.reroutes, sim.completed) == (0, 0, True)
    assert sim.finish == {1: sim.makespan, 2: 0}


def test_pickups_are_recorded_in_planned_order():
    w = generate("small", 1)
    order = [3, 1, 5, 2, 4]
    sim = simulate(w, plan(w, {1: order, 2: []}))
    times = [sim.pickups[task_id] for task_id in order]
    assert times == sorted(times)
    assert all(sim.timeline[1][sim.pickups[t.id]] == t.location for t in w.tasks)
    assert sim.timeline[1][-1] == w.dropoff


def test_drop_off_is_a_station_for_several_robots():
    # R1 T1 . D . T2 R2: both robots arrive at the drop-off on step 3.
    w = strip(7, robots=[0, 6], tasks=[1, 5], dropoff=3)
    sim = simulate(w, plan(w, {1: [1], 2: [2]}))
    assert sim.timeline[1][3] == sim.timeline[2][3] == w.dropoff
    assert (sim.makespan, sim.total_distance, sim.waits, sim.completed) == (3, 6, 0, True)


def test_head_on_meeting_is_resolved_without_swapping():
    # Two open rows. Robot 1 drives right along the top row, Robot 2 left along the same row.
    w = Warehouse(2, 5, [], [Robot(1, (0, 0)), Robot(2, (0, 4))],
                  [Task(1, (0, 3)), Task(2, (0, 1))], (1, 2))
    result = plan(w, {1: [1], 2: [2]})
    assert set(result.paths[1]) & set(result.paths[2])          # the plans really do cross
    sim = simulate(w, result)
    assert_safe(w, sim)
    assert sim.completed and sim.reroutes >= 1
    assert sim.timeline[1][:len(result.paths[1])] == result.paths[1]   # priority robot is not delayed
    assert set(sim.pickups) == {1, 2}


def test_single_lane_is_shared_by_waiting():
    # D T2 . . . T1 R2 with R1 on the second cell: one lane, so Robot 2 must wait its turn.
    w = strip(7, robots=[1, 6], tasks=[5, 2], dropoff=0)
    result = plan(w, {1: [1], 2: [2]})
    sim = simulate(w, result)
    assert_safe(w, sim)
    assert sim.completed and sim.waits > 0
    assert sim.finish[2] > len(result.paths[2]) - 1             # later than its unobstructed time
    assert sim.total_distance == result.total_distance          # it waited, it did not detour


def test_trapped_robot_is_given_priority():
    # D T2 . R1 R2 T1: Robot 1 wants the dead end behind Robot 2, which can only leave first.
    w = strip(6, robots=[3, 4], tasks=[5, 1], dropoff=0)
    sim = simulate(w, plan(w, {1: [1], 2: [2]}))
    assert_safe(w, sim)
    assert sim.completed and set(sim.pickups) == {1, 2}
    assert sim.finish[2] < sim.finish[1]


def test_parked_robot_is_driven_around():
    w = Warehouse(3, 3, [], [Robot(1, (1, 0)), Robot(2, (1, 1))], [Task(1, (1, 2))], (0, 2))
    result = plan(w, {1: [1], 2: []})
    assert (1, 1) in result.paths[1]                            # the plan goes straight through it
    sim = simulate(w, result)
    assert_safe(w, sim)
    assert sim.completed and sim.reroutes == 1
    assert set(sim.timeline[2]) == {(1, 1)}                     # the parked robot never moves


def test_no_safe_schedule_is_reported_not_invented():
    # R1 T1 R2 . D: idle Robot 2 is parked on the only way to the drop-off.
    w = strip(5, robots=[0, 2], tasks=[1], dropoff=4)
    sim = simulate(w, plan(w, {1: [1], 2: []}))
    assert not sim.completed
    assert (sim.makespan, sim.total_distance, sim.pickups) == (0, 0, {})
    assert sim.timeline == {1: [(0, 0)], 2: [(0, 2)]}


@pytest.mark.parametrize("scenario, seeds", [("small", range(6)), ("medium", range(4)), ("large", range(2))])
def test_generated_scenarios_stay_safe_and_finish(scenario, seeds):
    for seed in seeds:
        w = generate(scenario, seed)
        for algorithm in ALGORITHMS:
            result = allocate(algorithm, w, seed=seed)
            sim = simulate(w, result)
            assert_safe(w, sim)
            assert sim.completed
            assert set(sim.pickups) == {t.id for t in w.tasks}
            assert all(path[-1] == w.dropoff for path in sim.timeline.values())
            assert sim.makespan == max(sim.finish.values()) >= result.makespan
            assert sim.total_distance >= result.total_distance


def test_same_plan_same_simulation():
    w = generate("medium", 5)
    result = allocate("Greedy", w)
    assert simulate(w, result) == simulate(w, result)
