# Smart Warehouse Robot & Task Allocation

Grid-based warehouse simulation (A*, Greedy, Hill Climbing, Simulated Annealing).

## Setup
    python -m venv .venv
    .venv\Scripts\activate        # Windows
    source .venv/bin/activate     # macOS/Linux
    python -m pip install -r requirements.txt

## Run
    python main.py
    python -m pytest -q
    python -m core.evaluator      # compare all algorithms on the three scenarios

## Using the app
`python main.py` opens the warehouse on the left and the controls on the right.

- **Layout**: pick Small (10x10), Medium (20x20) or Large (30x30). `-` / `+`
  change the seed, Generate builds that seed's random layout, Clear empties the grid.
- **Place**: choose Shelf, Robot, Task, Drop-off or Erase and click a cell.
  Clicking the same object again removes it, right click erases, and shelves
  can be painted by dragging. There is one drop-off; placing another moves it.
- **Algorithm**: choose Greedy, Hill Climbing or Simulated Annealing.
- **Run** plans with the chosen algorithm and draws each robot's route in its
  own colour. **Compare** runs all three on the same layout and opens the
  results table. **Results** shows or hides that table. **Reset** clears the
  results and keeps the layout.
- **Animation**: after a run, Play moves the robots along the simulated
  schedule, Pause holds them, Restart puts them back on step 0, and Slower /
  Faster change the speed (1 to 32 steps per second). Collected tasks dim.

- **Charts**: the results view has four tabs. Table lists the measurements;
  Comparison shows total distance, makespan and planning time per algorithm;
  Convergence shows how the cost fell for Hill Climbing and Simulated
  Annealing; Sizes measures all three warehouse sizes with the current seed.
  Save PNG writes the charts that have data to `results/`.

The seed is also used by Simulated Annealing, so the same layout and seed
always give the same result. Editing the layout or seed clears old results.
Tasks no robot can reach are reported and outlined in red.

## Metrics
One move to an adjacent cell is 1 distance unit and 1 time step.

- **Total distance**: moves made by all robots together when the plan is
  driven in the simulator, including detours around other robots.
- **Makespan**: simulated time steps until the last robot finishes, with all
  robots moving at once. Time spent waiting for another robot counts.
- **Cost**: total distance + makespan, as measured.
- **Planning time**: wall-clock milliseconds an algorithm takes to produce its
  plan. It is measured separately and is never part of makespan.

Every algorithm is run on the same warehouse through `core/evaluator.py`, which
checks the plan is valid and drives it in the same simulator. The allocators
minimise distance + makespan estimated with no other robot in the way; Hill
Climbing and Simulated Annealing start from the Greedy plan and record that
estimate per iteration as their convergence history.

## Charts
`visualization/charts.py` draws every chart with Matplotlib from the measured
`Evaluation` objects; no value is typed in. Each algorithm keeps the same
colour in every chart, and the colours were checked for colour-blind safety.
Planning time across sizes uses a log scale because it grows from under a
millisecond to most of a second. Saved PNG files are not committed to Git.

## Simulation rules
`core/simulator.py` moves all robots at once, one step at a time.

- Two robots are never on the same cell at the same step and never swap cells.
- The drop-off is a station that holds any number of robots; finished robots
  stay docked there.
- A robot with no tasks stays parked on its start cell and the others drive
  around it.
- Robots are scheduled in id order (lower id has priority). A robot drives its
  planned route as planned when that is safe; otherwise it waits or detours and
  takes the earliest safe arrival. A robot that would be trapped is scheduled first.
- If no safe schedule exists (for example a parked robot blocks the only way),
  the run is flagged as not completed and its figures are the plan's estimate.

## Status
Phase 10 of 12 (charts) done.

Rules: capacity 3 items per robot; objective = total distance + makespan.
