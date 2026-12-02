"""Database setup and SQLAlchemy models for Routine Maker."""

from contextlib import closing
from pathlib import Path
from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

DB_PATH = Path(__file__).resolve().parents[1] / "routine.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Teacher(Base):
    __tablename__ = "teachers"

    id = Column(String, primary_key=True)  # slug, e.g. "mma_hashem"
    full_name = Column(String, nullable=False)
    short_code = Column(String, nullable=False)
    department = Column(String, nullable=False, default="CSE")
    status = Column(String, nullable=False, default="active")  # "active" or "on_leave"
    max_periods_per_day = Column(Integer, nullable=False, default=5)
    no_consecutive_classes = Column(Boolean, nullable=False, default=False)  # True = strictly no consecutive classes (H10 only, S10 disabled)

    assignments = relationship("Assignment", back_populates="teacher", cascade="all, delete-orphan")
    unavailable = relationship("TeacherUnavailable", back_populates="teacher", cascade="all, delete-orphan")


class Room(Base):
    __tablename__ = "rooms"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    capacity = Column(Integer, nullable=False)


class Batch(Base):
    __tablename__ = "batches"

    id = Column(String, primary_key=True)  # e.g. "3-2"
    name = Column(String, nullable=False)
    sections = Column(String, nullable=False)  # comma-separated, e.g. "A,B"
    groups = Column(String, nullable=False)  # comma-separated, e.g. "G1,G2"
    section_size = Column(Integer, nullable=False, default=60)
    group_size = Column(Integer, nullable=False, default=30)

    status = Column(String, nullable=False, default="on")  # "on" or "off"

    courses = relationship("Course", back_populates="batch")


class Course(Base):
    __tablename__ = "courses"

    id = Column(String, primary_key=True)  # course code, e.g. "CSE1101"
    title = Column(String, nullable=False)
    batch_id = Column(String, ForeignKey("batches.id"), nullable=False)
    kind = Column(String, nullable=False)  # "theory" or "sessional"
    room_kind = Column(String, nullable=False, default="theory")
    periods_per_week = Column(Integer, nullable=True)
    blocks_per_week = Column(Integer, nullable=True)

    credit = Column(Float, nullable=True, default=3.0)
    category = Column(String, nullable=True, default=None)  # "core", "optional_ii", "optional_iii"
    allowed_rooms = Column(String, nullable=True, default=None)  # comma-separated room IDs, or NULL for category default
    section_allowed_rooms = Column(String, nullable=True, default=None)  # JSON dict {section: [room_id, ...]} or NULL
    target_sections = Column(String, nullable=True, default=None)  # comma-separated section names (e.g. "A", "B", "A,B"), or NULL for default
    paired_course_id = Column(String, ForeignKey("courses.id"), nullable=True)
    teacher1_id = Column(String, ForeignKey("teachers.id"), nullable=True)
    teacher2_id = Column(String, ForeignKey("teachers.id"), nullable=True)

    batch = relationship("Batch", back_populates="courses")
    assignments = relationship("Assignment", back_populates="course", cascade="all, delete-orphan")
    slot_rules = relationship("CourseSlotRule", back_populates="course", cascade="all, delete-orphan")
    teacher1 = relationship("Teacher", foreign_keys=[teacher1_id])
    teacher2 = relationship("Teacher", foreign_keys=[teacher2_id])


class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(String, ForeignKey("courses.id"), nullable=False)
    section = Column(String, nullable=False)
    group = Column("group", String, nullable=True)  # null for theory
    teacher_id = Column(String, ForeignKey("teachers.id"), nullable=False)

    course = relationship("Course", back_populates="assignments")
    teacher = relationship("Teacher", back_populates="assignments")


class TeacherUnavailable(Base):
    __tablename__ = "teacher_unavailable"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teacher_id = Column(String, ForeignKey("teachers.id"), nullable=False)
    day = Column(String, nullable=False)
    periods = Column(String, nullable=False)  # comma-separated period names, or "all"
    teacher = relationship("Teacher", back_populates="unavailable")


class CourseSlotRule(Base):
    __tablename__ = "course_slot_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(String, ForeignKey("courses.id"), nullable=False, index=True)
    day = Column(String, nullable=False)  # "Sunday", "Monday", ..., or "daily" / "all"
    periods = Column(String, nullable=False)  # comma-separated e.g. "P1,P2,P3" or "all"
    rule_type = Column(String, nullable=False, default="allowed")  # "allowed" (fixed/only available) or "blocked"
    section = Column(String, nullable=True, default=None)  # None / "" (All sections), "A", "B"
    room_id = Column(String, nullable=True, default=None)  # Target room ID (e.g. "CSE-101") or None for default
    note = Column(String, nullable=True, default=None)  # description / reason

    course = relationship("Course", back_populates="slot_rules")


class ScheduledAssignment(Base):
    __tablename__ = "scheduled_assignments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String, nullable=False, index=True)
    course_code = Column(String, nullable=False, index=True)
    section = Column(String, nullable=False)
    group = Column("group", String, nullable=True)
    meeting_index = Column(Integer, nullable=False, default=0)
    room_id = Column(String, nullable=False)
    start_slot = Column(Integer, nullable=False)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)


