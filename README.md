# Skyscrapers CSP

An isometric logic-puzzle game whose rules are modelled as a **Constraint Satisfaction Problem (CSP)** and solved by a CSP engine written from scratch in Python.

**Play online:** `<paste your Streamlit link here>`  
**Course project:** Artificial Intelligence, Assignment 1 (CSP game)

![Playing Skyscrapers](docs/screenshots/02_playing_with_error.png)

## The game

Fill an N x N city grid with towers of height 1 to N so that

1. no height repeats in any **row**,
2. no height repeats in any **column**,
3. every **clue** on the edge equals the number of towers you can *see* looking along that line (taller towers hide shorter ones).

Board sizes 4x4, 5x5 and 6x6; Easy, Medium and Hard difficulty. Every generated puzzle has exactly one solution.

Features: live constraint feedback (green = satisfied, red = broken), plain-English list of broken rules, logical hints (constraint propagation), undo, timer and score, an **AI Solve** mode that animates the solver, and a table that compares search strategies on the current puzzle.

## CSP formulation

| Element | Skyscrapers |
| --- | --- |
| Variables | one per cell `(row, col)` |
| Domain | `{1, ..., N}` |
| Binary constraints | cells in the same row differ; cells in the same column differ |
| n-ary constraints | visible towers along each clue's line = the clue |

The engine (`csp.py`) implements backtracking search with MRV and LCV ordering, forward checking, AC-3 arc consistency (maintained during search) and custom propagators for n-ary constraints.

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Optional desktop edition (Pygame): `pip install -r requirements-desktop.txt` then `python main.py`.

## Tests and benchmark

```bash
pip install pytest
python -m pytest -q                # 34 tests
python benchmark.py                # compares search strategies, writes benchmark_results.csv
```

## Project layout

| File | Purpose |
| --- | --- |
| `csp.py` | generic CSP engine (search, heuristics, inference) |
| `skyscrapers.py` | Skyscrapers model, puzzle generator, analysis, hints |
| `svg_view.py` | isometric city drawn as SVG |
| `app.py` | Streamlit web interface (the deployed game) |
| `main.py`, `render.py` | optional Pygame desktop interface |
| `benchmark.py`, `tests/` | benchmark and automated tests |

## Deploy on Streamlit Community Cloud

1. Push this folder to a public GitHub repository.
2. Go to <https://share.streamlit.io>, sign in with GitHub and choose **Create app**.
3. Pick the repository and branch `main`, set **Main file path** to `app.py`, open *Advanced settings* and choose Python 3.12 or 3.13.
4. Click **Deploy**. The app gets a public `*.streamlit.app` link.
