"""Tests for optional-course section offering scope (target_sections) across DB, API, bulk I/O, and scheduler."""

from __future__ import annotations

from contextlib import closing
import sqlite3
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
from app.db_loader import _build_events, load_problem_from_db  # noqa: E402
from routine.loader import DEFAULT_OPTIONS  # noqa: E402
from routine.models import (  # noqa: E402
    Batch,
    Course,
    Problem,
    Room,
    SESSIONAL,
    THEORY,
    Teacher,
    format_target_sections,
    infer_sections_from_allowed_rules,
    parse_target_sections,
)
from routine.report import write_html  # noqa: E402
from routine.scheduler import solve_routine  # noqa: E402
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


def test_section_helpers() -> None:
    assert parse_target_sections("B", ["A", "B"]) == ["B"]
    assert parse_target_sections(["b", "a", "b"], ["A", "B"]) == ["A", "B"]
    assert parse_target_sections("ALL", ["A", "B"]) == []
    assert format_target_sections(["B", "A"], ["A", "B"]) == "A,B"
    assert format_target_sections("", ["A", "B"]) is None

    assert infer_sections_from_allowed_rules(["B", "B", "B"], ["A", "B"]) == ["B"]
    assert infer_sections_from_allowed_rules(["A1", "A2"], ["A", "B"]) == ["A"]
    assert infer_sections_from_allowed_rules(["B", "ALL"], ["A", "B"]) is None
    assert infer_sections_from_allowed_rules(["A", "B"], ["A", "B"]) is None
    assert infer_sections_from_allowed_rules([], ["A", "B"]) is None


def test_scheduler_and_report_single_section_optional() -> None:
    grid = _mini_grid()
    rooms = {
        "CSE-501": Room("CSE-501", "CSE Room 501", "theory", 70),
        "CSE-502": Room("CSE-502", "CSE Room 502", "theory", 70),
        "CSE-305": Room("CSE-305", "CSE Lab 305", "cse_lab", 35),
        "CSE-202": Room("CSE-202", "CSE Lab 202", "cse_lab", 35),
    }
    batches = {"4-2": Batch("4-2", "4th Year 2nd Term", ["A", "B"], ["G1", "G2"], 60, 30)}
    teachers = {
        "ss": Teacher("ss", "Prof. SS", "SS", max_periods_per_day=5),
        "man": Teacher("man", "Mr. MAN", "MAN", max_periods_per_day=5),
        "sa": Teacher("sa", "Mr. SA", "SA", max_periods_per_day=5),
        "abmah": Teacher("abmah", "Prof. ABMAH", "ABMAH", max_periods_per_day=5),
        "ksa": Teacher("ksa", "Mr. KSA", "KSA", max_periods_per_day=5),
        "sh": Teacher("sh", "Mr. SH", "SH", max_periods_per_day=5),
    }

    # CSE4233 offered ONLY to Section B; CSE4241 offered ONLY to Section A
    # Paired 0.75-cr labs CSE4218 (Sec A Only) & CSE4224 (Sec B Only) must remain unpaired G1/G2 cleanly
    c4233 = Course(
        "CSE4233", "Robotics", "4-2", THEORY, "theory", periods_per_week=3, credit=3.0,
        teacher1_id="ss", teacher2_id="man", category="optional_ii", allowed_sections=["B"],
        section_allowed_slots={"B": {3, 12, 21}},
        section_slot_room_rules={"B": {3: "CSE-502", 12: "CSE-502", 21: "CSE-502"}},
    )
    c4241 = Course(
        "CSE4241", "Biomedical Engineering", "4-2", THEORY, "theory", periods_per_week=3, credit=3.0,
        teacher1_id="sa", teacher2_id="abmah", category="optional_ii", allowed_sections=["A"],
        section_allowed_slots={"A": {3, 12, 21}},
        section_slot_room_rules={"A": {3: "CSE-501", 12: "CSE-501", 21: "CSE-501"}},
    )
    c4218 = Course(
        "CSE4218", "Computer Vision Lab", "4-2", SESSIONAL, "cse_lab", blocks_per_week=1, credit=0.75,
        paired_course_id="CSE4224", teacher1_id="ksa", teacher2_id="man",
        category="optional_iii", allowed_sections=["A"],
        section_allowed_slots={"A": {24, 25, 26}},
        section_slot_room_rules={"A": {24: "CSE-305", 25: "CSE-305", 26: "CSE-305"}},
    )
    c4224 = Course(
        "CSE4224", "Digital System Design Lab", "4-2", SESSIONAL, "cse_lab", blocks_per_week=1, credit=0.75,
        paired_course_id="CSE4218", teacher1_id="ss", teacher2_id="sh",
        category="optional_iii", allowed_sections=["B"],
        section_allowed_slots={"B": {24, 25, 26}},
        section_slot_room_rules={"B": {24: "CSE-202", 25: "CSE-202", 26: "CSE-202"}},
    )

    courses = [c4233, c4241, c4218, c4224]
    events = _build_events(courses, batches, grid)

    secs_by_course = {}
    for ev in events:
        secs_by_course.setdefault(ev.course.code, set()).add(ev.section)
    assert secs_by_course == {
        "CSE4233": {"B"},
        "CSE4241": {"A"},
        "CSE4218": {"A"},
        "CSE4224": {"B"},
    }
    for ev in events:
        if ev.course.code in ("CSE4218", "CSE4224"):
            assert ev.paired_event_id is None
            assert ev.group == "G1/G2"

    opts = {
        **DEFAULT_OPTIONS,
        "weights": {k: 0 for k in DEFAULT_OPTIONS["weights"]},
        "solver": {"max_seconds": 10, "workers": 4, "log": False},
    }
    problem = Problem(grid=grid, teachers=teachers, rooms=rooms, batches=batches, courses=courses, events=events, options=opts)
    sol = solve_routine(problem)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    faults = verify(problem, sol)
    assert not faults, f"Unexpected faults: {faults}"

    with tempfile.TemporaryDirectory() as td:
        out_html = Path(td) / "report.html"
        write_html(problem, sol, out_html)
        html_txt = out_html.read_text(encoding="utf-8")
        assert "[Sec B Only]" in html_txt
        assert "[Sec A Only]" in html_txt