class Department(Base):
    __tablename__ = "departments"

    code = Column(String, primary_key=True)  # uppercase short code, e.g. "CSE", "CHEM", "IEM"
    name = Column(String, nullable=False)
    is_core = Column(Boolean, nullable=False, default=False)


DEFAULT_DEPARTMENTS: list[tuple[str, str, bool]] = [
    ("CSE", "Computer Science & Engineering", True),
    ("CHEM", "Chemistry", False),
    ("ECE", "Electronics & Communication Engineering", False),
    ("EEE", "Electrical & Electronic Engineering", False),
    ("HUM", "Humanities", False),
    ("IEM", "Industrial Engineering & Management", False),
    ("MATH", "Mathematics", False),
    ("ME", "Mechanical Engineering", False),
    ("PHY", "Physics", False),
]


def ensure_department_exists(db: Session, raw_code: str, name: str | None = None) -> str:
    """Normalize department code and register it in departments if missing."""
    code = (raw_code or "CSE").strip().upper() or "CSE"
    if not db.query(Department).filter_by(code=code).first():
        default_names = {c: n for c, n, _ in DEFAULT_DEPARTMENTS}
        db.add(Department(code=code, name=(name or default_names.get(code) or code).strip(), is_core=(code == "CSE")))
        db.flush()
    return code


