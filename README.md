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

The seed is also used by Simulated Annealing, so the same layout and seed
always give the same result. Editing the layout or seed clears old results.
Tasks no robot can reach are reported and outlined in red.

## Metrics
One move to an adjacent cell is 1 distance unit and 1 time step.

- **Total distance**: cells travelled by all robots together.
- **Makespan**: time steps until the last robot finishes, with all robots moving
  at once. Waiting and collisions are not simulated yet, so it is the longest route.
- **Cost**: total distance + makespan. This is what the allocators minimise.
- **Planning time**: wall-clock milliseconds an algorithm takes to produce its
  plan. It is measured separately and is never part of makespan.

Every algorithm is run on the same warehouse through `core/evaluator.py`, which
checks the plan is valid and recomputes distance and makespan from its paths.
Hill Climbing and Simulated Annealing start from the Greedy plan and also
record their best cost per iteration.

## Status
Phase 8 of 12 (Pygame interface) done.

Rules: capacity 3 items per robot; objective = total distance + makespan.
