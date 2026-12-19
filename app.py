"""
app.py -- Skyscrapers CSP: the web game (Streamlit).

    streamlit run app.py

The page is pure Python.  The isometric city is an SVG string built by
svg_view.py; every rule check, hint, puzzle and solver step comes from the
CSP engine in csp.py / skyscrapers.py.
"""
import base64
import random
import time

import streamlit as st

import csp as cspmod
import skyscrapers as sk
import svg_view as sv

st.set_page_config(page_title="Skyscrapers CSP", page_icon="🏙️", layout="wide")

st.markdown(
    """
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1250px;}
div[data-testid="stHorizontalBlock"] {gap: 0.35rem;}
.chip {display:flex; justify-content:space-between; align-items:center; padding:7px 12px;
       border-radius:10px; margin-bottom:6px; font-size:0.95rem; border:1px solid #3b4170; background:#1a1e3a;}
.chip.ok {border-color:#3fbf72; background:#143626;}
.chip.bad {border-color:#ff5c68; background:#411a24;}
.chip b {font-variant-numeric: tabular-nums;}
.small {color:#9aa0c8; font-size:0.85rem;}
</style>
""",
    unsafe_allow_html=True,
)

SIZES = [4, 5, 6]
DIFFS = ["easy", "medium", "hard"]


# --------------------------------------------------------------------------- state
def new_game(n: int, diff: str, seed_text: str = ""):
    seed = seed_text.strip() or str(random.randrange(10**6))
    p = sk.generate(n, diff, random.Random(seed))
    s = st.session_state
    s.puzzle, s.seed, s.n, s.diff = p, seed, n, diff
    s.info = sk.formulation_summary(p)
    reset_board()


def reset_board():
    s = st.session_state
    p = s.puzzle
    s.grid = [[p.givens.get((r, c), 0) for c in range(p.n)] for r in range(p.n)]
    s.sel = None
    s.undo = []
    s.moves = 0
    s.hints = 0
    s.t0 = time.time()
    s.t_end = None
    s.won = False
    s.score = 0
    s.ai = False
    s.ai_stats = None
    s.run_ai = False
    s.compare = None
    s.msg = ("Select a cell, then choose a tower height.", "info")


def select(r, c):
    st.session_state.sel = (r, c)


def place(v: int):
    s = st.session_state
    if s.sel is None or s.ai or s.won:
        s.msg = ("Select a cell first.", "warning") if s.sel is None else s.msg
        return
    r, c = s.sel
    if (r, c) in s.puzzle.givens or s.grid[r][c] == v:
        return
    s.undo.append((r, c, s.grid[r][c]))
    s.grid[r][c] = v
    s.moves += 1
    s.msg = ("", "info")


def undo():
    s = st.session_state
    if s.ai or s.won or not s.undo:
        return
    r, c, old = s.undo.pop()
    s.grid[r][c] = old


def hint():
    s = st.session_state
    if s.ai or s.won:
        return
    kind, cell, val = sk.logical_hint(s.puzzle, s.grid)
    if kind == "contradiction":
        s.msg = ("The towers placed so far cannot lead to a solution. Check the red towers and red clues.", "error")
    elif kind == "forced":
        r, c = cell
        s.undo.append((r, c, s.grid[r][c]))
        s.grid[r][c] = val
        s.sel, s.hints = cell, s.hints + 1
        s.msg = (f"Hint: constraint propagation (AC-3) shows row {r + 1}, column {c + 1} can only be {val}.", "success")
    else:
        for r in range(s.puzzle.n):
            for c in range(s.puzzle.n):
                if s.grid[r][c] == 0:
                    s.undo.append((r, c, 0))
                    s.grid[r][c] = s.puzzle.solution[(r, c)]
                    s.sel, s.hints = (r, c), s.hints + 1
                    s.msg = ("Propagation alone is stuck, so one tower was revealed from the solution.", "warning")
                    return


def request_ai():
    s = st.session_state
    if not s.won:
        s.run_ai = True


# --------------------------------------------------------------------------- helpers
def show_svg(slot, p, grid, an, **kw):
    svg = sv.render_svg(p, grid, an, **kw)
    b64 = base64.b64encode(svg.encode()).decode()
    slot.markdown(f'<img src="data:image/svg+xml;base64,{b64}" style="width:100%"/>', unsafe_allow_html=True)