def _migrate_schema():
    """Ensure newly added columns exist in SQLite and backfill from assignments."""
    import sqlite3
    target_db = Path(engine.url.database) if getattr(engine.url, "database", None) else DB_PATH
    with closing(sqlite3.connect(target_db)) as con:
        cur = con.cursor()

        # App settings table
        cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")

        # 0. Teachers table migration: add no_consecutive_classes flag
        cur.execute("PRAGMA table_info(teachers)")
        teacher_cols = {row[1] for row in cur.fetchall()}
        if "no_consecutive_classes" not in teacher_cols:
            cur.execute("ALTER TABLE teachers ADD COLUMN no_consecutive_classes INTEGER NOT NULL DEFAULT 0")

        # 1. Batches table migration: add status column
        cur.execute("PRAGMA table_info(batches)")
        batch_cols = {row[1] for row in cur.fetchall()}
        if "status" not in batch_cols:
            cur.execute("ALTER TABLE batches ADD COLUMN status TEXT DEFAULT 'on'")

        # Ensure the 5 running batches have status='on'
        for bid in ["1-1", "2-1", "2-2", "3-2", "4-1"]:
            cur.execute("UPDATE batches SET status = 'on' WHERE id = ? AND (status IS NULL OR status = '')", (bid,))

        # Add the 3 new inactive terms if not already present
        new_batches = [
            ("1-2", "1st Year 2nd Term", "A,B", "G1,G2", 60, 30, "off"),
            ("3-1", "3rd Year 1st Term", "A,B", "G1,G2", 60, 30, "off"),
            ("4-2", "4th Year 2nd Term", "A,B", "G1,G2", 60, 30, "off"),
        ]
        for bid, bname, bsecs, bgrps, ssize, gsize, bstatus in new_batches:
            cur.execute("SELECT id FROM batches WHERE id = ?", (bid,))
            if not cur.fetchone():
                cur.execute(
                    "INSERT INTO batches (id, name, sections, groups, section_size, group_size, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (bid, bname, bsecs, bgrps, ssize, gsize, bstatus),
                )

        # 2. Rooms migration: ensure CHEM-LAB exists
        cur.execute("SELECT id FROM rooms WHERE id = 'CHEM-LAB'")
        if not cur.fetchone():
            cur.execute("INSERT INTO rooms (id, name, kind, capacity) VALUES ('CHEM-LAB', 'Chemistry Lab', 'chem_lab', 35)")

        # 3. Courses table migration: add columns
        cur.execute("PRAGMA table_info(courses)")
        existing_cols = {row[1] for row in cur.fetchall()}

        if "credit" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN credit REAL DEFAULT 3.0")
        if "category" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN category TEXT")
        if "paired_course_id" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN paired_course_id TEXT")
        if "teacher1_id" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN teacher1_id TEXT")
        if "teacher2_id" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN teacher2_id TEXT")
        if "allowed_rooms" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN allowed_rooms TEXT DEFAULT NULL")
        if "section_allowed_rooms" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN section_allowed_rooms TEXT DEFAULT NULL")
        if "target_sections" not in existing_cols:
            cur.execute("ALTER TABLE courses ADD COLUMN target_sections TEXT DEFAULT NULL")

        # 3b. Course slot rules migration: add room_id column
        cur.execute("PRAGMA table_info(course_slot_rules)")
        slot_rule_cols = {row[1] for row in cur.fetchall()}
        if "room_id" not in slot_rule_cols:
            cur.execute("ALTER TABLE course_slot_rules ADD COLUMN room_id TEXT DEFAULT NULL")

        # Backfill teacher1_id and teacher2_id from assignments where not yet populated
        cur.execute("SELECT id, kind, blocks_per_week FROM courses")
        courses = cur.fetchall()
        for cid, kind, blocks in courses:
            cur.execute(
                "SELECT DISTINCT teacher_id FROM assignments WHERE course_id = ? ORDER BY id ASC",
                (cid,)
            )
            tids = [r[0] for r in cur.fetchall()]
            t1 = tids[0] if len(tids) > 0 else None
            t2 = tids[1] if len(tids) > 1 else None

            # Default credits
            if kind == "theory":
                cur.execute(
                    "UPDATE courses SET teacher1_id = COALESCE(teacher1_id, ?), teacher2_id = COALESCE(teacher2_id, ?), credit = COALESCE(credit, 3.0) WHERE id = ?",
                    (t1, t2, cid)
                )
            else:
                default_cr = 1.5 if (blocks or 1) == 1 else 3.0
                cur.execute(
                    "UPDATE courses SET teacher1_id = COALESCE(teacher1_id, ?), teacher2_id = COALESCE(teacher2_id, ?), credit = COALESCE(credit, ?) WHERE id = ?",
                    (t1, t2, default_cr, cid)
                )

        # Pair 0.75 cr labs for 1st year 1st term
        cur.execute("UPDATE courses SET credit = 0.75, paired_course_id = 'PHY1108' WHERE id = 'HUM1108'")
        cur.execute("UPDATE courses SET credit = 0.75, paired_course_id = 'HUM1108' WHERE id = 'PHY1108'")

        # 4. Seed courses for the 3 new terms (1-2, 3-1, 4-2) with no teachers assigned
        new_courses = [
            # --- 1st Year 2nd Term (1-2) ---
            ("CSE1203", "Digital Logic Design", "1-2", "theory", "theory", 3, None, 3.0, "core", None),
            ("CSE1204", "Digital Logic Design Laboratory", "1-2", "sessional", "hardware_lab_108", None, 1, 1.5, "core", None),
            ("CSE1205", "Object Oriented Programming", "1-2", "theory", "theory", 3, None, 3.0, "core", None),
            ("CSE1206", "Object Oriented Programming Laboratory", "1-2", "sessional", "cse_lab", None, 1, 1.5, "core", None),
            ("CHEM1207", "Chemistry", "1-2", "theory", "theory", 3, None, 3.0, "core", None),
            ("CHEM1208", "Chemistry Laboratory", "1-2", "sessional", "chem_lab", None, 1, 0.75, "core", None),
            ("EEE1207", "Basic Electrical Engineering", "1-2", "theory", "theory", 3, None, 3.0, "core", None),
            ("EEE1208", "Basic Electrical Engineering Laboratory", "1-2", "sessional", "eee_lab", None, 1, 1.5, "core", None),
            ("MATH1207", "Coordinate Geometry and Differential Equations", "1-2", "theory", "theory", 3, None, 3.0, "core", None),

            # --- 3rd Year 1st Term (3-1) ---
            ("CSE3100", "Web Programming Laboratory", "3-1", "sessional", "cse_lab", None, 1, 1.5, "core", None),
            ("CSE3101", "Operating Systems", "3-1", "theory", "theory", 3, None, 3.0, "core", None),
            ("CSE3102", "Operating Systems Laboratory", "3-1", "sessional", "cse_lab", None, 1, 1.5, "core", None),
            ("CSE3105", "Embedded Systems and Internet of Things", "3-1", "theory", "theory", 3, None, 3.0, "core", None),
            ("CSE3106", "Embedded Systems and Internet of Things Laboratory", "3-1", "sessional", "hardware_lab_107", None, 1, 0.75, "core", "CSE3120"),
            ("CSE3107", "Applied Statistics and Queuing Theory", "3-1", "theory", "theory", 3, None, 3.0, "core", None),
            ("CSE3109", "Database Systems", "3-1", "theory", "theory", 3, None, 3.0, "core", None),
            ("CSE3110", "Database Systems Laboratory", "3-1", "sessional", "cse_lab", None, 1, 1.5, "core", None),
            ("CSE3119", "Information Systems Design", "3-1", "theory", "theory", 3, None, 3.0, "core", None),
            ("CSE3120", "Information Systems Design Laboratory", "3-1", "sessional", "cse_lab", None, 1, 0.75, "core", "CSE3106"),

            # --- 4th Year 2nd Term (4-2) Core ---
            ("CSE4000", "Capstone Project/Thesis", "4-2", "sessional", "theory", None, 2, 3.0, "core", None),
            ("IEM4227", "Industrial Management", "4-2", "theory", "theory", 3, None, 3.0, "core", None),
            ("HUM4207", "Entrepreneurship Development", "4-2", "theory", "theory", 2, None, 2.0, "core", None),

            # --- 4-2 Optional-II Courses (17 Theory Electives) ---
            ("CSE4211", "Algorithm Engineering", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4213", "Fault Tolerant System", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4215", "E-Commerce", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4219", "Distributed Database Systems", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4227", "Human Computer Interaction", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4229", "Digital Forensic", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4231", "Control Systems Engineering", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4233", "Robotics", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4235", "Multimedia Technology", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4237", "Computational Geometry", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4239", "Data Mining", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4241", "Biomedical Engineering", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4243", "Parallel and Distributed Processing", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4245", "Principles of Programming Languages", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4247", "Graph Theory", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4249", "Bioinformatics", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),
            ("CSE4251", "Software Architecture", "4-2", "theory", "theory", 3, None, 3.0, "optional_ii", None),

            # --- 4-2 Optional-III Courses (5 Theory + 5 Laboratory Electives) ---
            ("CSE4203", "Peripherals and Interfacing", "4-2", "theory", "theory", 3, None, 3.0, "optional_iii", None),
            ("CSE4204", "Peripherals and Interfacing Laboratory", "4-2", "sessional", "cse_lab", None, 1, 0.75, "optional_iii", None),
            ("CSE4217", "Computer Vision", "4-2", "theory", "theory", 3, None, 3.0, "optional_iii", None),
            ("CSE4218", "Computer Vision Laboratory", "4-2", "sessional", "cse_lab", None, 1, 0.75, "optional_iii", None),
            ("CSE4221", "High Performance Computing", "4-2", "theory", "theory", 3, None, 3.0, "optional_iii", None),
            ("CSE4222", "High Performance Computing Laboratory", "4-2", "sessional", "cse_lab", None, 1, 0.75, "optional_iii", None),
            ("CSE4223", "Digital System Design", "4-2", "theory", "theory", 3, None, 3.0, "optional_iii", None),
            ("CSE4224", "Digital System Design Laboratory", "4-2", "sessional", "cse_lab", None, 1, 0.75, "optional_iii", None),
            ("CSE4225", "Real-time Embedded Systems", "4-2", "theory", "theory", 3, None, 3.0, "optional_iii", None),
            ("CSE4226", "Real-time Embedded Systems Laboratory", "4-2", "sessional", "cse_lab", None, 1, 0.75, "optional_iii", None),
        ]

        for cid, title, bid, kind, rkind, periods, blocks, credit, category, paired in new_courses:
            cur.execute("SELECT id FROM courses WHERE id = ?", (cid,))
            row = cur.fetchone()
            if not row:
                cur.execute(
                    """INSERT INTO courses
                       (id, title, batch_id, kind, room_kind, periods_per_week, blocks_per_week, credit, category, paired_course_id, teacher1_id, teacher2_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)""",
                    (cid, title, bid, kind, rkind, periods, blocks, credit, category, paired),
                )
            else:
                # Update category and credit if already present
                cur.execute(
                    "UPDATE courses SET category = COALESCE(category, ?), credit = COALESCE(credit, ?) WHERE id = ?",
                    (category, credit, cid),
                )

        # 5. One-time Chemistry & Term 1-2 initial teacher seed (never overwrite user edits on restart)
        cur.execute("SELECT value FROM app_settings WHERE key = 'legacy_chem_12_seed_v1'")
        if not cur.fetchone():
            chem_teachers = [
                ("mohammad_hasan_morshed", "Dr. Mohammad Hasan Morshed", "MHM", "CHEM", "active", 5),
                ("abm_mamun_jamal", "Dr. A. B. M. Mamun Jamal", "MJ", "CHEM", "active", 5),
                ("md_abdul_motin", "Dr. Md. Abdul Motin", "AM", "CHEM", "active", 5),
                ("md_rubel_al_mamun", "Md. Rubel Al-Mamun", "RA", "CHEM", "active", 5),
            ]
            for tid, tname, tcode, tdept, tstatus, tmax in chem_teachers:
                cur.execute("SELECT id FROM teachers WHERE id = ?", (tid,))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO teachers (id, full_name, short_code, department, status, max_periods_per_day, no_consecutive_classes) VALUES (?, ?, ?, ?, ?, ?, 0)",
                        (tid, tname, tcode, tdept, tstatus, tmax),
                    )

            # Seed Chemistry courses only when unassigned
            cur.execute(
                "UPDATE courses SET teacher1_id = COALESCE(teacher1_id, 'mohammad_hasan_morshed'), teacher2_id = COALESCE(teacher2_id, 'abm_mamun_jamal') WHERE id = 'CHEM1207'"
            )
            cur.execute(
                "UPDATE courses SET teacher1_id = COALESCE(teacher1_id, 'md_abdul_motin'), teacher2_id = COALESCE(teacher2_id, 'md_rubel_al_mamun'), room_kind = 'chem_lab', credit = 0.75 WHERE id = 'CHEM1208'"
            )

            for cid_chk, t_pair in [
                ("CHEM1207", ("mohammad_hasan_morshed", "abm_mamun_jamal")),
                ("CHEM1208", ("md_abdul_motin", "md_rubel_al_mamun")),
            ]:
                cur.execute("SELECT COUNT(*) FROM assignments WHERE course_id = ?", (cid_chk,))
                if cur.fetchone()[0] == 0:
                    if cid_chk == "CHEM1207":
                        for sec in ('A', 'B'):
                            for tid_a in t_pair:
                                cur.execute("INSERT INTO assignments (course_id, section, teacher_id) VALUES (?, ?, ?)", (cid_chk, sec, tid_a))
                    else:
                        for sec in ('A', 'B'):
                            for grp in ('G1', 'G2'):
                                for tid_a in t_pair:
                                    cur.execute("INSERT INTO assignments (course_id, section, \"group\", teacher_id) VALUES (?, ?, ?, ?)", (cid_chk, sec, grp, tid_a))

            # Ensure CSE1204/CSE1205 in batch 1-2 have initial teachers only if unassigned
            cur.execute("UPDATE courses SET teacher2_id = COALESCE(teacher2_id, 'md_badiuzzaman_shuvo') WHERE id = 'CSE1204'")
            cur.execute("UPDATE courses SET teacher1_id = COALESCE(teacher1_id, 'dola_das'), teacher2_id = COALESCE(teacher2_id, 'kazi_saeed_alam') WHERE id = 'CSE1205'")
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('legacy_chem_12_seed_v1', '1')")

        # 6. Project & Thesis courses (CSE 3200 in 3-2, CSE 4000 in 4-1 & 4-2)
        project_courses = [
            ("CSE3200", "System Development Project", "3-2", "sessional", "no_room", None, 1, 1.5, "core", None),
            ("CSE4000_41", "Capstone Project/Thesis", "4-1", "sessional", "no_room", None, 1, 1.5, "core", None),
            ("CSE4000", "Capstone Project/Thesis", "4-2", "sessional", "no_room", None, 2, 3.0, "core", None),
        ]
        for cid, title, bid, kind, rkind, periods, blocks, credit, category, paired in project_courses:
            cur.execute("SELECT id FROM courses WHERE id = ?", (cid,))
            if not cur.fetchone():
                cur.execute(
                    """INSERT INTO courses
                       (id, title, batch_id, kind, room_kind, periods_per_week, blocks_per_week, credit, category, paired_course_id, teacher1_id, teacher2_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)""",
                    (cid, title, bid, kind, rkind, periods, blocks, credit, category, paired),
                )
            else:
                cur.execute(
                    """UPDATE courses
                       SET title = ?, batch_id = ?, kind = ?, room_kind = ?, periods_per_week = ?,
                           blocks_per_week = ?, credit = ?, category = ?, teacher1_id = NULL, teacher2_id = NULL
                       WHERE id = ?""",
                    (title, bid, kind, rkind, periods, blocks, credit, category, cid),
                )
        cur.execute("DELETE FROM assignments WHERE course_id IN ('CSE3200', 'CSE4000', 'CSE4000_41')")

        # 7. Scheduled assignments table for freeze & incremental routines
        cur.execute("PRAGMA table_info(scheduled_assignments)")
        if not cur.fetchall():
            cur.execute(
                """CREATE TABLE scheduled_assignments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id TEXT NOT NULL,
                    course_code TEXT NOT NULL,
                    section TEXT NOT NULL,
                    "group" TEXT,
                    meeting_index INTEGER NOT NULL DEFAULT 0,
                    room_id TEXT NOT NULL,
                    start_slot INTEGER NOT NULL,
                    UNIQUE(batch_id, course_code, section, "group", meeting_index)
                )"""
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_sched_batch ON scheduled_assignments(batch_id)")

        # 8. Room reallocation & official room names migration
        ROOM_SPECS = [
            # Theory rooms
            ("CSE-501", "CSE Room 501", "theory", 70),
            ("CSE-502", "CSE Room 502", "theory", 70),
            ("CSE-401", "CSE Room 401", "theory", 70),
            ("CSE-402", "CSE Room 402", "theory", 70),
            ("CSE-105", "CSE Room 105", "theory", 70),
            ("CSE-306", "CSE Room 306", "theory", 70),
            ("CSE-101", "CSE Room 101", "theory", 70),
            ("CSE-102", "CSE Room 102", "theory", 70),
            # Departmental Software Labs
            ("CSE-103", "CSE Lab 103", "cse_lab", 35),
            ("CSE-104", "CSE Lab 104", "cse_lab", 35),
            ("CSE-201", "CSE Lab 201", "cse_lab", 35),
            ("CSE-202", "CSE Lab 202", "cse_lab", 35),
            ("CSE-305", "CSE Lab 305", "cse_lab", 35),
            # Departmental Hardware Labs
            ("CSE-107", "CSE Lab 107", "hardware_lab_107", 35),
            ("CSE-108", "CSE Lab 108", "hardware_lab_108", 35),
            # Non-Departmental Labs
            ("ECE-104", "ECE Lab", "ece_lab", 35),
            ("EEE-LAB", "EEE Lab", "eee_lab", 35),
            ("MECHA-LAB", "Mecha Lab", "mecha_lab", 35),
            ("CHEM-LAB", "Chemistry Lab", "chem_lab", 35),
            ("HUM-LAB", "English Language Lab", "hum_lab", 35),
            ("PHY-LAB", "Physics Lab", "phy_lab", 35),
        ]
        for rid, rname, rkind, rcap in ROOM_SPECS:
            cur.execute("SELECT id FROM rooms WHERE id = ?", (rid,))
            if cur.fetchone():
                cur.execute(
                    "UPDATE rooms SET name = ?, kind = ?, capacity = ? WHERE id = ?",
                    (rname, rkind, rcap, rid),
                )
            else:
                cur.execute(
                    "INSERT INTO rooms (id, name, kind, capacity) VALUES (?, ?, ?, ?)",
                    (rid, rname, rkind, rcap),
                )

        # Delete obsolete rooms
        obsolete_room_ids = ["B-306", "B-102", "B-105", "D-401", "D-402", "CSE-103-2", "CSE-501-sem", "CSE-104-1yr"]
        for old_id in obsolete_room_ids:
            cur.execute("DELETE FROM rooms WHERE id = ?", (old_id,))

        # Remap existing scheduled assignments to updated room IDs
        room_remapping = {
            "CSE-103-2": "CSE-103",
            "CSE-501-sem": "CSE-501",
            "CSE-104-1yr": "CSE-104",
            "B-102": "CSE-105",
            "B-105": "CSE-306",
            "B-306": "CSE-401",
            "D-401": "CSE-402",
            "D-402": "CSE-402",
        }
        for old_id, new_id in room_remapping.items():
            cur.execute(
                "UPDATE scheduled_assignments SET room_id = ? WHERE room_id = ?",
                (new_id, old_id),
            )

        # Update course room_kind, credits and assignment rules
        cur.execute("UPDATE courses SET room_kind = 'theory' WHERE kind = 'theory'")
        cur.execute("UPDATE courses SET room_kind = 'hardware_lab_107' WHERE id IN ('CSE3106', 'CSE2104')")
        cur.execute("UPDATE courses SET room_kind = 'hardware_lab_108' WHERE id = 'CSE1204'")
        cur.execute("UPDATE courses SET room_kind = 'seminar_501' WHERE id = 'CSE3230'")
        cur.execute("UPDATE courses SET room_kind = 'chem_lab' WHERE id = 'CHEM1208'")
        cur.execute("UPDATE courses SET room_kind = 'hum_lab' WHERE id = 'HUM1108'")
        cur.execute("UPDATE courses SET room_kind = 'phy_lab' WHERE id = 'PHY1108'")

        # User specified lab course assignments:
        # EEE Lab: EEE1208 (1.50 Cr.), EEE2118 (.75 Cr.)
        # Mecha Lab: ME2170 (.75 Cr.)
        # ECE Lab: ECE2214 (.75 Cr.)
        cur.execute("UPDATE courses SET room_kind = 'eee_lab', credit = 1.5, blocks_per_week = 1 WHERE id = 'EEE1208'")
        cur.execute("UPDATE courses SET room_kind = 'eee_lab', credit = 0.75, blocks_per_week = 1 WHERE id = 'EEE2118'")
        cur.execute("UPDATE courses SET room_kind = 'mecha_lab', credit = 0.75, blocks_per_week = 1 WHERE id = 'ME2170'")
        cur.execute("UPDATE courses SET room_kind = 'ece_lab', credit = 0.75, blocks_per_week = 1 WHERE id = 'ECE2214'")

        # Remap any old scheduled assignments to the appropriate new lab rooms
        cur.execute("UPDATE scheduled_assignments SET room_id = 'EEE-LAB' WHERE course_code IN ('EEE1208', 'EEE2118')")
        cur.execute("UPDATE scheduled_assignments SET room_id = 'MECHA-LAB' WHERE course_code = 'ME2170'")
        cur.execute("UPDATE scheduled_assignments SET room_id = 'ECE-104' WHERE course_code = 'ECE2214'")

        # All remaining sessional courses (except project/thesis which have no physical room) are software labs
        cur.execute(
            "UPDATE courses SET room_kind = 'cse_lab' WHERE kind = 'sessional' AND id NOT IN ('CSE3200', 'CSE4000', 'CSE4000_41', 'CSE3106', 'CSE2104', 'CSE1204', 'CSE3230', 'CHEM1208', 'HUM1108', 'PHY1108', 'EEE1208', 'EEE2118', 'ME2170', 'ECE2208', 'ECE2214')"
        )
        cur.execute("UPDATE courses SET room_kind = 'no_room' WHERE id IN ('CSE3200', 'CSE4000', 'CSE4000_41')")
        cur.execute("UPDATE scheduled_assignments SET room_id = 'NO_ROOM' WHERE course_code LIKE '%3200%' OR course_code LIKE '%4000%'")

        # 7. Departments table & initial seed (one-time via app_settings so deletions persist across restarts)
        cur.execute(
            "CREATE TABLE IF NOT EXISTS departments (code TEXT PRIMARY KEY, name TEXT NOT NULL, is_core INTEGER NOT NULL DEFAULT 0)"
        )
        default_name_map = {code: name for code, name, _ in DEFAULT_DEPARTMENTS}

        cur.execute("SELECT value FROM app_settings WHERE key = 'departments_seeded_v1'")
        if not cur.fetchone():
            for d_code, d_name, d_core in DEFAULT_DEPARTMENTS:
                cur.execute(
                    "INSERT OR IGNORE INTO departments (code, name, is_core) VALUES (?, ?, ?)",
                    (d_code, d_name, 1 if d_core else 0),
                )
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('departments_seeded_v1', '1')")

        # Sync any existing teacher departments into departments table
        cur.execute("SELECT DISTINCT department FROM teachers WHERE department IS NOT NULL AND TRIM(department) != ''")
        for (raw_dept,) in cur.fetchall():
            d_code = raw_dept.strip().upper()
            cur.execute(
                "INSERT OR IGNORE INTO departments (code, name, is_core) VALUES (?, ?, ?)",
                (d_code, default_name_map.get(d_code, d_code), 1 if d_code == "CSE" else 0),
            )

        # 8. One-time seed for IEM department & its two faculty members
        cur.execute("SELECT value FROM app_settings WHERE key = 'iem_teachers_seeded_v1'")
        if not cur.fetchone():
            cur.execute(
                "INSERT OR IGNORE INTO departments (code, name, is_core) VALUES (?, ?, 0)",
                ("IEM", default_name_map["IEM"]),
            )
            iem_teachers = [
                ("jahid_hasan_ashik", "Mr. Jahid Hasan Ashik", "JHA", "IEM", "active", 5),
                ("kazi_md_tanvir_anzum", "Mr. Kazi Md. Tanvir Anzum", "KMTA", "IEM", "active", 5),
            ]
            for tid, tname, tcode, tdept, tstatus, tmax in iem_teachers:
                cur.execute("SELECT id FROM teachers WHERE id = ? OR UPPER(short_code) = ?", (tid, tcode))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO teachers (id, full_name, short_code, department, status, max_periods_per_day, no_consecutive_classes) VALUES (?, ?, ?, ?, ?, ?, 0)",
                        (tid, tname, tcode, tdept, tstatus, tmax),
                    )
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('iem_teachers_seeded_v1', '1')")

        # 9. One-time backfill of target_sections for existing optional courses whose allowed slot rules
        #    exclusively target a single section (so Sec A / Sec B electives stay isolated per section).
        cur.execute("SELECT value FROM app_settings WHERE key = 'optional_target_sections_v1'")
        if not cur.fetchone():
            from routine.models import infer_sections_from_allowed_rules

            cur.execute("SELECT id, sections FROM batches")
            batch_secs_map = {
                bid: [s.strip() for s in (secs or "").split(",") if s.strip()]
                for bid, secs in cur.fetchall()
            }
            cur.execute(
                "SELECT id, batch_id FROM courses WHERE category IN ('optional_ii', 'optional_iii') AND (target_sections IS NULL OR TRIM(target_sections) = '')"
            )
            for cid, bid in cur.fetchall():
                b_secs = batch_secs_map.get(bid, ["A", "B"])
                cur.execute(
                    "SELECT section FROM course_slot_rules WHERE course_id = ? AND LOWER(COALESCE(rule_type, 'allowed')) = 'allowed'",
                    (cid,),
                )
                rule_secs = [r[0] for r in cur.fetchall()]
                inferred = infer_sections_from_allowed_rules(rule_secs, b_secs)
                if inferred:
                    target_str = ",".join(inferred)
                    cur.execute("UPDATE courses SET target_sections = ? WHERE id = ?", (target_str, cid))
                    placeholders = ",".join("?" for _ in inferred)
                    allowed_upper = [s.upper() for s in inferred]
                    cur.execute(
                        f"DELETE FROM assignments WHERE course_id = ? AND UPPER(section) NOT IN ({placeholders})",
                        (cid, *allowed_upper),
                    )
                    cur.execute(
                        f"DELETE FROM scheduled_assignments WHERE batch_id = ? AND course_code = ? AND UPPER(section) NOT IN ({placeholders})",
                        (bid, cid, *allowed_upper),
                    )
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('optional_target_sections_v1', '1')")

        con.commit()


