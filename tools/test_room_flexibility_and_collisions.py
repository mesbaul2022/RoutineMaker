"""Regression tests for:
1. Soft theory homeroom preference vs custom rooms (same or different per section).
2. Per-section custom allowed rooms (`section_allowed_rooms`) & bulk CSV round-trip.
3. Exact forced-bundle (co-taught fixed slots) & frozen-placement H1/H2/H3 collision detection.
"""

from __future__ import annotations

import copy
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import app.bulk_io as bulk_io  # noqa: E402
import app.db as app_db  # noqa: E402
import app.main as app_main  # noqa: E402
from app.db_loader import _build_events, load_problem_from_db, validate_db_problem  # noqa: E402
from routine.loader import DEFAULT_OPTIONS  # noqa: E402
from routine.models import (  # noqa: E402
    Batch,
    Course,
    Problem,
    Room,
    THEORY,
    Teacher,
    find_fixed_slot_collisions,
    format_section_allowed_rooms,
    parse_section_allowed_rooms,
)
from routine.scheduler import diagnose_infeasibility, solve_routine  # noqa: E402
from routine.timegrid import Break, Period, TimeGrid  # noqa: E402
from tools.verify import verify  # noqa: E402


def _mini_grid() -> TimeGrid:
    return TimeGrid(
        days=["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"],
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


def test_custom_same_room_and_soft_homeroom_fallback() -> None:
    """Section A & Section B may share one custom room (e.g. CSE-105), or auto-fallback when default homeroom is busy."""
    grid = _mini_grid()
    rooms = {
        "CSE-105": Room("CSE-105", "CSE Room 105", "theory", 70),
        "CSE-306": Room("CSE-306", "CSE Room 306", "theory", 70),
    }
    batches = {"2-2": Batch("2-2", "2nd Year 2nd Term", ["A", "B"], ["G1", "G2"], 60, 30)}
    teachers = {
        "t1": Teacher("t1", "T1", "T1", max_periods_per_day=5),
        "t2": Teacher("t2", "T2", "T2", max_periods_per_day=5),
        "t3": Teacher("t3", "T3", "T3", max_periods_per_day=5),
    }

    # Case A: Both Section A and Section B assigned custom room CSE-105 (same single room)
    c1 = Course("CSE2201", "Algorithms", "2-2", THEORY, "theory", periods_per_week=3, teacher1_id="t1", allowed_rooms=["CSE-105"])
    # Case B: Per-section custom room: Sec A -> CSE-105, Sec B -> CSE-306
    c2 = Course(
        "CSE2209", "TOC", "2-2", THEORY, "theory", periods_per_week=2, teacher1_id="t2",
        section_allowed_rooms={"A": ["CSE-105"], "B": ["CSE-306"]},
    )
    # Case C: Auto (no allowed_rooms): defaults softly to 2-2|A=CSE-105, 2-2|B=CSE-306,
    #         OR falls back cleanly if CSE-306 is occupied!
    c3 = Course("HUM2207", "Economics", "2-2", THEORY, "theory", periods_per_week=2, teacher1_id="t3")

    events = _build_events([c1, c2, c3], batches, grid)
    opts = {
        **DEFAULT_OPTIONS,
        "home_rooms": {"2-2|A": "CSE-105", "2-2|B": "CSE-306"},
        "weights": {k: 0 for k in DEFAULT_OPTIONS["weights"]},
        "solver": {"max_seconds": 10, "workers": 4, "log": False},
    }
    opts["weights"]["homeroom_preference"] = 10

    problem = Problem(grid=grid, teachers=teachers, rooms=rooms, batches=batches, courses=[c1, c2, c3], events=events, options=opts)
    sol = solve_routine(problem)
    assert sol.ok
    assert not verify(problem, sol)

    c1_rooms_a = {a.room_id for a in sol.assignments if a.event.course.code == "CSE2201" and a.event.section == "A"}
    c1_rooms_b = {a.room_id for a in sol.assignments if a.event.course.code == "CSE2201" and a.event.section == "B"}
    assert c1_rooms_a == {"CSE-105"} and c1_rooms_b == {"CSE-105"}, f"Expected both CSE-105, got A={c1_rooms_a}, B={c1_rooms_b}"

    c2_rooms_a = {a.room_id for a in sol.assignments if a.event.course.code == "CSE2209" and a.event.section == "A"}
    c2_rooms_b = {a.room_id for a in sol.assignments if a.event.course.code == "CSE2209" and a.event.section == "B"}
    assert c2_rooms_a == {"CSE-105"} and c2_rooms_b == {"CSE-306"}

    # Remove CSE-306 entirely from rooms to prove Auto course (c3 Sec B) falls back to CSE-105 without crashing!
    p_no306 = copy.deepcopy(problem)
    del p_no306.rooms["CSE-306"]
    p_no306.events = [ev for ev in p_no306.events if ev.course.code != "CSE2209"]  # CSE2209 B explicitly requested CSE-306
    sol2 = solve_routine(p_no306)
    assert sol2.ok
    assert not verify(p_no306, sol2)
    c3_b_rooms = {a.room_id for a in sol2.assignments if a.event.course.code == "HUM2207" and a.event.section == "B"}
    assert c3_b_rooms == {"CSE-105"}


def test_saturated_bundle_collision_detected_precisely() -> None:
    """Co-taught fixed slots sharing an unavoidable day+period (e.g. HUM2207 B vs MATH2207 B Wed P3) must report exact H1/H3 errors."""
    grid = _mini_grid()
    rooms = {"CSE-105": Room("CSE-105", "CSE Room 105", "theory", 70)}
    batches = {"2-2": Batch("2-2", "2nd Year 2nd Term", ["A", "B"], ["G1", "G2"], 60, 30)}
    teachers = {
        "t1": Teacher("t1", "Prof. One", "P1"),
        "t2": Teacher("t2", "Prof. Two", "P2"),
        "t3": Teacher("t3", "Prof. Three", "P3"),
        "t4": Teacher("t4", "Prof. Four", "P4"),
    }
    # Both courses are co-taught (3 meetings, len(starts)=3) and share slot 29 (Wednesday P3) in Sec B & CSE-105
    c_hum = Course(
        "HUM2207", "Economics", "2-2", THEORY, "theory", periods_per_week=3,
        teacher1_id="t1", teacher2_id="t2", allowed_rooms=["CSE-105"],
        section_allowed_slots={"B": {12, 29, 37}},
        section_slot_room_rules={"B": {12: "CSE-105", 29: "CSE-105", 37: "CSE-105"}},
        allowed_sections=["B"],
    )
    c_math = Course(
        "MATH2207", "Math", "2-2", THEORY, "theory", periods_per_week=3,
        teacher1_id="t3", teacher2_id="t4", allowed_rooms=["CSE-105"],
        section_allowed_slots={"B": {2, 13, 29}},
        section_slot_room_rules={"B": {2: "CSE-105", 13: "CSE-105", 29: "CSE-105"}},
        allowed_sections=["B"],
    )

    events = _build_events([c_hum, c_math], batches, grid)
    problem = Problem(grid=grid, teachers=teachers, rooms=rooms, batches=batches, courses=[c_hum, c_math], events=events, options=copy.deepcopy(DEFAULT_OPTIONS))

    errs, _ = validate_db_problem(problem)
    joined = "\n".join(errs)
    assert "Wednesday P3" in joined, f"Expected exact Wednesday P3 slot in validation errors: {joined}"
    assert "HUM2207" in joined and "MATH2207" in joined
    assert "CSE Room 105" in joined

    diag = diagnose_infeasibility(problem)
    assert any("Wednesday P3" in msg and "HUM2207" in msg and "MATH2207" in msg for msg in diag), f"Unexpected diag: {diag}"


def test_per_section_rooms_api_and_bulk_roundtrip() -> None:
    parsed = parse_section_allowed_rooms("A:CSE-105; B:CSE-306", ["A", "B"])
    assert parsed == {"A": ["CSE-105"], "B": ["CSE-306"]}
    assert format_section_allowed_rooms({"a": ["CSE-105"], "b": ["CSE-105"]}, ["A", "B"]) == '{"A": ["CSE-105"], "B": ["CSE-105"]}'

    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "room_test.db"
        url = f"sqlite:///{db_path.as_posix()}"
        eng = create_engine(url, connect_args={"check_same_thread": False})
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)

        orig_path, orig_url, orig_eng, orig_sess = app_db.DB_PATH, app_db.DATABASE_URL, app_db.engine, app_db.SessionLocal
        app_db.DB_PATH, app_db.DATABASE_URL, app_db.engine, app_db.SessionLocal = db_path, url, eng, SessionLocal
        try:
            app_db.init_db()
            with SessionLocal() as sess:
                if not sess.query(app_db.Batch).filter_by(id="2-2").first():
                    sess.add(app_db.Batch(id="2-2", name="2nd Year 2nd Term", sections="A,B", groups="G1,G2", section_size=60, group_size=30, status="on"))
                if not sess.query(app_db.Room).filter_by(id="CSE-105").first():
                    sess.add(app_db.Room(id="CSE-105", name="CSE Room 105", kind="theory", capacity=70))
                if not sess.query(app_db.Room).filter_by(id="CSE-306").first():
                    sess.add(app_db.Room(id="CSE-306", name="CSE Room 306", kind="theory", capacity=70))
                sess.commit()

                created = app_main.create_course(
                    app_main.CourseCreate(
                        id="CSE2201",
                        title="Algorithms",
                        batch_id="2-2",
                        kind="theory",
                        room_kind="theory",
                        periods_per_week=3,
                        credit=3.0,
                        category="core",
                        section_allowed_rooms={"A": ["CSE-105"], "B": ["CSE-306"]},
                    ),
                    db=sess,
                )
                assert created.section_allowed_rooms == {"A": ["CSE-105"], "B": ["CSE-306"]}

                csv_bytes, _, _ = bulk_io.export_courses(sess, fmt="csv", batch_id="2-2")
                assert "A:CSE-105; B:CSE-306" in csv_bytes.decode("utf-8-sig")

                res = bulk_io.import_courses_data(csv_bytes, "courses.csv", sess)
                assert res["updated"] == 1
                row = sess.query(app_db.Course).filter_by(id="CSE2201").first()
                assert parse_section_allowed_rooms(row.section_allowed_rooms) == {"A": ["CSE-105"], "B": ["CSE-306"]}
                assert row.allowed_rooms is None
        finally:
            app_db.DB_PATH, app_db.DATABASE_URL, app_db.engine, app_db.SessionLocal = orig_path, orig_url, orig_eng, orig_sess
            eng.dispose()


if __name__ == "__main__":
    test_custom_same_room_and_soft_homeroom_fallback()
    print("[PASS] test_custom_same_room_and_soft_homeroom_fallback")
    test_saturated_bundle_collision_detected_precisely()
    print("[PASS] test_saturated_bundle_collision_detected_precisely")
    test_per_section_rooms_api_and_bulk_roundtrip()
    print("[PASS] test_per_section_rooms_api_and_bulk_roundtrip")
    print("ALL ROOM FLEXIBILITY & FIXED-SLOT DIAGNOSTIC TESTS PASSED!")
