"""Verification suite for Per-Teacher Consecutive Classes Flag (H10 vs S10)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from routine.loader import DEFAULT_OPTIONS
from routine.models import Batch, Course, Event, Problem, Room, Teacher, THEORY
from routine.scheduler import Assignment, RoutineScheduler, Solution, solve_routine
from routine.timegrid import Break, Period, TimeGrid
from tools.verify import verify


def _make_grid() -> TimeGrid:
    return TimeGrid(
        days=["Sunday", "Monday"],
        periods=[
            Period("P1", "08:00", "08:50"),
            Period("P2", "08:50", "09:40"),
            Period("P3", "09:40", "10:30"),
            Period("P4", "10:40", "11:30"),
        ],
        breaks=[Break("Snack break", "P3", "10:30", "10:40", 10)],
        lab_periods=3,
    )


def _base_options() -> dict:
    return {
        **DEFAULT_OPTIONS,
        "weights": {
            **DEFAULT_OPTIONS["weights"],
            "cohort_gap": 0,
            "teacher_gap": 0,
            "last_period": 0,
            "teacher_daily_overload": 0,
            "consecutive_overrun": 0,
            "room_churn": 0,
            "theory_slot_priority": 0,
            "block_gap": 0,
            "lab_room_priority": 0,
            "same_course_consecutive": 30,
            "teacher_extra_lab_day": 0,
        },
        "solver": {"max_seconds": 15, "workers": 4, "log": False},
    }


def test_flag_on_forbids_both_same_and_different_course_consecutive() -> None:
    """Flag ON teacher cannot take consecutive classes of SAME course or DIFF courses."""
    grid = _make_grid()  # Day 0 has slots 0(P1), 1(P2), 2(P3), 3(P4); Snack break (P3,P4) is adjacent
    rooms = {
        "R1": Room("R1", "Room 1", "theory", 70),
        "R2": Room("R2", "Room 2", "theory", 70),
    }
    batch = Batch("1-2", "1st Year 2nd Term", ["A", "B"], ["G1"], 60, 30)
    t_strict = Teacher("t_strict", "Prof. Strict", "STR", max_periods_per_day=8, no_consecutive_classes=True)

    c1 = Course("CSE1203", "Course 1", "1-2", THEORY, "theory", periods_per_week=2)
    c2 = Course("CSE1205", "Course 2", "1-2", THEORY, "theory", periods_per_week=1)

    # Case A: Same course back-to-back ONLY slots {0, 1} allowed for strict teacher -> INFEASIBLE!
    events_same = [
        Event(0, c1, "1-2", "A", None, 1, ["t_strict"], "theory", 60, 0, allowed_slots={0}),
        Event(1, c1, "1-2", "B", None, 1, ["t_strict"], "theory", 60, 0, allowed_slots={1}),
    ]
    p_same_forced = Problem(grid, {"t_strict": t_strict}, rooms, {"1-2": batch}, [c1], events_same, _base_options())
    sol_same = solve_routine(p_same_forced, two_phase=False)
    assert not sol_same.ok, "Expected Flag ON teacher forced into same-course P1+P2 to be INFEASIBLE!"

    # Verify independent checker catches same-course consecutive violation for Flag ON teacher
    bad_sol_same = Solution("FEASIBLE", [Assignment(events_same[0], "R1", 0), Assignment(events_same[1], "R2", 1)])
    faults_same = verify(p_same_forced, bad_sol_same)
    assert any("H10" in f for f in faults_same), f"Verifier should catch Flag ON same-course consecutive: {faults_same}"

    # Case B: Different courses forced adjacent across Snack Break P3 (2) and P4 (3) -> INFEASIBLE!
    events_diff = [
        Event(0, c1, "1-2", "A", None, 1, ["t_strict"], "theory", 60, 0, allowed_slots={2}),
        Event(1, c2, "1-2", "B", None, 1, ["t_strict"], "theory", 60, 0, allowed_slots={3}),
    ]
    p_diff_forced = Problem(grid, {"t_strict": t_strict}, rooms, {"1-2": batch}, [c1, c2], events_diff, _base_options())
    sol_diff = solve_routine(p_diff_forced, two_phase=False)
    assert not sol_diff.ok, "Expected Flag ON teacher forced into P3+P4 diff courses to be INFEASIBLE!"

    bad_sol_diff = Solution("FEASIBLE", [Assignment(events_diff[0], "R1", 2), Assignment(events_diff[1], "R2", 3)])
    faults_diff = verify(p_diff_forced, bad_sol_diff)
    assert any("H10" in f for f in faults_diff), f"Verifier should catch Flag ON diff-course consecutive: {faults_diff}"

    # Case C: Non-consecutive slots {0, 2} (P1 and P3) succeed with 0 S10 bonus terms
    events_ok = [
        Event(0, c1, "1-2", "A", None, 1, ["t_strict"], "theory", 60, 0, allowed_slots={0, 1}),
        Event(1, c1, "1-2", "B", None, 1, ["t_strict"], "theory", 60, 0, allowed_slots={1, 2}),
    ]
    p_ok = Problem(grid, {"t_strict": t_strict}, rooms, {"1-2": batch}, [c1], events_ok, _base_options())
    sched = RoutineScheduler(p_ok)
    sched.build()
    assert len(sched.bonus_terms.get("same_course_consecutive", [])) == 0, "S10 bonus vars must NOT be built for Flag ON teacher!"
    sol_ok = sched.solve()
    assert sol_ok.ok, f"Expected non-consecutive P1 & P3 placement to succeed: {sol_ok.status}"
    assert verify(p_ok, sol_ok) == [], f"Unexpected verify faults: {verify(p_ok, sol_ok)}"
    slots_used = sorted(a.start for a in sol_ok.assignments)
    assert slots_used == [0, 2], f"Expected non-consecutive slots [0, 2], got {slots_used}"
    print("[PASS] Flag ON strictly forbids same-course AND diff-course consecutive classes & disables S10!")


def test_flag_off_allows_both_and_maximizes_same_course() -> None:
    """Flag OFF teacher CAN take consecutive diff/same courses and prefers same-course via S10."""
    grid = _make_grid()
    rooms = {
        "R1": Room("R1", "Room 1", "theory", 70),
        "R2": Room("R2", "Room 2", "theory", 70),
    }
    b1 = Batch("1-2", "1st Year 2nd Term", ["A", "B"], ["G1"], 60, 30)
    b2 = Batch("2-2", "2nd Year 2nd Term", ["A", "B"], ["G1"], 60, 30)
    t_flex = Teacher("t_flex", "Prof. Flex", "FLX", max_periods_per_day=8, no_consecutive_classes=False)

    c1 = Course("CSE1203", "Course 1", "1-2", THEORY, "theory", periods_per_week=1)
    c2 = Course("CSE2203", "Course 2", "2-2", THEORY, "theory", periods_per_week=1)

    # Case A: Forced consecutive different courses P1 (0) + P2 (1) -> FEASIBLE & 0 faults!
    events_diff = [
        Event(0, c1, "1-2", "A", None, 1, ["t_flex"], "theory", 60, 0, allowed_slots={0}),
        Event(1, c2, "2-2", "B", None, 1, ["t_flex"], "theory", 60, 0, allowed_slots={1}),
    ]
    p_diff = Problem(grid, {"t_flex": t_flex}, rooms, {"1-2": b1, "2-2": b2}, [c1, c2], events_diff, _base_options())
    sol_diff = solve_routine(p_diff, two_phase=False)
    assert sol_diff.ok, f"Expected Flag OFF teacher allowed consecutive diff courses, got {sol_diff.status}"
    faults_diff = verify(p_diff, sol_diff)
    assert faults_diff == [], f"Unexpected faults for Flag OFF: {faults_diff}"

    # Case B: Same course Sec A and Sec B on Day 0 -> solver chooses back-to-back via S10 (-30 bonus)
    events_same = [
        Event(0, c1, "1-2", "A", None, 1, ["t_flex"], "theory", 60, 0, allowed_slots={0, 1, 2}),
        Event(1, c1, "1-2", "B", None, 1, ["t_flex"], "theory", 60, 0, allowed_slots={0, 1, 2}),
    ]
    p_same = Problem(grid, {"t_flex": t_flex}, rooms, {"1-2": b1}, [c1], events_same, _base_options())
    sol_same = solve_routine(p_same, two_phase=False)
    assert sol_same.ok
    faults_same = verify(p_same, sol_same)
    assert faults_same == [], f"Unexpected faults: {faults_same}"
    assert sol_same.penalties.get("same_course_consecutive", 0) >= 1, (
        f"Expected S10 same-course consecutive pair for Flag OFF teacher, got {sol_same.penalties}"
    )
    print("[PASS] Flag OFF allows consecutive diff courses AND maximizes same-course consecutive via S10!")


def test_db_loader_validator_capacity_check() -> None:
    """Pre-solve validator honors no_consecutive_classes capacity vs flexible capacity."""
    from app.db_loader import _max_teacher_capacity_under_h4_h10

    grid = TimeGrid(
        days=["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"],
        periods=[Period(f"P{i+1}", "08:00", "08:50") for i in range(9)],
        breaks=[
            Break("Snack", "P3", "10:30", "10:40", 10),
            Break("Lunch", "P6", "13:10", "14:30", 80),
        ],
        lab_periods=3,
    )
    rooms = {"R1": Room("R1", "R1", "theory", 70), "R2": Room("R2", "R2", "theory", 70)}
    batch = Batch("1-2", "1-2", ["A", "B", "C", "D", "E", "F"], ["G1"], 60, 30)
    c1 = Course("CSE1201", "C1", "1-2", THEORY, "theory", periods_per_week=5)
    c2 = Course("CSE1203", "C2", "1-2", THEORY, "theory", periods_per_week=5)
    evs = [
        Event(i, c1 if i % 2 == 0 else c2, "1-2", sec, None, 1, ["t1"], "theory", 60, k)
        for i, (sec, k) in enumerate([(s, m) for s in ["A", "B", "C", "D", "E", "F"] for m in range(5)])
    ]
    feas_map = {e.eid: set(grid.theory_start_slots()) for e in evs}

    opts_uncapped = {**_base_options(), "max_teacher_theory_per_day": None}
    t_strict = Teacher("t1", "Strict", "ST", max_periods_per_day=8, no_consecutive_classes=True)
    p_strict = Problem(grid, {"t1": t_strict}, rooms, {"1-2": batch}, [c1, c2], evs, opts_uncapped)
    cap_strict, ok_strict = _max_teacher_capacity_under_h4_h10("t1", evs, p_strict, feas_map)
    assert ok_strict and cap_strict == 25, f"Expected 25 max non-consecutive theory slots (5/day * 5 days), got {cap_strict}"

    t_flex = Teacher("t1", "Flex", "FL", max_periods_per_day=8, no_consecutive_classes=False)
    # With default H13 (max 3 theory classes/day), 0-lab pure theory is capped at 15/week (3/day x 5 days)
    p_flex_capped = Problem(grid, {"t1": t_flex}, rooms, {"1-2": batch}, [c1, c2], evs, _base_options())
    cap_capped, ok_capped = _max_teacher_capacity_under_h4_h10("t1", evs, p_flex_capped, feas_map)
    assert ok_capped and cap_capped == 15, f"Expected 15 max pure-theory slots under H13 (3/day * 5 days), got {cap_capped}"

    # When H13 is disabled, full week holds up to 45 flexible slots
    p_flex = Problem(grid, {"t1": t_flex}, rooms, {"1-2": batch}, [c1, c2], evs, opts_uncapped)
    cap_flex, ok_flex = _max_teacher_capacity_under_h4_h10("t1", evs, p_flex, feas_map)
    assert ok_flex and cap_flex == 45, f"Expected 45 flexible slots without daily theory cap, got {cap_flex}"
    print("[PASS] Pre-solve exact DP capacity respects Flag ON (25 max non-consecutive) vs Flag OFF (15 with H13 / 45 uncapped)!")


if __name__ == "__main__":
    test_flag_on_forbids_both_same_and_different_course_consecutive()
    test_flag_off_allows_both_and_maximizes_same_course()
    test_db_loader_validator_capacity_check()
    print("\nALL SOLVER & VALIDATOR FLAG UNIT TESTS PASSED!")