def init_db():
    Base.metadata.create_all(bind=engine)
    _migrate_schema()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def save_solution_assignments(db: Session, assignments, batch_ids_to_replace: list[str] | None = None) -> int:
    """Save solved assignments to scheduled_assignments table.

    If batch_ids_to_replace is provided, only deletes and overwrites assignments
    for those batches. If None, overwrites all assignments present in the solution.
    """
    if not assignments:
        return 0

    if batch_ids_to_replace is None:
        batch_ids_to_replace = list(dict.fromkeys(a.event.batch_id for a in assignments))

    # Remove existing assignments for the batches being updated
    if batch_ids_to_replace:
        db.query(ScheduledAssignment).filter(
            ScheduledAssignment.batch_id.in_(batch_ids_to_replace)
        ).delete(synchronize_session=False)

    saved_count = 0
    for a in assignments:
        ev = a.event
        if ev.batch_id in batch_ids_to_replace:
            rec = ScheduledAssignment(
                batch_id=ev.batch_id,
                course_code=ev.course.code,
                section=ev.section,
                group=ev.group,
                meeting_index=ev.meeting_index,
                room_id=a.room_id,
                start_slot=a.start,
            )
            db.add(rec)
            saved_count += 1

    db.commit()
    return saved_count


def get_scheduled_batches_summary(db: Session) -> dict[str, int]:
    """Return dictionary of batch_id -> count of scheduled classes."""
    from sqlalchemy import func
    rows = (
        db.query(ScheduledAssignment.batch_id, func.count(ScheduledAssignment.id))
        .group_by(ScheduledAssignment.batch_id)
        .all()
    )
    return {r[0]: r[1] for r in rows}


