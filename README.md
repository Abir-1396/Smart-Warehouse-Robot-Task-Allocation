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
Phase 7 of 12 (evaluation engine) done.

Rules: capacity 3 items per robot; objective = total distance + makespan.