def chip(label, ok, total, bad):
    cls = "bad" if bad else ("ok" if ok == total else "")
    st.markdown(f'<div class="chip {cls}"><span>{label}</span><b>{ok}/{total}</b></div>', unsafe_allow_html=True)


def run_ai_animation(slot, progress):
    s = st.session_state
    p = s.puzzle
    trace = []
    _, stats = sk.solve_puzzle(p, trace=trace, inference="mac")
    frames = min(60, max(1, len(trace)))
    grid = [[p.givens.get((r, c), 0) for c in range(p.n)] for r in range(p.n)]
    idx = 0
    for f in range(1, frames + 1):
        target = round(len(trace) * f / frames)
        focus = None
        while idx < target:
            ev = trace[idx]
            idx += 1
            r, c = ev[1]
            grid[r][c] = ev[2] if ev[0] == "assign" else 0
            focus = (r, c)
        show_svg(slot, p, grid, sk.analyze(p, grid), ai=True, focus=focus)
        progress.progress(f / frames, text=f"CSP solver: step {idx} of {len(trace)}")
        time.sleep(0.07)
    progress.empty()
    s.grid = [[p.solution[(r, c)] for c in range(p.n)] for r in range(p.n)]
    s.ai, s.ai_stats, s.sel = True, stats.as_dict(), None
    s.msg = ("The solver finished. See the statistics below.", "success")


def compare_strategies(p):
    configs = [
        ("Plain backtracking", dict(mrv=False, inference="none")),
        ("+ MRV heuristic", dict(mrv=True, inference="none")),
        ("+ MRV + forward checking", dict(mrv=True, inference="fc")),
        ("+ MRV + AC-3 (MAC)", dict(mrv=True, inference="mac")),
        ("+ MRV + AC-3 + LCV", dict(mrv=True, inference="mac", lcv=True)),
    ]
    rows = []
    for name, kw in configs:
        sols, stt = sk.solve_puzzle(p, node_limit=60000, time_limit=3.0, **kw)
        rows.append({
            "Strategy": name,
            "Solved": "yes" if sols else "no (limit reached)",
            "Assignments tried": stt.nodes,
            "Backtracks": stt.backtracks,
            "Time (ms)": round(stt.time_ms, 1),
        })
    return rows


# --------------------------------------------------------------------------- boot
if "puzzle" not in st.session_state:
    with st.spinner("Building a puzzle..."):
        new_game(5, "medium")

s = st.session_state

with st.sidebar:
    st.title("New puzzle")
    size = st.select_slider("Board size", SIZES, value=s.n, key="size_choice")
    diff = st.radio("Difficulty", DIFFS, index=DIFFS.index(s.diff), horizontal=True, key="diff_choice",
                    format_func=str.capitalize)
    seed_text = st.text_input("Puzzle seed (optional)", value="", help="The same seed, size and difficulty always give the same puzzle.")
    if st.button("Generate puzzle", type="primary", width="stretch"):
        with st.spinner("The CSP solver is checking that the puzzle has one solution..."):
            new_game(size, diff, seed_text)
        st.rerun()
    st.caption(f"Current puzzle: {s.n}x{s.n}, {s.diff}, seed {s.seed}")
    st.divider()
    with st.expander("How to play", expanded=False):
        st.markdown(
            """
**Goal** Fill the grid with towers of height 1 to N.

**Constraint 1 - rows** A height may appear only once in each row.

**Constraint 2 - columns** A height may appear only once in each column.

**Constraint 3 - clues** A number on an edge tells how many towers you can *see* looking along that line.
Taller towers hide shorter ones. A clue of 1 means the tallest tower is right next to it.

**Playing** Click a cell in the *Select a cell* grid, then press a height.
Locked (given) towers have a gold roof. Green clues are satisfied, red ones are broken.
"""
        )

p = s.puzzle
an = sk.analyze(p, s.grid)
if an["solved"] and not s.won and not s.ai:
    s.won = True
    s.t_end = time.time()
    s.score = max(100, p.n * p.n * 45 - int(s.t_end - s.t0) * 2 - s.hints * 80)
    s.msg = (f"Solved! Score {s.score}.", "success")
    st.balloons()