def get_saved_placements_map(db: Session, batch_ids: list[str]) -> dict[tuple, tuple[str, int]]:
    """Return map of (batch_id, course_code, section, group, meeting_index) -> (room_id, start_slot)."""
    rows = (
        db.query(ScheduledAssignment)
        .filter(ScheduledAssignment.batch_id.in_(batch_ids))
        .all()
    )
    return {
        (r.batch_id, r.course_code, r.section, r.group, r.meeting_index): (r.room_id, r.start_slot)
        for r in rows
    }


def get_teacher_unavailability_records(db: Session, teacher_id: str) -> list[TeacherUnavailable]:
    """Retrieve all unavailability rules configured for a teacher."""
    return (
        db.query(TeacherUnavailable)
        .filter(TeacherUnavailable.teacher_id == teacher_id)
        .order_by(TeacherUnavailable.id.asc())
        .all()
    )


def set_teacher_unavailability_rules(db: Session, teacher_id: str, rules: list[dict]) -> list[TeacherUnavailable]:
    """Atomically replace all unavailability rules for a teacher."""
    db.query(TeacherUnavailable).filter(TeacherUnavailable.teacher_id == teacher_id).delete()
    created = []
    for r in rules:
        day = (r.get("day") or "").strip()
        periods = (r.get("periods") or "").strip()
        if not day or not periods:
            continue
        rec = TeacherUnavailable(
            teacher_id=teacher_id,
            day=day,
            periods=periods,
        )
        db.add(rec)
        created.append(rec)
    db.commit()
    return created


