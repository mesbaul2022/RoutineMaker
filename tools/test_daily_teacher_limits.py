"""Regression tests for daily teacher workload caps (H12 <= 2 labs, H13 <= 3 theory),
co-taught fixed-slot role flexibility, H1/H2 pre-checks, and accurate diagnostics."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db_loader import _build_events, validate_db_problem
from routine.loader import DEFAULT_OPTIONS
from routine.models import Batch, Course, Event, Problem, Room, SESSIONAL, THEORY, Teacher
from routine.scheduler import Assignment, Solution, diagnose_infeasibility, solve_routine
from routine.timegrid import Break, Period, TimeGrid
from tools.verify import verify


def _full_day_grid(days: list[str] | None = None) -> TimeGrid:
    return TimeGrid(
        days=days or ["Monday"],
        periods=[
            Period("P1", "08:00", "08:50"),
            Period("P2", "08:50", "09:40"),
            Period("P3", "09:40", "10:30"),
            Period("P4", "10:40", "11:30"),
            Period("P5", "11:30", "12:20"),
            Period("P6", "12:20", "13:10"),
            Period("P7", "14:30", "15:20"),
            Period("P8", "15:20", "16:10"),
            Period("P9", "16:10", "17:00"),
        ],
        breaks=[
            Break("Snack break", "P3", "10:30", "10:40", 10),
            Break("Lunch & prayer", "P6", "13:10", "14:30", 80),
        ],
        lab_periods=3,
    )


def _zero_soft_opts() -> dict:
    return {
        **DEFAULT_OPTIONS,
        "weights": {k: 0 for k in DEFAULT_OPTIONS["weights"]},
        "solver": {"max_seconds": 10, "workers": 4, "log": False},
    }


def test_two_labs_plus_three_theory_same_day_allowed() -> None:
    """A teacher MAY take 2 lab sessions (6p) + 3 theory classes (3p) = 9p on the same day."""
    grid = _full_day_grid(["Monday"])
    rooms = {
        "CSE-101": Room("CSE-101", "CSE Room 101", "theory", 70),
        "CSE-103": Room("CSE-103", "CSE Lab 103", "cse_lab", 35),
    }
    batches = {
        f"b{i}": Batch(f"b{i}", f"b{i}", ["A"], ["G1"], 60, 30) for i in range(5)
    }
    t = Teacher("t1", "Prof. Busy", "BZ", max_periods_per_day=9, no_consecutive_classes=False)

    lab1 = Course("CSE9102", "Lab 1", "b0", SESSIONAL, "cse_lab", blocks_per_week=1)
    lab2 = Course("CSE9104", "Lab 2", "b1", SESSIONAL, "cse_lab", blocks_per_week=1)
    th1 = Course("CSE9101", "Th 1", "b2", THEORY, "theory", periods_per_week=1)
    th2 = Course("CSE9103", "Th 2", "b3", THEORY, "theory", periods_per_week=1)
    th3 = Course("CSE9105", "Th 3", "b4", THEORY, "theory", periods_per_week=1)

    events = [
        Event(0, lab1, "b0", "A", "G1", 3, ["t1"], "cse_lab", 30, 0),
        Event(1, lab2, "b1", "A", "G1", 3, ["t1"], "cse_lab", 30, 0),
        Event(2, th1, "b2", "A", None, 1, ["t1"], "theory", 60, 0),
        Event(3, th2, "b3", "A", None, 1, ["t1"], "theory", 60, 0),
        Event(4, th3, "b4", "A", None, 1, ["t1"], "theory", 60, 0),
    ]
    prob = Problem(grid, {"t1": t}, rooms, batches, [lab1, lab2, th1, th2, th3], events, _zero_soft_opts())

    errs, _ = validate_db_problem(prob)
    assert errs == [], f"2 labs + 3 theory in 1 day should pass validation, got: {errs}"

    sol = solve_routine(prob, two_phase=False)
    assert sol.ok, f"Expected solvable schedule for 2 labs + 3 theory, got {sol.status}"
    faults = verify(prob, sol)
    assert faults == [], f"Unexpected verifier faults: {faults}"
    print("[PASS] 2 labs + 3 theory classes on the same day is allowed & verified (H12 & H13 satisfied)!")


def test_four_theory_and_three_labs_rejected_by_h13_h12() -> None:
    """Exceeding 3 theory/day (H13) or 2 labs/day (H12) is caught by solver, validator, and verifier."""
    grid = _full_day_grid(["Monday"])
    rooms = {
        "CSE-101": Room("CSE-101", "CSE Room 101", "theory", 70),
        "CSE-103": Room("CSE-103", "CSE Lab 103", "cse_lab", 35),
    }
    batches = {f"b{i}": Batch(f"b{i}", f"b{i}", ["A"], ["G1"], 60, 30) for i in range(4)}
    t = Teacher("t1", "Prof. Cap", "CP", max_periods_per_day=9, no_consecutive_classes=False)

    # Case A: 4 theory classes in 1 day -> triggers H13
    th_courses = [Course(f"CSE100{i}", f"Th {i}", f"b{i}", THEORY, "theory", periods_per_week=1) for i in range(4)]
    th_events = [Event(i, th_courses[i], f"b{i}", "A", None, 1, ["t1"], "theory", 60, 0) for i in range(4)]
    p_h13 = Problem(grid, {"t1": t}, rooms, batches, th_courses, th_events, _zero_soft_opts())

    errs_h13, _ = validate_db_problem(p_h13)
    assert any("H13" in e for e in errs_h13), f"Expected H13 error in validator, got {errs_h13}"
    sol_h13 = solve_routine(p_h13, two_phase=False)
    assert not sol_h13.ok, "Solver must reject 4 theory classes in 1 day under H13"
    diag_h13 = diagnose_infeasibility(p_h13)
    assert any("H13" in d for d in diag_h13), f"Expected H13 diagnosis, got {diag_h13}"
    fake_sol_h13 = Solution(
        "OPTIMAL",
        [Assignment(th_events[i], "CSE-101", i) for i in range(4)],
    )
    assert any("H13" in f for f in verify(p_h13, fake_sol_h13)), "Verifier must flag H13 violation"

    # Case B: 3 labs in 1 day -> triggers H12
    lab_courses = [Course(f"CSE200{i}", f"Lab {i}", f"b{i}", SESSIONAL, "cse_lab", blocks_per_week=1) for i in range(3)]
    lab_events = [Event(i, lab_courses[i], f"b{i}", "A", "G1", 3, ["t1"], "cse_lab", 30, 0) for i in range(3)]
    p_h12 = Problem(grid, {"t1": t}, rooms, batches, lab_courses, lab_events, _zero_soft_opts())

    errs_h12, _ = validate_db_problem(p_h12)
    assert any("H12" in e for e in errs_h12), f"Expected H12 error in validator, got {errs_h12}"
    sol_h12 = solve_routine(p_h12, two_phase=False)
    assert not sol_h12.ok, "Solver must reject 3 labs in 1 day under H12"
    diag_h12 = diagnose_infeasibility(p_h12)
    assert any("H12" in d for d in diag_h12), f"Expected H12 diagnosis, got {diag_h12}"
    print("[PASS] H13 (>3 theory/day) and H12 (>2 labs/day) enforced accurately in solver, validator, diagnostics, and verifier!")


def test_cotaught_pinned_slots_and_h2_fixed_diagnostics() -> None:
    """Co-taught courses sharing 3rd pinned slot must swap cleanly; true H2 pin overlaps must never blame H10/H12."""
    grid = _full_day_grid(["Sunday", "Tuesday", "Thursday"])
    rooms = {
        "CSE-102": Room("CSE-102", "CSE Room 102", "theory", 70),
        "CSE-502": Room("CSE-502", "CSE Room 502", "theory", 70),
    }
    batches = {
        "1-2": Batch("1-2", "1-2", ["A"], ["G1"], 60, 30),
        "4-2": Batch("4-2", "4-2", ["B"], ["G1"], 60, 30),
    }
    teachers = {
        "dd": Teacher("dd", "Ms. Dola Das", "DD", max_periods_per_day=8),
        "mah": Teacher("mah", "Dr. M. Aminul Haque", "MAH", max_periods_per_day=8),
        "sh": Teacher("sh", "Mr. Md. Sakhawat Hossain", "SH", max_periods_per_day=8),
    }

    # Co-taught CSE1203 (DD + SH) and CSE4223 (MAH + SH) both pin Thu P5 as 3rd chronological slot
    # Slots on [Sunday(0..8), Tuesday(9..17), Thursday(18..26)]:
    # Sun P6 = 5, Tue P4 = 12, Thu P5 = 22 | Sun P5 = 4, Tue P6 = 14, Thu P5 = 22
    c1 = Course(
        "CSE1203", "DLD", "1-2", THEORY, "theory", periods_per_week=3,
        teacher1_id="dd", teacher2_id="sh",
        section_allowed_slots={"A": {5, 12, 22}},
        section_slot_room_rules={"A": {5: "CSE-102", 12: "CSE-102", 22: "CSE-102"}},
    )
    c2 = Course(
        "CSE4223", "DSD", "4-2", THEORY, "theory", periods_per_week=3,
        teacher1_id="mah", teacher2_id="sh",
        section_allowed_slots={"B": {4, 14, 22}},
        section_slot_room_rules={"B": {4: "CSE-502", 14: "CSE-502", 22: "CSE-502"}},
    )
    events = _build_events([c1, c2], batches, grid)
    prob = Problem(grid, teachers, rooms, batches, [c1, c2], events, _zero_soft_opts())

    errs, _ = validate_db_problem(prob)
    assert errs == [], f"Co-taught pinned overlap on Thu P5 must swap roles freely, got errors: {errs}"
    sol = solve_routine(prob, two_phase=False)
    assert sol.ok, f"Co-taught courses should solve cleanly across swapped slots, got {sol.status}"
    assert verify(prob, sol) == []

    # True single-teacher H2 fixed-slot conflict (same teacher pinned twice to Thu P5)
    c3 = Course("CSE9001", "A", "1-2", THEORY, "theory", periods_per_week=1, teacher1_id="sh", section_allowed_slots={"A": {22}})
    c4 = Course("CSE9002", "B", "4-2", THEORY, "theory", periods_per_week=1, teacher1_id="sh", section_allowed_slots={"B": {22}})
    ev_h2 = _build_events([c3, c4], batches, grid)
    prob_h2 = Problem(grid, teachers, rooms, batches, [c3, c4], ev_h2, _zero_soft_opts())
    errs_h2, _ = validate_db_problem(prob_h2)
    assert any("H2 Teacher Fixed-Slot Conflict" in e for e in errs_h2), f"Expected H2 conflict error, got {errs_h2}"
    diag_h2 = diagnose_infeasibility(prob_h2)
    assert any("H2 Teacher Fixed-Slot Collision" in d for d in diag_h2), f"Expected H2 diagnosis, got {diag_h2}"
    assert all("Combined H10/H12" not in d for d in diag_h2), f"Must NOT blame H10/H12 for H2 pin conflict: {diag_h2}"
    print("[PASS] Co-taught pinned slots swap roles cleanly AND H2 fixed-slot collisions report accurately (never falsely blaming H10/H12)!")


if __name__ == "__main__":
    test_two_labs_plus_three_theory_same_day_allowed()
    test_four_theory_and_three_labs_rejected_by_h13_h12()
    test_cotaught_pinned_slots_and_h2_fixed_diagnostics()
    print("\nALL DAILY TEACHER LIMIT & CO-TAUGHT PIN REGRESSION TESTS PASSED!")
