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

## Status
Phase 4 of 12 (Greedy allocation) done.

Rules: capacity 3 items per robot; objective = total distance + makespan.