def test_api_db_auto_scope_patch_migration_and_bulk_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "test.db"
        url = f"sqlite:///{db_path.as_posix()}"
        eng = create_engine(url, connect_args={"check_same_thread": False})
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)

        orig_db_engine = app_db.engine
        orig_db_session = app_db.SessionLocal
        orig_db_url = app_db.DATABASE_URL
        orig_db_path = app_db.DB_PATH

        app_db.DB_PATH = db_path
        app_db.DATABASE_URL = url
        app_db.engine = eng
        app_db.SessionLocal = SessionLocal

        try:
            app_db.init_db()

            with SessionLocal() as sess:
                if not sess.query(app_db.Batch).filter_by(id="4-2").first():
                    sess.add(app_db.Batch(id="4-2", name="4th Year 2nd Term", sections="A,B", groups="G1,G2", section_size=60, group_size=30, status="on"))
                if not sess.query(app_db.Room).filter_by(id="CSE-502").first():
                    sess.add(app_db.Room(id="CSE-502", name="CSE Room 502", kind="theory", capacity=70))
                if not sess.query(app_db.Teacher).filter_by(id="muhammad_sheikh_sadi").first():
                    sess.add(app_db.Teacher(id="muhammad_sheikh_sadi", full_name="Dr. Muhammad Sheikh Sadi", short_code="SS", department="CSE", status="active", max_periods_per_day=5))
                if not sess.query(app_db.Course).filter_by(id="CSE4233").first():
                    sess.add(app_db.Course(id="CSE4233", title="Robotics", batch_id="4-2", kind="theory", room_kind="theory", periods_per_week=3, credit=3.0, category="optional_ii"))
                sess.commit()

                app_main.update_batch_status("4-2", app_main.BatchStatusUpdate(status="on"), db=sess)
                app_main.assign_course_teachers(
                    "CSE4233", app_main.CourseTeachersSave(teacher1_id="muhammad_sheikh_sadi"), db=sess
                )

                # Configure Section B allowed rules ONLY -> auto-scopes CSE4233 to ["B"]
                avail_req = app_main.CourseAvailabilitySaveRequest(
                    rules=[
                        app_main.CourseSlotRuleIn(day="Sunday", periods="P4", rule_type="allowed", section="B", room_id="CSE-502"),
                        app_main.CourseSlotRuleIn(day="Monday", periods="P4", rule_type="allowed", section="B", room_id="CSE-502"),
                        app_main.CourseSlotRuleIn(day="Tuesday", periods="P4", rule_type="allowed", section="B", room_id="CSE-502"),
                    ]
                )
                avail_out = app_main.update_course_availability("CSE4233", avail_req, db=sess)
                assert avail_out.effective_target_sections == ["B"]

                assign_secs = {a.section for a in sess.query(app_db.Assignment).filter_by(course_id="CSE4233").all()}
                assert assign_secs == {"B"}, f"Expected only section B assignments, got {assign_secs}"

                prob = load_problem_from_db(sess)
                c4233_secs = {ev.section for ev in prob.events if ev.course.code == "CSE4233"}
                assert c4233_secs == {"B"}

                # Explicit override back to ["A", "B"] must stay both sections even with B-only rules
                out_ab = app_main.update_course_target_sections(
                    "CSE4233", app_main.CourseTargetSectionsSave(target_sections=["A", "B"]), db=sess
                )
                assert out_ab.effective_target_sections == ["A", "B"]

                # Restrict to ["A"] via PATCH
                out_a = app_main.update_course_target_sections(
                    "CSE4233", app_main.CourseTargetSectionsSave(target_sections=["A"]), db=sess
                )
                assert out_a.effective_target_sections == ["A"]

                # Verify Bulk CSV export + import preserves Target Sections column cleanly
                csv_bytes, _, _ = bulk_io.export_courses(sess, fmt="csv", batch_id="4-2")
                csv_text = csv_bytes.decode("utf-8-sig")
                assert "Target Sections" in csv_text.splitlines()[0]

                res_imp = bulk_io.import_courses_data(
                    csv_bytes, "courses.csv", sess, sync_assignments_fn=app_main._sync_course_assignments
                )
                assert res_imp["updated"] >= 1
                c_row = sess.query(app_db.Course).filter_by(id="CSE4233").first()
                assert c_row.category == "optional_ii"
                assert c_row.target_sections == "A"

                # Simulate legacy DB row (assignments for both A & B, target_sections=None) and verify _migrate_schema backfill
                c_row.target_sections = None
                app_main._sync_course_assignments(c_row, sess)
                sess.commit()

            with closing(sqlite3.connect(db_path)) as con:
                con.execute("DELETE FROM app_settings WHERE key = 'optional_target_sections_v1'")
                con.commit()

            app_db._migrate_schema()
            with SessionLocal() as sess:
                c_row_after = sess.query(app_db.Course).filter_by(id="CSE4233").first()
                assert c_row_after.target_sections == "B", f"Migration should backfill B, got {c_row_after.target_sections!r}"
                assign_after = {a.section for a in sess.query(app_db.Assignment).filter_by(course_id="CSE4233").all()}
                assert assign_after == {"B"}, f"Migration should prune stale section A assignments, got {assign_after}"
        finally:
            app_db.DB_PATH = orig_db_path
            app_db.DATABASE_URL = orig_db_url
            app_db.engine = orig_db_engine
            app_db.SessionLocal = orig_db_session
            eng.dispose()


if __name__ == "__main__":
    test_section_helpers()
    print("[PASS] test_section_helpers")
    test_scheduler_and_report_single_section_optional()
    print("[PASS] test_scheduler_and_report_single_section_optional")
    test_api_db_auto_scope_patch_migration_and_bulk_roundtrip()
    print("[PASS] test_api_db_auto_scope_patch_migration_and_bulk_roundtrip")
    print("ALL OPTIONAL SECTION SCOPE TESTS PASSED!")