def clear_teacher_unavailability(db: Session, teacher_id: str) -> int:
    """Clear all unavailability rules for a teacher."""
    deleted = db.query(TeacherUnavailable).filter(TeacherUnavailable.teacher_id == teacher_id).delete()
    db.commit()
    return deleted


def delete_teacher_unavailability_rule(db: Session, rule_id: int) -> bool:
    """Delete a single unavailability rule by id."""
    rule = db.query(TeacherUnavailable).filter(TeacherUnavailable.id == rule_id).first()
    if not rule:
        return False
    db.delete(rule)
    db.commit()
    return True


# -----------------------------------------------------------------------------
# Course Slot Availability & Fixed Slot Helpers (Constraint 3)
# -----------------------------------------------------------------------------

def get_course_slot_rules(db: Session, course_id: str) -> list[CourseSlotRule]:
    """Retrieve all slot availability / fixed slot rules configured for a course."""
    return (
        db.query(CourseSlotRule)
        .filter(CourseSlotRule.course_id == course_id)
        .order_by(CourseSlotRule.id.asc())
        .all()
    )


def set_course_slot_rules(db: Session, course_id: str, rules: list[dict]) -> list[CourseSlotRule]:
    """Atomically replace all slot rules for a course."""
    db.query(CourseSlotRule).filter(CourseSlotRule.course_id == course_id).delete()
    created = []
    for r in rules:
        day = (r.get("day") or "").strip()
        periods = (r.get("periods") or "").strip()
        rule_type = (r.get("rule_type") or "allowed").strip().lower()
        section = (r.get("section") or "").strip() or None
        room_id = (r.get("room_id") or "").strip() or None
        note = (r.get("note") or "").strip() or None
        if not day or not periods:
            continue
        rec = CourseSlotRule(
            course_id=course_id,
            day=day,
            periods=periods,
            rule_type=rule_type,
            section=section,
            room_id=room_id,
            note=note,
        )
        db.add(rec)
        created.append(rec)
    db.commit()
    return created