st.title("SKYSCRAPERS")
st.caption("A constraint-satisfaction puzzle: every cell is a variable, the heights are its domain, the rules are constraints.")

left, right = st.columns([3, 2], gap="medium")

with left:
    board_slot = st.empty()
    progress_slot = st.empty()
    show_svg(board_slot, p, s.grid, an, selected=s.sel if not (s.ai or s.won) else None, ai=s.ai, celebrate=s.won)

with right:
    elapsed = (s.t_end or time.time()) - s.t0
    c1, c2, c3 = st.columns(3)
    c1.metric("Time", f"{int(elapsed) // 60:02d}:{int(elapsed) % 60:02d}")
    c2.metric("Moves", s.moves)
    c3.metric("Hints", s.hints)

    st.markdown("**Constraints**")
    chip("Rows: no repeated height", an["rows_ok"], p.n, an["rows_bad"])
    chip("Columns: no repeated height", an["cols_ok"], p.n, an["cols_bad"])
    chip("Clues: towers visible", an["clues_ok"], an["clues_total"], an["clues_bad"])

    locked = s.ai or s.won
    st.markdown('<div class="small">Select a cell</div>', unsafe_allow_html=True)
    for r in range(p.n):
        cols = st.columns(p.n)
        for c in range(p.n):
            v = s.grid[r][c]
            given = (r, c) in p.givens
            label = f"{v}" if v else "·"
            cols[c].button(
                label, key=f"cell_{r}_{c}", width="stretch",
                type="primary" if s.sel == (r, c) else "secondary",
                disabled=given or locked, on_click=select, args=(r, c),
                help="locked tower" if given else f"row {r + 1}, column {c + 1}",
            )
    st.markdown('<div class="small">Tower height</div>', unsafe_allow_html=True)
    pad = st.columns(p.n + 1)
    for v in range(1, p.n + 1):
        pad[v - 1].button(str(v), key=f"digit_{v}", width="stretch", disabled=locked, on_click=place, args=(v,))
    pad[p.n].button("Del", key="digit_0", width="stretch", disabled=locked, on_click=place, args=(0,))

    a1, a2, a3, a4 = st.columns(4)
    a1.button("Hint", width="stretch", disabled=locked, on_click=hint)
    a2.button("Undo", width="stretch", disabled=locked, on_click=undo)
    a3.button("Reset", width="stretch", on_click=reset_board)
    a4.button("AI Solve", width="stretch", disabled=s.won, on_click=request_ai)

    text, kind = s.msg
    if text:
        getattr(st, kind)(text)

    problems = sk.describe_violations(p, s.grid)
    if problems and not s.ai:
        with st.expander(f"Broken constraints ({len(problems)})", expanded=True):
            for m in problems:
                st.markdown(f"- {m}")

    with st.expander("How this is a CSP"):
        f = s.info
        st.markdown(
            f"- **Variables:** {f['variables']} cells\n"
            f"- **Domain:** heights 1 to {f['domain']}\n"
            f"- **Binary constraints:** {f['neq']} 'not equal' rules (rows and columns)\n"
            f"- **n-ary constraints:** {f['clue']} visibility rules (one per clue shown)\n"
            f"- Hints use constraint propagation (AC-3); *AI Solve* replays backtracking search."
        )

# --------------------------------------------------------------------------- solver run
if s.run_ai:
    s.run_ai = False
    run_ai_animation(board_slot, progress_slot)
    st.rerun()

if s.ai and s.ai_stats:
    st.subheader("Solver statistics")
    a = s.ai_stats
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Assignments tried", a["nodes"])
    m2.metric("Backtracks", a["backtracks"])
    m3.metric("Values pruned by AC-3", a["prunings"])
    m4.metric("Time", f"{a['time_ms']:.1f} ms")

st.divider()
cmp_col, _ = st.columns([2, 3])
if cmp_col.button("Compare search strategies on this puzzle"):
    with st.spinner("Running five solver configurations..."):
        s.compare = compare_strategies(p)
if s.compare:
    st.markdown("**Same puzzle, five search strategies** (each run stops after 60,000 assignments or 3 seconds)")
    st.dataframe(s.compare, hide_index=True, width="stretch")