def clear_course_slot_rules(db: Session, course_id: str) -> int:
    """Clear all slot rules for a course."""
    deleted = db.query(CourseSlotRule).filter(CourseSlotRule.course_id == course_id).delete()
    db.commit()
    return deleted


def delete_course_slot_rule(db: Session, rule_id: int) -> bool:
    """Delete a single course slot rule by id."""
    rule = db.query(CourseSlotRule).filter(CourseSlotRule.id == rule_id).first()
    if not rule:
        return False
    db.delete(rule)
    db.commit()
    return True


# -----------------------------------------------------------------------------
# Time Grid Settings Storage
# -----------------------------------------------------------------------------

def get_db_time_grid_config(con_or_db) -> dict:
    """Retrieve saved time grid configuration from DB, falling back to default."""
    import json
    from routine.timegrid import DEFAULT_TIME_GRID_CONFIG
    try:
        if isinstance(con_or_db, Session):
            setting = con_or_db.query(AppSetting).filter_by(key="time_grid").first()
            if setting and setting.value:
                return json.loads(setting.value)
        else:
            cur = con_or_db.cursor()
            cur.execute("SELECT value FROM app_settings WHERE key = 'time_grid'")
            row = cur.fetchone()
            if row and row[0]:
                return json.loads(row[0])
    except Exception:
        pass
    return dict(DEFAULT_TIME_GRID_CONFIG)


def save_db_time_grid_config(con_or_db, config: dict) -> dict:
    """Save time grid configuration to DB."""
    import json
    val_str = json.dumps(config)
    if isinstance(con_or_db, Session):
        setting = con_or_db.query(AppSetting).filter_by(key="time_grid").first()
        if not setting:
            setting = AppSetting(key="time_grid", value=val_str)
            con_or_db.add(setting)
        else:
            setting.value = val_str
        con_or_db.commit()
    else:
        cur = con_or_db.cursor()
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('time_grid', ?)", (val_str,))
        con_or_db.commit()
    return config


def reset_db_time_grid_config(con_or_db) -> dict:
    """Reset time grid configuration to KUET CSE defaults."""
    from routine.timegrid import DEFAULT_TIME_GRID_CONFIG
    return save_db_time_grid_config(con_or_db, dict(DEFAULT_TIME_GRID_CONFIG))


