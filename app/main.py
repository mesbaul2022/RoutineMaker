"""FastAPI Backend Application for Class Routine Generator."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status, UploadFile, File, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from routine.models import (
    format_section_allowed_rooms,
    format_target_sections,
    infer_sections_from_allowed_rules,
    parse_section_allowed_rooms,
    parse_target_sections,
)
from routine.report import write_csv, write_html
from routine.scheduler import diagnose_infeasibility, solve_routine
from tools.verify import verify

from .bulk_io import (
    generate_csv_template,
    generate_excel_template,
    export_teachers,
    export_courses,
    export_rooms,
    export_all_in_one,
    import_teachers_data,
    import_courses_data,
    import_rooms_data,
    import_all_in_one_workbook,
)

from .db import (
    Assignment as AssignmentModel,
    Batch as BatchModel,
    Course as CourseModel,
    CourseSlotRule as CourseSlotRuleModel,
    Department as DepartmentModel,
    Room as RoomModel,
    ScheduledAssignment as ScheduledAssignmentModel,
    Teacher as TeacherModel,
    TeacherUnavailable as TeacherUnavailableModel,
    clear_course_slot_rules,
    clear_teacher_unavailability,
    delete_course_slot_rule,
    delete_teacher_unavailability_rule,
    ensure_department_exists,
    get_course_slot_rules,
    get_db,
    get_db_time_grid_config,
    get_saved_placements_map,
    get_scheduled_batches_summary,
    get_teacher_unavailability_records,
    init_db,
    reset_db_time_grid_config,
    save_db_time_grid_config,
    save_solution_assignments,
    set_course_slot_rules,
    set_teacher_unavailability_rules,
)
from .db_loader import _load_config, load_problem_from_db, validate_db_problem
from routine.timegrid import (
    DEFAULT_TIME_GRID_CONFIG,
    compute_time_grid_details,
    build_time_grid_from_config,
)

BATCH_ORDER = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "out"
STATIC_DIR = ROOT / "app" / "static"

app = FastAPI(title="KUET CSE Routine Generator API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory storage for latest generation result
latest_generation_result: Optional[dict] = None


@app.on_event("startup")
def on_startup():
    init_db()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    STATIC_DIR.mkdir(parents=True, exist_ok=True)


# -----------------------------------------------------------------------------
# Pydantic Schemas
# -----------------------------------------------------------------------------


class TeacherBase(BaseModel):
    full_name: str
    short_code: str
    department: str = "CSE"
    status: str = "active"  # "active" or "on_leave"
    max_periods_per_day: int = Field(default=5, ge=1, le=9)
    no_consecutive_classes: bool = False  # True = Flag ON (H10 strict, S10 disabled)


class TeacherCreate(TeacherBase):
    id: Optional[str] = None


class TeacherUpdate(BaseModel):
    full_name: Optional[str] = None
    short_code: Optional[str] = None
    department: Optional[str] = None
    status: Optional[str] = None
    max_periods_per_day: Optional[int] = Field(default=None, ge=1, le=9)
    no_consecutive_classes: Optional[bool] = None


class TeacherStatusUpdate(BaseModel):
    status: str


class TeacherConsecutiveFlagUpdate(BaseModel):
    no_consecutive_classes: bool


class DepartmentCreate(BaseModel):
    code: str
    name: Optional[str] = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    name: str
    is_core: bool = False
    teacher_count: int = 0


class TeacherAvailabilityRuleOut(BaseModel):
    id: Optional[int] = None
    day: str
    periods: str
    description: Optional[str] = None


class TeacherAvailabilityRuleIn(BaseModel):
    id: Optional[int] = None
    day: str
    periods: str


class TeacherAvailabilitySaveRequest(BaseModel):
    rules: List[TeacherAvailabilityRuleIn] = []


class TeacherAvailabilityOut(BaseModel):
    teacher_id: str
    teacher_name: str
    short_code: str
    department: str
    status: str
    rules: List[TeacherAvailabilityRuleOut] = []
    blocked_slots: List[int] = []
    total_blocked_periods: int = 0


class TeacherOut(TeacherBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    unavailable_count: int = 0
    unavailable_summary: str = "Full Week"


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    sections: list[str]
    groups: list[str]
    section_size: int
    group_size: int
    status: str = "on"
    has_routine: bool = False


class BatchStatusUpdate(BaseModel):
    status: str  # "on" or "off"


class RoomBase(BaseModel):
    name: str
    kind: str
    capacity: int = 70


class RoomCreate(RoomBase):
    id: str


class RoomUpdate(BaseModel):
    name: Optional[str] = None
    kind: Optional[str] = None
    capacity: Optional[int] = None


class RoomOut(RoomBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    room_code: Optional[str] = None
    category: Optional[str] = None


class CourseBase(BaseModel):
    title: str
    batch_id: str
    kind: str  # "theory" or "sessional"
    room_kind: str = "theory"
    periods_per_week: Optional[int] = None
    blocks_per_week: Optional[int] = None
    credit: Optional[float] = 3.0
    category: Optional[str] = None  # "core", "optional_ii", "optional_iii"
    allowed_rooms: Optional[List[str]] = None  # Specific assigned room codes/IDs
    section_allowed_rooms: Optional[Dict[str, List[str]]] = None  # Per-section specific room codes/IDs
    target_sections: Optional[List[str]] = None  # Optional section restriction e.g. ["A"] or ["B"]
    paired_course_id: Optional[str] = None
    teacher1_id: Optional[str] = None
    teacher2_id: Optional[str] = None


class CourseCreate(CourseBase):
    id: str  # e.g. "CSE1101"


class CourseUpdate(BaseModel):
    title: Optional[str] = None
    batch_id: Optional[str] = None
    kind: Optional[str] = None
    room_kind: Optional[str] = None
    periods_per_week: Optional[int] = None
    blocks_per_week: Optional[int] = None
    credit: Optional[float] = None
    category: Optional[str] = None
    allowed_rooms: Optional[List[str]] = None
    section_allowed_rooms: Optional[Dict[str, List[str]]] = None
    target_sections: Optional[List[str]] = None
    paired_course_id: Optional[str] = None
    teacher1_id: Optional[str] = None
    teacher2_id: Optional[str] = None


class CourseOut(CourseBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    display_code: Optional[str] = None
    effective_target_sections: List[str] = Field(default_factory=list)
    target_sections_inferred: bool = False
    teacher1_name: Optional[str] = None
    teacher1_short: Optional[str] = None
    teacher2_name: Optional[str] = None
    teacher2_short: Optional[str] = None
    slot_rule_count: int = 0
    slot_rule_summary: str = "Unrestricted"


class CourseSlotRuleIn(BaseModel):
    id: Optional[int] = None
    day: str
    periods: str
    rule_type: str = "allowed"  # "allowed" or "blocked"
    section: Optional[str] = None  # None/empty for all sections, or "A", "B"
    room_id: Optional[str] = None  # Target room ID (e.g. "CSE-101") or None for default
    note: Optional[str] = None


class CourseSlotRuleOut(BaseModel):
    id: int
    course_id: str
    day: str
    periods: str
    rule_type: str  # "allowed" or "blocked"
    section: Optional[str] = None
    room_id: Optional[str] = None
    room_name: Optional[str] = None
    note: Optional[str] = None
    description: Optional[str] = None


class CourseAvailabilitySaveRequest(BaseModel):
    rules: List[CourseSlotRuleIn] = []


class CourseAvailabilityOut(BaseModel):
    course_id: str
    course_title: str
    batch_id: str
    kind: str
    category: Optional[str] = None
    room_kind: Optional[str] = None
    credit: float
    allowed_rooms: Optional[List[str]] = None
    section_allowed_rooms: Optional[Dict[str, List[str]]] = None
    target_sections: Optional[List[str]] = None
    effective_target_sections: List[str] = Field(default_factory=list)
    sections: List[str] = []
    rules: List[CourseSlotRuleOut] = []
    allowed_slots: List[int] = []
    blocked_slots: List[int] = []
    section_allowed_slots: dict[str, List[int]] = {}
    section_blocked_slots: dict[str, List[int]] = {}
    summary: str = "Unrestricted"
    rule_count: int = 0


class CourseTargetSectionsSave(BaseModel):
    target_sections: Optional[List[str]] = None


class CourseTeachersSave(BaseModel):
    teacher1_id: Optional[str] = None
    teacher2_id: Optional[str] = None


class AssignmentCreate(BaseModel):
    course_id: str
    section: str
    group: Optional[str] = None
    teacher_id: str


class AssignmentSlotSave(BaseModel):
    course_id: str
    section: str
    group: Optional[str] = None
    teacher_ids: list[str]


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    course_id: str
    section: str
    group: Optional[str] = None
    teacher_id: str
    teacher_name: Optional[str] = None
    teacher_short: Optional[str] = None
    teacher_status: Optional[str] = None
    teacher_department: Optional[str] = None


class GenerateRequest(BaseModel):
    seconds: Optional[float] = None
    mode: Optional[str] = "incremental"  # "incremental" or "full"
    frozen_batches: Optional[List[str]] = None


class BreakConfig(BaseModel):
    name: str = "Break"
    after_period: str = "P3"
    duration_minutes: int = 15


class TimeGridConfigPayload(BaseModel):
    day_start: str = "08:00"
    period_duration_minutes: int = 50
    periods_per_day: int = 9
    lab_periods: int = 3
    days: List[str] = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"]
    breaks: List[BreakConfig] = []


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------


def slugify(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")
    return cleaned or "teacher"


def describe_availability_rule(day: str, periods: str) -> str:
    d = (day or "").strip()
    p = (periods or "").strip()
    d_lower = d.lower()
    p_lower = p.lower()
    day_label = "Daily" if d_lower in ("daily", "all", "*") else d.capitalize()

    if p_lower in ("all", "*"):
        per_label = "All Periods (Full Day)"
    elif p_lower in ("p1,p2,p3", "p1, p2, p3"):
        per_label = "08:00 AM – 10:30 AM (P1–P3)"
    elif p_lower in ("p4,p5,p6", "p4, p5, p6"):
        per_label = "10:40 AM – 01:10 PM (P4–P6)"
    elif p_lower in ("p7,p8,p9", "p7, p8, p9"):
        per_label = "02:30 PM – 05:00 PM (P7–P9)"
    else:
        per_label = p.upper()

    return f"{day_label}: {per_label}"


def compute_teacher_unavailable_info(
    teacher: TeacherModel, db: Session, grid=None
) -> tuple[int, str, list[TeacherAvailabilityRuleOut], list[int]]:
    rules_raw = (
        db.query(TeacherUnavailableModel)
        .filter(TeacherUnavailableModel.teacher_id == teacher.id)
        .order_by(TeacherUnavailableModel.id.asc())
        .all()
    )
    if grid is None:
        grid, _ = _load_config()

    day_name_map = {d.lower(): i for i, d in enumerate(grid.days)}
    period_name_map = {p.name.lower(): i for i, p in enumerate(grid.periods)}

    blocked_slots: set[int] = set()
    if teacher.status == "on_leave":
        blocked_slots.update(range(grid.n_slots))

    rule_outs: list[TeacherAvailabilityRuleOut] = []
    for r in rules_raw:
        desc = describe_availability_rule(r.day, r.periods)
        rule_outs.append(TeacherAvailabilityRuleOut(id=r.id, day=r.day, periods=r.periods, description=desc))

        day_str = (r.day or "").strip().lower()
        if day_str in ("all", "daily", "*"):
            day_indices = list(range(grid.n_days))
        elif day_str in day_name_map:
            day_indices = [day_name_map[day_str]]
        else:
            match = None
            for d_idx, d_name in enumerate(grid.days):
                if d_name.lower() == day_str:
                    match = d_idx
                    break
            day_indices = [match] if match is not None else []
            if not day_indices:
                try:
                    day_indices = [grid.day_index(r.day.strip())]
                except Exception:
                    pass

        periods_str = (r.periods or "").strip().lower()
        if periods_str in ("all", "*"):
            period_indices = list(range(grid.n_periods))
        else:
            period_indices = []
            for token in periods_str.split(","):
                token = token.strip().lower()
                if not token:
                    continue
                if token in period_name_map:
                    period_indices.append(period_name_map[token])
                else:
                    try:
                        period_indices.append(grid.period_index(token.upper()))
                    except Exception:
                        pass

        for day_i in day_indices:
            for p_i in period_indices:
                blocked_slots.add(grid.slot(day_i, p_i))

    total_blocked = len(blocked_slots)
    if teacher.status == "on_leave":
        summary = "On Leave (All slots blocked)"
    elif total_blocked == 0:
        summary = "Full Week (Available)"
    elif len(rule_outs) == 1:
        summary = rule_outs[0].description or f"Restricted ({total_blocked} slots)"
    else:
        summary = f"{len(rule_outs)} rules ({total_blocked} slots blocked)"

    return total_blocked, summary, rule_outs, sorted(list(blocked_slots))


def _teacher_to_out(teacher: TeacherModel, db: Session, grid=None) -> TeacherOut:
    total_blocked, summary, _, _ = compute_teacher_unavailable_info(teacher, db, grid)
    return TeacherOut(
        id=teacher.id,
        full_name=teacher.full_name,
        short_code=teacher.short_code,
        department=teacher.department,
        status=teacher.status,
        max_periods_per_day=teacher.max_periods_per_day,
        no_consecutive_classes=bool(getattr(teacher, "no_consecutive_classes", False)),
        unavailable_count=total_blocked,
        unavailable_summary=summary,
    )


# -----------------------------------------------------------------------------
# Time Grid & Class Schedule Customizer API
# -----------------------------------------------------------------------------


@app.get("/api/time-grid")
def get_time_grid(db: Session = Depends(get_db)):
    """Retrieve currently active department time grid configuration and computed timeline."""
    config = get_db_time_grid_config(db)
    computed = compute_time_grid_details(config)
    return {
        "config": config,
        "computed": computed,
        "is_default": config == DEFAULT_TIME_GRID_CONFIG,
    }


@app.post("/api/time-grid")
def save_time_grid(payload: TimeGridConfigPayload, db: Session = Depends(get_db)):
    """Save custom department-wide time grid parameters (class number, duration, breaks)."""
    config = payload.model_dump()
    if config["period_duration_minutes"] <= 0:
        raise HTTPException(status_code=400, detail="Period duration must be greater than 0.")
    if config["periods_per_day"] < 4 or config["periods_per_day"] > 16:
        raise HTTPException(status_code=400, detail="Periods per day must be between 4 and 16.")
    if not config["days"]:
        raise HTTPException(status_code=400, detail="At least one working day must be selected.")

    saved_cfg = save_db_time_grid_config(db, config)
    computed = compute_time_grid_details(saved_cfg)
    return {
        "config": saved_cfg,
        "computed": computed,
        "is_default": saved_cfg == DEFAULT_TIME_GRID_CONFIG,
        "message": "Department time slots successfully updated.",
    }


@app.post("/api/time-grid/preview")
def preview_time_grid(payload: TimeGridConfigPayload):
    """Calculate and preview daily timeline from candidate settings without saving."""
    config = payload.model_dump()
    computed = compute_time_grid_details(config)
    return {
        "config": config,
        "computed": computed,
    }


@app.post("/api/time-grid/reset")
def reset_time_grid(db: Session = Depends(get_db)):
    """Reset department time slots to KUET CSE institutional defaults (8:00 AM – 5:00 PM)."""
    reset_cfg = reset_db_time_grid_config(db)
    computed = compute_time_grid_details(reset_cfg)
    return {
        "config": reset_cfg,
        "computed": computed,
        "is_default": True,
        "message": "Time slots successfully reset to default schedule.",
    }


# -----------------------------------------------------------------------------
# Departments API
# -----------------------------------------------------------------------------


def _department_counts(db: Session) -> dict[str, int]:
    rows = db.query(TeacherModel.department, func.count(TeacherModel.id)).group_by(TeacherModel.department).all()
    return {str(dept).upper(): int(cnt) for dept, cnt in rows if dept}


@app.get("/api/departments", response_model=List[DepartmentOut])
def list_departments(db: Session = Depends(get_db)):
    counts = _department_counts(db)
    depts = db.query(DepartmentModel).all()
    existing_codes = {d.code for d in depts}
    # Ensure any department present on teachers exists
    for code in counts:
        if code not in existing_codes:
            ensure_department_exists(db, code)
            existing_codes.add(code)
            depts = db.query(DepartmentModel).all()
    db.commit()
    depts_sorted = sorted(depts, key=lambda d: (0 if d.code == "CSE" else 1, d.code))
    return [
        DepartmentOut(
            code=d.code,
            name=d.name,
            is_core=bool(d.is_core or d.code == "CSE"),
            teacher_count=counts.get(d.code, 0),
        )
        for d in depts_sorted
    ]


@app.post("/api/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)):
    code = re.sub(r"\s+", "", (payload.code or "").strip().upper())
    if not re.fullmatch(r"[A-Z0-9_-]{2,15}", code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department code must be 2–15 characters (letters, numbers, '-' or '_').",
        )
    if db.query(DepartmentModel).filter_by(code=code).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Department '{code}' already exists.",
        )
    dept_name = (payload.name or "").strip() or code
    dept = DepartmentModel(code=code, name=dept_name, is_core=(code == "CSE"))
    db.add(dept)
    db.commit()
    db.refresh(dept)
    counts = _department_counts(db)
    return DepartmentOut(
        code=dept.code,
        name=dept.name,
        is_core=bool(dept.is_core),
        teacher_count=counts.get(dept.code, 0),
    )


@app.delete("/api/departments/{dept_code}")
def delete_department(dept_code: str, db: Session = Depends(get_db)):
    code = (dept_code or "").strip().upper()
    dept = db.query(DepartmentModel).filter_by(code=code).first()
    if not dept:
        raise HTTPException(status_code=404, detail=f"Department '{code}' not found.")
    if dept.is_core or code == "CSE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove the core departmental category 'CSE'.",
        )
    assigned_count = db.query(TeacherModel).filter(TeacherModel.department == code).count()
    if assigned_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot remove department '{code}' because {assigned_count} teacher(s) are assigned to it. Reassign or remove those teachers first.",
        )
    db.delete(dept)
    db.commit()
    return {"ok": True, "code": code, "message": f"Department '{code}' removed successfully."}


# -----------------------------------------------------------------------------
# Teachers API
# -----------------------------------------------------------------------------


@app.get("/api/teachers", response_model=List[TeacherOut])
def list_teachers(
    department: Optional[str] = None,
    status: Optional[str] = None,
    no_consecutive: Optional[bool] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(TeacherModel)
    if department:
        query = query.filter(TeacherModel.department == department)
    if status:
        query = query.filter(TeacherModel.status == status)
    if no_consecutive is not None:
        query = query.filter(TeacherModel.no_consecutive_classes == bool(no_consecutive))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (TeacherModel.full_name.ilike(term))
            | (TeacherModel.short_code.ilike(term))
            | (TeacherModel.id.ilike(term))
        )
    teachers = query.order_by(TeacherModel.department, TeacherModel.full_name).all()
    grid, _ = _load_config()
    return [_teacher_to_out(t, db, grid) for t in teachers]


@app.post("/api/teachers", response_model=TeacherOut, status_code=status.HTTP_201_CREATED)
def create_teacher(payload: TeacherCreate, db: Session = Depends(get_db)):
    tid = payload.id
    if not tid:
        base_slug = slugify(payload.full_name)
        tid = base_slug
        idx = 1
        while db.query(TeacherModel).filter_by(id=tid).first():
            tid = f"{base_slug}_{idx}"
            idx += 1

    if db.query(TeacherModel).filter_by(id=tid).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Teacher with id '{tid}' already exists.",
        )

    dept_code = ensure_department_exists(db, payload.department)
    teacher = TeacherModel(
        id=tid,
        full_name=payload.full_name.strip(),
        short_code=payload.short_code.strip().upper(),
        department=dept_code,
        status=payload.status,
        max_periods_per_day=payload.max_periods_per_day,
        no_consecutive_classes=bool(payload.no_consecutive_classes),
    )
    db.add(teacher)
    db.commit()
    db.refresh(teacher)
    return _teacher_to_out(teacher, db)


@app.get("/api/teachers/{teacher_id}", response_model=TeacherOut)
def get_teacher(teacher_id: str, db: Session = Depends(get_db)):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    return _teacher_to_out(teacher, db)


@app.put("/api/teachers/{teacher_id}", response_model=TeacherOut)
def update_teacher(teacher_id: str, payload: TeacherUpdate, db: Session = Depends(get_db)):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    if payload.full_name is not None:
        teacher.full_name = payload.full_name.strip()
    if payload.short_code is not None:
        teacher.short_code = payload.short_code.strip().upper()
    if payload.department is not None:
        teacher.department = ensure_department_exists(db, payload.department)
    if payload.status is not None:
        if payload.status not in ("active", "on_leave"):
            raise HTTPException(status_code=400, detail="Status must be 'active' or 'on_leave'")
        teacher.status = payload.status
    if payload.max_periods_per_day is not None:
        teacher.max_periods_per_day = payload.max_periods_per_day
    if payload.no_consecutive_classes is not None:
        teacher.no_consecutive_classes = bool(payload.no_consecutive_classes)

    db.commit()
    db.refresh(teacher)
    return _teacher_to_out(teacher, db)


@app.patch("/api/teachers/{teacher_id}/status", response_model=TeacherOut)
def set_teacher_status(teacher_id: str, payload: TeacherStatusUpdate, db: Session = Depends(get_db)):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    if payload.status not in ("active", "on_leave"):
        raise HTTPException(status_code=400, detail="Status must be 'on_leave' or 'active'")

    teacher.status = payload.status
    db.commit()
    db.refresh(teacher)
    return _teacher_to_out(teacher, db)


@app.patch("/api/teachers/{teacher_id}/consecutive-flag", response_model=TeacherOut)
def set_teacher_consecutive_flag(
    teacher_id: str, payload: TeacherConsecutiveFlagUpdate, db: Session = Depends(get_db)
):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    teacher.no_consecutive_classes = bool(payload.no_consecutive_classes)
    db.commit()
    db.refresh(teacher)
    return _teacher_to_out(teacher, db)


@app.delete("/api/teachers/{teacher_id}")
def delete_teacher(teacher_id: str, db: Session = Depends(get_db)):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    db.delete(teacher)
    db.commit()
    return {"ok": True, "message": f"Teacher '{teacher_id}' deleted."}


# -----------------------------------------------------------------------------
# Teacher Availability & Unavailability API
# -----------------------------------------------------------------------------


@app.get("/api/teachers/{teacher_id}/availability", response_model=TeacherAvailabilityOut)
def get_teacher_availability(teacher_id: str, db: Session = Depends(get_db)):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    grid, _ = _load_config()
    total_blocked, _, rule_outs, blocked_slots = compute_teacher_unavailable_info(teacher, db, grid)
    return TeacherAvailabilityOut(
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        short_code=teacher.short_code,
        department=teacher.department,
        status=teacher.status,
        rules=rule_outs,
        blocked_slots=blocked_slots,
        total_blocked_periods=total_blocked,
    )


@app.put("/api/teachers/{teacher_id}/availability", response_model=TeacherAvailabilityOut)
def update_teacher_availability(
    teacher_id: str, payload: TeacherAvailabilitySaveRequest, db: Session = Depends(get_db)
):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    raw_rules = [{"day": r.day, "periods": r.periods} for r in payload.rules]
    set_teacher_unavailability_rules(db, teacher_id, raw_rules)

    grid, _ = _load_config()
    total_blocked, _, rule_outs, blocked_slots = compute_teacher_unavailable_info(teacher, db, grid)
    return TeacherAvailabilityOut(
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        short_code=teacher.short_code,
        department=teacher.department,
        status=teacher.status,
        rules=rule_outs,
        blocked_slots=blocked_slots,
        total_blocked_periods=total_blocked,
    )


@app.post("/api/teachers/{teacher_id}/availability/rule", response_model=TeacherAvailabilityOut)
def add_teacher_availability_rule(
    teacher_id: str, payload: TeacherAvailabilityRuleIn, db: Session = Depends(get_db)
):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    day = (payload.day or "").strip()
    periods = (payload.periods or "").strip()
    if not day or not periods:
        raise HTTPException(status_code=400, detail="Day and periods are required")

    rec = TeacherUnavailableModel(teacher_id=teacher_id, day=day, periods=periods)
    db.add(rec)
    db.commit()

    grid, _ = _load_config()
    total_blocked, _, rule_outs, blocked_slots = compute_teacher_unavailable_info(teacher, db, grid)
    return TeacherAvailabilityOut(
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        short_code=teacher.short_code,
        department=teacher.department,
        status=teacher.status,
        rules=rule_outs,
        blocked_slots=blocked_slots,
        total_blocked_periods=total_blocked,
    )


@app.delete("/api/teachers/{teacher_id}/availability/rule/{rule_id}", response_model=TeacherAvailabilityOut)
def delete_single_teacher_rule(teacher_id: str, rule_id: int, db: Session = Depends(get_db)):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    delete_teacher_unavailability_rule(db, rule_id)
    grid, _ = _load_config()
    total_blocked, _, rule_outs, blocked_slots = compute_teacher_unavailable_info(teacher, db, grid)
    return TeacherAvailabilityOut(
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        short_code=teacher.short_code,
        department=teacher.department,
        status=teacher.status,
        rules=rule_outs,
        blocked_slots=blocked_slots,
        total_blocked_periods=total_blocked,
    )


@app.delete("/api/teachers/{teacher_id}/availability", response_model=TeacherAvailabilityOut)
def clear_all_teacher_rules(teacher_id: str, db: Session = Depends(get_db)):
    teacher = db.query(TeacherModel).filter_by(id=teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    clear_teacher_unavailability(db, teacher_id)
    grid, _ = _load_config()
    total_blocked, _, rule_outs, blocked_slots = compute_teacher_unavailable_info(teacher, db, grid)
    return TeacherAvailabilityOut(
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        short_code=teacher.short_code,
        department=teacher.department,
        status=teacher.status,
        rules=rule_outs,
        blocked_slots=blocked_slots,
        total_blocked_periods=total_blocked,
    )


# -----------------------------------------------------------------------------
# Courses API
# -----------------------------------------------------------------------------


def compute_course_slot_rules_info(course: CourseModel, db: Session, grid=None):
    if grid is None:
        grid, _ = _load_config()

    rules = get_course_slot_rules(db, course.id)
    rooms_map = {r.id: r.name for r in db.query(RoomModel).all()}
    day_name_map = {d.lower(): i for i, d in enumerate(grid.days)}
    period_name_map = {p.name.lower(): i for i, p in enumerate(grid.periods)}

    rule_outs: List[CourseSlotRuleOut] = []
    c_allowed: set[int] = set()
    c_blocked: set[int] = set()
    c_sec_allowed: dict[str, set[int]] = {}
    c_sec_blocked: dict[str, set[int]] = {}

    for r in rules:
        day_str = (r.day or "").strip().lower()
        if day_str in ("all", "daily", "*"):
            day_indices = list(range(grid.n_days))
            day_label = "Daily"
        elif day_str in day_name_map:
            day_indices = [day_name_map[day_str]]
            day_label = grid.days[day_indices[0]]
        else:
            match = None
            for d_idx, d_name in enumerate(grid.days):
                if d_name.lower() == day_str:
                    match = d_idx
                    break
            day_indices = [match] if match is not None else [grid.day_index(r.day.strip())]
            day_label = grid.days[day_indices[0]] if day_indices else r.day

        periods_str = (r.periods or "").strip().lower()
        if periods_str in ("all", "*"):
            period_indices = list(range(grid.n_periods))
            period_label = "All Periods"
        else:
            period_indices = []
            for token in periods_str.split(","):
                token = token.strip().lower()
                if not token:
                    continue
                if token in period_name_map:
                    period_indices.append(period_name_map[token])
                else:
                    try:
                        period_indices.append(grid.period_index(token.upper()))
                    except Exception:
                        pass
            period_label = ",".join(grid.periods[p].name for p in period_indices)

        slots = set()
        for day_i in day_indices:
            for p_i in period_indices:
                slots.add(grid.slot(day_i, p_i))

        rtype = (r.rule_type or "allowed").strip().lower()
        sec = (r.section or "").strip()
        room_id = getattr(r, "room_id", None)
        room_name = rooms_map.get(room_id, room_id) if room_id else None
        room_suffix = f" in {room_name}" if room_name else ""
        if sec and sec.upper() != "ALL":
            sec_prefix = f"Group {sec}: " if len(sec) > 1 else f"Sec {sec}: "
        else:
            sec_prefix = ""
        type_prefix = "Allowed" if rtype == "allowed" else "Blocked"
        desc = f"[{type_prefix}] {sec_prefix}{day_label} ({period_label}){room_suffix}"

        rule_outs.append(
            CourseSlotRuleOut(
                id=r.id,
                course_id=r.course_id,
                day=r.day,
                periods=r.periods,
                rule_type=rtype,
                section=sec or None,
                room_id=room_id,
                room_name=room_name,
                note=r.note,
                description=desc,
            )
        )

        if not sec or sec.upper() == "ALL":
            if rtype == "allowed":
                c_allowed.update(slots)
            else:
                c_blocked.update(slots)
        else:
            if rtype == "allowed":
                c_sec_allowed.setdefault(sec, set()).update(slots)
            else:
                c_sec_blocked.setdefault(sec, set()).update(slots)

    rule_count = len(rules)
    if rule_count == 0:
        summary = "Unrestricted"
    elif all((r.rule_type or "allowed").lower() == "allowed" for r in rules):
        short_descs = []
        for r in rules:
            if r.section and r.section.upper() != "ALL":
                sec_p = f"Group {r.section} " if len(r.section) > 1 else f"Sec {r.section} "
            else:
                sec_p = ""
            r_rm = getattr(r, "room_id", None)
            rm_lbl = f" in {rooms_map.get(r_rm, r_rm)}" if r_rm else ""
            short_descs.append(f"{sec_p}{r.day} {r.periods}{rm_lbl}")
        summary = "Fixed: " + ", ".join(short_descs)
    elif all((r.rule_type or "allowed").lower() == "blocked" for r in rules):
        summary = f"Blocked ({len(rules)} rules)"
    else:
        summary = f"{len(rules)} rules configured"

    sec_allowed_dict = {k: sorted(list(v)) for k, v in c_sec_allowed.items()}
    sec_blocked_dict = {k: sorted(list(v)) for k, v in c_sec_blocked.items()}

    return (
        rule_count,
        summary,
        rule_outs,
        sorted(list(c_allowed)),
        sorted(list(c_blocked)),
        sec_allowed_dict,
        sec_blocked_dict,
    )


def _resolve_course_target_sections(
    course: CourseModel, db: Session
) -> tuple[list[str], list[str], list[str], bool]:
    """Return (batch_sections, stored_sections, effective_sections, is_inferred)."""
    batch = db.query(BatchModel).filter_by(id=course.batch_id).first()
    batch_sections = [s.strip() for s in batch.sections.split(",") if s.strip()] if batch else ["A", "B"]
    stored = parse_target_sections(getattr(course, "target_sections", None), batch_sections)
    if stored:
        return batch_sections, stored, stored, False
    if course.category in ("optional_ii", "optional_iii"):
        allowed_rule_secs = [
            (r.section or "")
            for r in get_course_slot_rules(db, course.id)
            if (r.rule_type or "allowed").strip().lower() == "allowed"
        ]
        inferred = infer_sections_from_allowed_rules(allowed_rule_secs, batch_sections)
        if inferred:
            return batch_sections, [], inferred, True
    return batch_sections, [], list(batch_sections), False


def _prune_excluded_scheduled_sections(course: CourseModel, effective_sections: list[str], db: Session) -> None:
    """Remove any stale scheduled placements for sections in which this course is no longer offered."""
    if not effective_sections:
        return
    clean_code = course.id.replace(" ", "").upper()
    norm_code = "CSE 3200" if clean_code.startswith("CSE3200") else ("CSE 4000" if clean_code.startswith("CSE4000") else ("CSE 3230" if clean_code == "CSE3230" else course.id))
    allowed_upper = {s.upper() for s in effective_sections}
    rows = (
        db.query(ScheduledAssignmentModel)
        .filter(
            ScheduledAssignmentModel.batch_id == course.batch_id,
            ScheduledAssignmentModel.course_code.in_([course.id, norm_code]),
        )
        .all()
    )
    for row in rows:
        if (row.section or "").upper() not in allowed_upper and (row.section or "").upper() not in ("A/B", "ALL"):
            db.delete(row)


def _course_to_out(c: CourseModel, db: Session) -> CourseOut:
    t1 = db.query(TeacherModel).filter_by(id=c.teacher1_id).first() if c.teacher1_id else None
    t2 = db.query(TeacherModel).filter_by(id=c.teacher2_id).first() if c.teacher2_id else None
    clean_id = c.id.replace(" ", "").upper()
    if clean_id.startswith("CSE3200"):
        disp = "CSE 3200"
    elif clean_id.startswith("CSE4000"):
        disp = "CSE 4000"
    else:
        disp = c.id

    rule_count, summary, _, _, _, _, _ = compute_course_slot_rules_info(c, db)
    allowed_rooms_list = [r.strip() for r in (c.allowed_rooms or "").split(",") if r.strip()] or None
    batch_secs, stored_secs, effective_secs, is_inferred = _resolve_course_target_sections(c, db)
    sec_allowed_rooms = parse_section_allowed_rooms(getattr(c, "section_allowed_rooms", None), batch_secs) or None

    return CourseOut(
        id=c.id,
        display_code=disp,
        title=c.title,
        batch_id=c.batch_id,
        kind=c.kind,
        room_kind=c.room_kind,
        allowed_rooms=allowed_rooms_list,
        section_allowed_rooms=sec_allowed_rooms,
        target_sections=stored_secs or None,
        effective_target_sections=effective_secs,
        target_sections_inferred=is_inferred,
        periods_per_week=c.periods_per_week,
        blocks_per_week=c.blocks_per_week,
        credit=c.credit,
        category=c.category,
        paired_course_id=c.paired_course_id,
        teacher1_id=c.teacher1_id,
        teacher2_id=c.teacher2_id,
        teacher1_name=t1.full_name if t1 else None,
        teacher1_short=t1.short_code if t1 else None,
        teacher2_name=t2.full_name if t2 else None,
        teacher2_short=t2.short_code if t2 else None,
        slot_rule_count=rule_count,
        slot_rule_summary=summary,
    )


def _sync_course_assignments(course: CourseModel, db: Session):
    clean_id = course.id.replace(" ", "").upper()
    if clean_id in ("CSE3200", "CSE4000") or clean_id.startswith("CSE4000"):
        db.query(AssignmentModel).filter_by(course_id=course.id).delete()
        return

    batch = db.query(BatchModel).filter_by(id=course.batch_id).first()
    _, _, sections, _ = _resolve_course_target_sections(course, db)
    groups = [g.strip() for g in batch.groups.split(",") if g.strip()] if batch else ["G1", "G2"]

    db.query(AssignmentModel).filter_by(course_id=course.id).delete()
    tids = [t for t in [course.teacher1_id, course.teacher2_id] if t]
    for s in sections:
        if course.kind == "theory":
            for tid in tids:
                db.add(AssignmentModel(course_id=course.id, section=s, group=None, teacher_id=tid))
        else:
            for g in groups:
                for tid in tids:
                    db.add(AssignmentModel(course_id=course.id, section=s, group=g, teacher_id=tid))


@app.get("/api/courses", response_model=List[CourseOut])
def list_courses(batch_id: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(CourseModel)
    if batch_id:
        query = query.filter(CourseModel.batch_id == batch_id)
    courses = query.all()
    courses.sort(key=lambda c: (BATCH_ORDER.index(c.batch_id) if c.batch_id in BATCH_ORDER else 99, c.id))
    return [_course_to_out(c, db) for c in courses]


ROOM_KIND_NORMALIZATION = {
    "year1_theory": "theory",
    "seminar": "seminar_501",
    "ai_lab": "cse_lab",
    "network_lab": "cse_lab",
    "year1_cse_lab": "cse_lab",
    "none": "no_room",
    "": "no_room",
}


@app.post("/api/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(payload: CourseCreate, db: Session = Depends(get_db)):
    cid = payload.id.strip().upper()
    if db.query(CourseModel).filter_by(id=cid).first():
        raise HTTPException(status_code=400, detail=f"Course '{cid}' already exists.")

    batch = db.query(BatchModel).filter_by(id=payload.batch_id).first()
    if not batch:
        raise HTTPException(status_code=400, detail=f"Batch '{payload.batch_id}' does not exist.")

    kind = payload.kind.strip().lower()
    if kind not in ("theory", "sessional"):
        raise HTTPException(status_code=400, detail="Kind must be 'theory' or 'sessional'.")

    raw_rk = (payload.room_kind or ("theory" if kind == "theory" else "cse_lab")).strip().lower()
    room_kind = ROOM_KIND_NORMALIZATION.get(raw_rk, raw_rk)

    t1_val = payload.teacher1_id.strip() if payload.teacher1_id else None
    t2_val = payload.teacher2_id.strip() if payload.teacher2_id else None
    if t1_val and t2_val == t1_val:
        t2_val = None

    allowed_rooms_str = ",".join([r.strip() for r in payload.allowed_rooms if r.strip()]) if payload.allowed_rooms else None
    batch_sections = [s.strip() for s in batch.sections.split(",") if s.strip()]
    sec_allowed_rooms_str = format_section_allowed_rooms(payload.section_allowed_rooms, batch_sections) if payload.section_allowed_rooms else None
    if room_kind == "no_room":
        allowed_rooms_str = None
        sec_allowed_rooms_str = None
    target_sections_str = format_target_sections(payload.target_sections, batch_sections) if payload.target_sections else None

    course = CourseModel(
        id=cid,
        title=payload.title.strip(),
        batch_id=payload.batch_id,
        kind=kind,
        room_kind=room_kind,
        allowed_rooms=allowed_rooms_str,
        section_allowed_rooms=sec_allowed_rooms_str,
        target_sections=target_sections_str,
        periods_per_week=payload.periods_per_week if kind == "theory" else None,
        blocks_per_week=payload.blocks_per_week if kind == "sessional" else None,
        credit=payload.credit or (3.0 if kind == "theory" else 1.5),
        category=payload.category,
        paired_course_id=payload.paired_course_id,
        teacher1_id=t1_val,
        teacher2_id=t2_val,
    )
    db.add(course)

    if payload.paired_course_id:
        partner = db.query(CourseModel).filter_by(id=payload.paired_course_id).first()
        if partner:
            partner.paired_course_id = cid

    db.commit()
    db.refresh(course)
    _sync_course_assignments(course, db)
    db.commit()
    return _course_to_out(course, db)


@app.get("/api/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: str, db: Session = Depends(get_db)):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return _course_to_out(course, db)


@app.put("/api/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: str, payload: CourseUpdate, db: Session = Depends(get_db)):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    if payload.title is not None:
        course.title = payload.title.strip()
    if payload.batch_id is not None:
        if not db.query(BatchModel).filter_by(id=payload.batch_id).first():
            raise HTTPException(status_code=400, detail="Invalid batch_id")
        course.batch_id = payload.batch_id
    if payload.kind is not None:
        kind = payload.kind.strip().lower()
        if kind not in ("theory", "sessional"):
            raise HTTPException(status_code=400, detail="Kind must be 'theory' or 'sessional'")
        course.kind = kind
    if payload.room_kind is not None:
        rk = payload.room_kind.strip().lower()
        course.room_kind = ROOM_KIND_NORMALIZATION.get(rk, rk)
    if payload.periods_per_week is not None:
        course.periods_per_week = payload.periods_per_week
    if payload.blocks_per_week is not None:
        course.blocks_per_week = payload.blocks_per_week
    if payload.credit is not None:
        course.credit = payload.credit
    if payload.category is not None:
        course.category = payload.category or None
    if payload.allowed_rooms is not None:
        course.allowed_rooms = ",".join([r.strip() for r in payload.allowed_rooms if r.strip()]) if payload.allowed_rooms else None
    if payload.section_allowed_rooms is not None:
        batch_obj = db.query(BatchModel).filter_by(id=course.batch_id).first()
        b_secs = [s.strip() for s in batch_obj.sections.split(",") if s.strip()] if batch_obj else ["A", "B"]
        course.section_allowed_rooms = format_section_allowed_rooms(payload.section_allowed_rooms, b_secs) if payload.section_allowed_rooms else None
    if course.room_kind == "no_room":
        course.allowed_rooms = None
        course.section_allowed_rooms = None
    if payload.target_sections is not None:
        batch_obj = db.query(BatchModel).filter_by(id=course.batch_id).first()
        b_secs = [s.strip() for s in batch_obj.sections.split(",") if s.strip()] if batch_obj else ["A", "B"]
        course.target_sections = format_target_sections(payload.target_sections, b_secs) if payload.target_sections else None
    if payload.paired_course_id is not None:
        course.paired_course_id = payload.paired_course_id or None
        if payload.paired_course_id:
            partner = db.query(CourseModel).filter_by(id=payload.paired_course_id).first()
            if partner:
                partner.paired_course_id = course.id
    if payload.teacher1_id is not None:
        course.teacher1_id = payload.teacher1_id or None
    if payload.teacher2_id is not None:
        course.teacher2_id = payload.teacher2_id or None
    if course.teacher1_id and course.teacher2_id == course.teacher1_id:
        course.teacher2_id = None

    _sync_course_assignments(course, db)
    _, _, eff_secs, _ = _resolve_course_target_sections(course, db)
    _prune_excluded_scheduled_sections(course, eff_secs, db)
    db.commit()
    db.refresh(course)
    return _course_to_out(course, db)


@app.patch("/api/courses/{course_id}/target-sections", response_model=CourseOut)
def update_course_target_sections(
    course_id: str, payload: CourseTargetSectionsSave, db: Session = Depends(get_db)
):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    batch = db.query(BatchModel).filter_by(id=course.batch_id).first()
    batch_sections = [s.strip() for s in batch.sections.split(",") if s.strip()] if batch else ["A", "B"]
    course.target_sections = (
        format_target_sections(payload.target_sections, batch_sections)
        if payload.target_sections is not None
        else None
    )
    _sync_course_assignments(course, db)
    _, _, eff_secs, _ = _resolve_course_target_sections(course, db)
    _prune_excluded_scheduled_sections(course, eff_secs, db)
    db.commit()
    db.refresh(course)
    return _course_to_out(course, db)


@app.post("/api/courses/{course_id}/assign-teachers")
def assign_course_teachers(course_id: str, payload: CourseTeachersSave, db: Session = Depends(get_db)):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    course.teacher1_id = payload.teacher1_id.strip() if payload.teacher1_id else None
    course.teacher2_id = payload.teacher2_id.strip() if payload.teacher2_id else None
    if course.teacher1_id and course.teacher2_id == course.teacher1_id:
        course.teacher2_id = None

    _sync_course_assignments(course, db)
    db.commit()
    return {
        "ok": True,
        "course_id": course.id,
        "teacher1_id": course.teacher1_id,
        "teacher2_id": course.teacher2_id,
    }


@app.delete("/api/courses/{course_id}")
def delete_course(course_id: str, db: Session = Depends(get_db)):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    db.delete(course)
    db.commit()
    return {"ok": True, "message": f"Course '{course_id}' deleted."}


# -----------------------------------------------------------------------------
# Course Slot Availability & Fixed Slots API (Constraint 3)
# -----------------------------------------------------------------------------


def _build_course_availability_out(course: CourseModel, db: Session) -> CourseAvailabilityOut:
    batch_sections, stored_secs, effective_secs, _ = _resolve_course_target_sections(course, db)
    grid, _ = _load_config()
    (
        rule_count,
        summary,
        rule_outs,
        allowed_slots,
        blocked_slots,
        sec_allowed,
        sec_blocked,
    ) = compute_course_slot_rules_info(course, db, grid)

    c_allowed_rooms = [rm.strip() for rm in (course.allowed_rooms or "").split(",") if rm.strip()] if course.allowed_rooms else []
    c_sec_allowed_rooms = parse_section_allowed_rooms(getattr(course, "section_allowed_rooms", None), batch_sections) or None
    return CourseAvailabilityOut(
        course_id=course.id,
        course_title=course.title,
        batch_id=course.batch_id,
        kind=course.kind,
        category=course.category,
        room_kind=course.room_kind,
        credit=course.credit or 3.0,
        allowed_rooms=c_allowed_rooms,
        section_allowed_rooms=c_sec_allowed_rooms,
        target_sections=stored_secs or None,
        effective_target_sections=effective_secs,
        sections=batch_sections,
        rules=rule_outs,
        allowed_slots=allowed_slots,
        blocked_slots=blocked_slots,
        section_allowed_slots=sec_allowed,
        section_blocked_slots=sec_blocked,
        summary=summary,
        rule_count=rule_count,
    )


def _maybe_auto_scope_optional_course(course: CourseModel, raw_rules: list[dict], db: Session) -> None:
    """When an optional course has no explicit target_sections override, infer single-section scope from allowed rules."""
    if course.category not in ("optional_ii", "optional_iii"):
        return
    batch = db.query(BatchModel).filter_by(id=course.batch_id).first()
    batch_sections = [s.strip() for s in batch.sections.split(",") if s.strip()] if batch else ["A", "B"]
    if parse_target_sections(getattr(course, "target_sections", None), batch_sections):
        return
    allowed_secs = [
        (r.get("section") or "")
        for r in raw_rules
        if (r.get("rule_type") or "allowed").strip().lower() == "allowed"
    ]
    inferred = infer_sections_from_allowed_rules(allowed_secs, batch_sections)
    if inferred:
        course.target_sections = format_target_sections(inferred, batch_sections)
        _sync_course_assignments(course, db)
        _prune_excluded_scheduled_sections(course, inferred, db)
        db.commit()


@app.get("/api/courses/{course_id}/availability", response_model=CourseAvailabilityOut)
def get_course_availability(course_id: str, db: Session = Depends(get_db)):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return _build_course_availability_out(course, db)


@app.put("/api/courses/{course_id}/availability", response_model=CourseAvailabilityOut)
def update_course_availability(
    course_id: str, payload: CourseAvailabilitySaveRequest, db: Session = Depends(get_db)
):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    raw_rules = [
        {
            "day": r.day,
            "periods": r.periods,
            "rule_type": r.rule_type,
            "section": r.section,
            "room_id": r.room_id,
            "note": r.note,
        }
        for r in payload.rules
    ]
    set_course_slot_rules(db, course_id, raw_rules)
    _maybe_auto_scope_optional_course(course, raw_rules, db)
    db.refresh(course)
    return _build_course_availability_out(course, db)


@app.post("/api/courses/{course_id}/availability/rule", response_model=CourseAvailabilityOut)
def add_course_availability_rule(
    course_id: str, payload: CourseSlotRuleIn, db: Session = Depends(get_db)
):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    current_rules = get_course_slot_rules(db, course_id)
    raw_rules = [
        {
            "day": r.day,
            "periods": r.periods,
            "rule_type": r.rule_type,
            "section": r.section,
            "room_id": r.room_id,
            "note": r.note,
        }
        for r in current_rules
    ]
    raw_rules.append(
        {
            "day": payload.day,
            "periods": payload.periods,
            "rule_type": payload.rule_type,
            "section": payload.section,
            "room_id": payload.room_id,
            "note": payload.note,
        }
    )
    set_course_slot_rules(db, course_id, raw_rules)
    _maybe_auto_scope_optional_course(course, raw_rules, db)
    db.refresh(course)
    return _build_course_availability_out(course, db)


@app.delete("/api/courses/{course_id}/availability/rule/{rule_id}", response_model=CourseAvailabilityOut)
def remove_course_availability_rule(
    course_id: str, rule_id: int, db: Session = Depends(get_db)
):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    delete_course_slot_rule(db, rule_id)
    return _build_course_availability_out(course, db)


@app.delete("/api/courses/{course_id}/availability", response_model=CourseAvailabilityOut)
def clear_all_course_rules(course_id: str, db: Session = Depends(get_db)):
    course = db.query(CourseModel).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    clear_course_slot_rules(db, course_id)
    return _build_course_availability_out(course, db)


# -----------------------------------------------------------------------------
# Batches API
# -----------------------------------------------------------------------------

@app.get("/api/batches", response_model=List[BatchOut])
def list_batches(status: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(BatchModel)
    if status:
        query = query.filter(BatchModel.status == status)
    batches = query.all()
    batches.sort(key=lambda b: BATCH_ORDER.index(b.id) if b.id in BATCH_ORDER else 99)
    summary = get_scheduled_batches_summary(db)
    out = []
    for b in batches:
        out.append(
            BatchOut(
                id=b.id,
                name=b.name,
                sections=[s.strip() for s in b.sections.split(",") if s.strip()],
                groups=[g.strip() for g in b.groups.split(",") if g.strip()],
                section_size=b.section_size,
                group_size=b.group_size,
                status=b.status or "on",
                has_routine=(b.id in summary and summary[b.id] > 0),
            )
        )
    return out


@app.patch("/api/batches/{batch_id}/status", response_model=BatchOut)
def update_batch_status(batch_id: str, payload: BatchStatusUpdate, db: Session = Depends(get_db)):
    batch = db.query(BatchModel).filter_by(id=batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    new_status = payload.status.strip().lower()
    if new_status not in ("on", "off"):
        raise HTTPException(status_code=400, detail="Status must be 'on' or 'off'")
    batch.status = new_status
    if new_status == "off":
        # When a term is turned OFF, clear its scheduled assignments from the routine
        # so previously assigned classrooms, labs, and teachers are immediately freed.
        db.query(ScheduledAssignmentModel).filter_by(batch_id=batch_id).delete()
    db.commit()
    db.refresh(batch)
    return BatchOut(
        id=batch.id,
        name=batch.name,
        sections=[s.strip() for s in batch.sections.split(",") if s.strip()],
        groups=[g.strip() for g in batch.groups.split(",") if g.strip()],
        section_size=batch.section_size,
        group_size=batch.group_size,
        status=batch.status,
    )


# -----------------------------------------------------------------------------
# Assignments API
# -----------------------------------------------------------------------------


@app.get("/api/assignments", response_model=List[AssignmentOut])
def list_assignments(
    course_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = (
        db.query(
            AssignmentModel,
            TeacherModel.full_name.label("t_name"),
            TeacherModel.short_code.label("t_short"),
            TeacherModel.status.label("t_status"),
            TeacherModel.department.label("t_dept"),
        )
        .join(TeacherModel, AssignmentModel.teacher_id == TeacherModel.id)
    )

    if course_id:
        query = query.filter(AssignmentModel.course_id == course_id)
    if batch_id:
        query = query.join(CourseModel, AssignmentModel.course_id == CourseModel.id).filter(
            CourseModel.batch_id == batch_id
        )

    results = query.order_by(AssignmentModel.course_id, AssignmentModel.section, AssignmentModel.group).all()

    out = []
    for assign, t_name, t_short, t_status, t_dept in results:
        out.append(
            AssignmentOut(
                id=assign.id,
                course_id=assign.course_id,
                section=assign.section,
                group=assign.group,
                teacher_id=assign.teacher_id,
                teacher_name=t_name,
                teacher_short=t_short,
                teacher_status=t_status,
                teacher_department=t_dept,
            )
        )
    return out


@app.post("/api/assignments", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED)
def create_assignment(payload: AssignmentCreate, db: Session = Depends(get_db)):
    course = db.query(CourseModel).filter_by(id=payload.course_id).first()
    if not course:
        raise HTTPException(status_code=400, detail="Course not found")

    teacher = db.query(TeacherModel).filter_by(id=payload.teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=400, detail="Teacher not found")

    # If duplicate assignment exists, return it
    existing = (
        db.query(AssignmentModel)
        .filter_by(
            course_id=payload.course_id,
            section=payload.section,
            group=payload.group,
            teacher_id=payload.teacher_id,
        )
        .first()
    )
    if existing:
        return AssignmentOut(
            id=existing.id,
            course_id=existing.course_id,
            section=existing.section,
            group=existing.group,
            teacher_id=existing.teacher_id,
            teacher_name=teacher.full_name,
            teacher_short=teacher.short_code,
            teacher_status=teacher.status,
            teacher_department=teacher.department,
        )

    assignment = AssignmentModel(
        course_id=payload.course_id,
        section=payload.section,
        group=payload.group,
        teacher_id=payload.teacher_id,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)

    return AssignmentOut(
        id=assignment.id,
        course_id=assignment.course_id,
        section=assignment.section,
        group=assignment.group,
        teacher_id=assignment.teacher_id,
        teacher_name=teacher.full_name,
        teacher_short=teacher.short_code,
        teacher_status=teacher.status,
        teacher_department=teacher.department,
    )


@app.post("/api/assignments/save-slot")
def save_assignment_slot(payload: AssignmentSlotSave, db: Session = Depends(get_db)):
    """Convenient endpoint to atomically set/replace the teacher(s) for a course+section(+group)."""
    course = db.query(CourseModel).filter_by(id=payload.course_id).first()
    if not course:
        raise HTTPException(status_code=400, detail="Course not found")

    # Delete existing assignments for this exact slot
    db.query(AssignmentModel).filter(
        AssignmentModel.course_id == payload.course_id,
        AssignmentModel.section == payload.section,
        AssignmentModel.group == payload.group,
    ).delete()

    # Insert new assignments
    for tid in payload.teacher_ids:
        tid = tid.strip()
        if not tid:
            continue
        teacher = db.query(TeacherModel).filter_by(id=tid).first()
        if teacher:
            db.add(
                AssignmentModel(
                    course_id=payload.course_id,
                    section=payload.section,
                    group=payload.group,
                    teacher_id=tid,
                )
            )

    if course.kind == "theory":
        assigns = db.query(AssignmentModel).filter_by(course_id=course.id).all()
        tids = list(dict.fromkeys(a.teacher_id for a in assigns if a.teacher_id))
        course.teacher1_id = tids[0] if len(tids) > 0 else None
        course.teacher2_id = tids[1] if len(tids) > 1 else None
        _sync_course_assignments(course, db)

    db.commit()
    return {"ok": True, "course_id": payload.course_id, "section": payload.section, "group": payload.group}


@app.delete("/api/assignments/{assignment_id}")
def delete_assignment(assignment_id: int, db: Session = Depends(get_db)):
    assignment = db.query(AssignmentModel).filter_by(id=assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")

    db.delete(assignment)
    db.commit()
    return {"ok": True, "message": f"Assignment {assignment_id} deleted."}


# -----------------------------------------------------------------------------
# Rooms API
# -----------------------------------------------------------------------------


def _categorize_room(r: RoomModel) -> str:
    if r.kind == "theory":
        return "Theory Classrooms"
    elif "lab" in r.kind:
        if "cse" in r.kind or "hardware" in r.kind:
            return "Departmental Labs"
        return "Non-Departmental Labs"
    return "General Facilities"


@app.get("/api/rooms", response_model=List[RoomOut])
def list_rooms(db: Session = Depends(get_db)):
    rooms = db.query(RoomModel).order_by(RoomModel.kind, RoomModel.id).all()
    return [
        RoomOut(
            id=r.id,
            room_code=r.id,
            name=r.name,
            kind=r.kind,
            capacity=r.capacity,
            category=_categorize_room(r),
        )
        for r in rooms
    ]


@app.post("/api/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(payload: RoomCreate, db: Session = Depends(get_db)):
    rid = payload.id.strip().upper()
    if db.query(RoomModel).filter_by(id=rid).first():
        raise HTTPException(status_code=400, detail=f"Room '{rid}' already exists.")
    room = RoomModel(
        id=rid,
        name=payload.name.strip(),
        kind=payload.kind.strip().lower(),
        capacity=payload.capacity,
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    return RoomOut(
        id=room.id,
        room_code=room.id,
        name=room.name,
        kind=room.kind,
        capacity=room.capacity,
        category=_categorize_room(room),
    )


@app.put("/api/rooms/{room_id}", response_model=RoomOut)
def update_room(room_id: str, payload: RoomUpdate, db: Session = Depends(get_db)):
    room = db.query(RoomModel).filter_by(id=room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found.")
    if payload.name is not None:
        room.name = payload.name.strip()
    if payload.kind is not None:
        room.kind = payload.kind.strip().lower()
    if payload.capacity is not None:
        room.capacity = payload.capacity
    db.commit()
    db.refresh(room)
    return RoomOut(
        id=room.id,
        room_code=room.id,
        name=room.name,
        kind=room.kind,
        capacity=room.capacity,
        category=_categorize_room(room),
    )


@app.delete("/api/rooms/{room_id}")
def delete_room(room_id: str, db: Session = Depends(get_db)):
    room = db.query(RoomModel).filter_by(id=room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found.")
    db.delete(room)
    db.commit()
    return {"ok": True, "message": f"Room '{room_id}' deleted successfully."}


# -----------------------------------------------------------------------------
# Bulk Import & Export API
# -----------------------------------------------------------------------------


@app.get("/api/templates/{entity}")
def get_sample_template(entity: str, format: str = "xlsx", db: Session = Depends(get_db)):
    ent = entity.lower().strip()
    fmt = format.lower().strip()
    if ent not in ("teachers", "courses", "rooms", "all"):
        raise HTTPException(status_code=400, detail=f"Invalid template entity '{entity}'. Choose from teachers, courses, rooms, all.")
    if fmt not in ("xlsx", "csv"):
        fmt = "xlsx"

    if fmt == "csv":
        if ent == "all":
            fmt = "xlsx"
        else:
            content = generate_csv_template(ent)
            return Response(
                content=content,
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{ent}_template.csv"'}
            )

    content = generate_excel_template(ent, db=db)
    fn = "department_master_template.xlsx" if ent == "all" else f"{ent}_template.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'}
    )


@app.get("/api/export/{entity}")
def export_entity_data(entity: str, format: str = "xlsx", batch: Optional[str] = None, db: Session = Depends(get_db)):
    ent = entity.lower().strip()
    fmt = format.lower().strip()
    if fmt not in ("xlsx", "csv"):
        fmt = "xlsx"

    if ent == "teachers":
        content, mime, fn = export_teachers(db, fmt)
    elif ent == "courses":
        content, mime, fn = export_courses(db, fmt, batch_id=batch)
    elif ent == "rooms":
        content, mime, fn = export_rooms(db, fmt)
    elif ent == "all":
        content, mime, fn = export_all_in_one(db)
    else:
        raise HTTPException(status_code=400, detail=f"Invalid export entity '{entity}'. Choose from teachers, courses, rooms, all.")

    return Response(
        content=content,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{fn}"'}
    )


@app.post("/api/import/{entity}")
async def import_entity_data(entity: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    ent = entity.lower().strip()
    if ent not in ("teachers", "courses", "rooms", "all"):
        raise HTTPException(status_code=400, detail=f"Invalid import entity '{entity}'. Choose from teachers, courses, rooms, all.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    filename = file.filename or f"uploaded_{ent}.xlsx"

    if ent == "teachers":
        result = import_teachers_data(content, filename, db)
    elif ent == "courses":
        result = import_courses_data(content, filename, db, sync_assignments_fn=_sync_course_assignments)
    elif ent == "rooms":
        result = import_rooms_data(content, filename, db)
    elif ent == "all":
        result = import_all_in_one_workbook(content, filename, db, sync_assignments_fn=_sync_course_assignments)

    return result


@app.get("/api/routine/scheduled-batches")
def get_scheduled_batches(db: Session = Depends(get_db)):
    summary = get_scheduled_batches_summary(db)
    active_batches = [
        b.id for b in db.query(BatchModel).filter(BatchModel.status == "on").all()
    ]
    active_batches.sort(key=lambda b: BATCH_ORDER.index(b) if b in BATCH_ORDER else 99)
    return {
        "scheduled_batches": summary,
        "active_batches": active_batches,
    }


@app.post("/api/generate-routine")
def generate_routine(payload: Optional[GenerateRequest] = None, db: Session = Depends(get_db)):
    global latest_generation_result

    # 1. Load problem from current database contents
    override_opts = {}
    if payload and payload.seconds:
        override_opts = {"solver": {"max_seconds": payload.seconds}}

    problem = load_problem_from_db(db, options_override=override_opts)

    # 2. Determine incremental freeze constraints upfront so validation detects frozen collisions too
    mode = payload.mode if payload and payload.mode in ("incremental", "full") else "incremental"
    requested_frozen = list(payload.frozen_batches) if payload and payload.frozen_batches else []
    active_batch_ids = list(problem.batches.keys())

    freeze_map: dict[int, tuple[str, int]] = {}
    actual_frozen_batches: list[str] = []
    pre_warnings: list[str] = []

    if mode == "incremental" and requested_frozen:
        valid_frozen = [bid for bid in requested_frozen if bid in problem.batches]
        if valid_frozen:
            saved_map = get_saved_placements_map(db, valid_frozen)
            missing_frozen = []
            for ev in problem.events:
                if ev.batch_id in valid_frozen:
                    key = (ev.batch_id, ev.course.code, ev.section, ev.group, ev.meeting_index)
                    if key in saved_map:
                        freeze_map[ev.eid] = saved_map[key]
                    else:
                        missing_frozen.append(f"{ev.label} (m{ev.meeting_index})")

            if freeze_map:
                actual_frozen_batches = valid_frozen
            if missing_frozen:
                pre_warnings.append(
                    f"{len(missing_frozen)} classes for frozen batches were not found in saved routine; they will be scheduled fresh."
                )

    active_freeze = freeze_map if freeze_map else None

    # 3. Run loader validation (including fixed/saturated/frozen slot collision checks)
    errors, warnings = validate_db_problem(problem, db, freeze=active_freeze)
    warnings = pre_warnings + warnings
    if errors:
        return {
            "ok": False,
            "status": "VALIDATION_FAILED",
            "errors": errors,
            "warnings": warnings,
            "faults": [],
            "objective": None,
            "csv_url": None,
            "html_url": None,
        }

    # 4. Solve routine using CP-SAT routine scheduler
    try:
        solution = solve_routine(problem, freeze=active_freeze)
    except ValueError as exc:
        result = {
            "ok": False,
            "status": "FREEZE_CONFLICT",
            "mode": mode,
            "frozen_batches": actual_frozen_batches,
            "scheduled_batches": [b for b in active_batch_ids if b not in actual_frozen_batches],
            "objective": None,
            "faults": [
                str(exc),
                "Tip: Switch to 'Full Generation Mode' or unfreeze terms whose teacher/course rules changed.",
            ],
            "warnings": warnings,
            "csv_url": None,
            "html_url": None,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        latest_generation_result = result
        return result

    if not solution.ok:
        diagnostics = diagnose_infeasibility(problem, freeze=active_freeze)
        result = {
            "ok": False,
            "status": solution.status,
            "mode": mode,
            "frozen_batches": actual_frozen_batches,
            "scheduled_batches": [b for b in active_batch_ids if b not in actual_frozen_batches],
            "objective": None,
            "faults": diagnostics,
            "warnings": warnings,
            "csv_url": None,
            "html_url": None,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        latest_generation_result = result
        return result

    # 5. Save solution assignments into scheduled_assignments table
    if mode == "full":
        # Full generation rebuilds the routine across all active batches; clear any old inactive batch data
        db.query(ScheduledAssignmentModel).delete()
        db.commit()
    save_solution_assignments(db, solution.assignments, batch_ids_to_replace=active_batch_ids)

    # 6. Independent hard constraint verification using tools/verify.py
    faults = verify(problem, solution)

    # 7. Write outputs using routine/report.py
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_file = OUT_DIR / "routine.csv"
    html_file = OUT_DIR / "routine.html"

    write_csv(problem, solution, csv_file)
    write_html(
        problem,
        solution,
        html_file,
        title="Department of Computer Science and Engineering",
        subtitle="Weekly class routine · generated with CP-SAT",
    )

    scheduled_new = [b for b in active_batch_ids if b not in actual_frozen_batches]

    same_consec_count = solution.penalties.get("same_course_consecutive", 0)
    extra_lab_days = solution.penalties.get("teacher_extra_lab_day", 0)

    teacher_day_lab_counts: dict[tuple[str, int], int] = {}
    teacher_day_theory_counts: dict[tuple[str, int], int] = {}
    for a in solution.assignments:
        ev = a.event
        clean_c = ev.course.code.replace(" ", "").upper()
        if clean_c in ("CSE3200", "CSE4000") or clean_c.startswith("CSE4000"):
            continue
        d = problem.grid.day_of(a.start)
        for tid in dict.fromkeys(ev.teacher_ids):
            if tid:
                if ev.is_lab:
                    teacher_day_lab_counts[(tid, d)] = teacher_day_lab_counts.get((tid, d), 0) + 1
                else:
                    teacher_day_theory_counts[(tid, d)] = teacher_day_theory_counts.get((tid, d), 0) + 1
    max_teacher_labs_day = max(teacher_day_lab_counts.values(), default=0)
    max_teacher_theory_day = max(teacher_day_theory_counts.values(), default=0)
    double_lab_teacher_days = sum(1 for c in teacher_day_lab_counts.values() if c >= 2)

    result = {
        "ok": True,
        "status": solution.status,
        "mode": mode,
        "frozen_batches": actual_frozen_batches,
        "scheduled_batches": scheduled_new,
        "objective": solution.objective,
        "solve_time_seconds": round(solution.wall_seconds, 1),
        "same_course_consecutive_count": same_consec_count,
        "max_teacher_labs_day": max_teacher_labs_day,
        "max_teacher_theory_day": max_teacher_theory_day,
        "extra_lab_days": extra_lab_days,
        "double_lab_teacher_days": double_lab_teacher_days,
        "faults": faults,
        "warnings": warnings,
        "csv_url": "/api/routine/download/csv",
        "html_url": "/api/routine/download/html",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    latest_generation_result = result
    return result


@app.get("/api/routine/latest")
def get_latest_routine():
    global latest_generation_result
    if latest_generation_result:
        return latest_generation_result

    # Check if files already exist on disk
    csv_file = OUT_DIR / "routine.csv"
    html_file = OUT_DIR / "routine.html"
    if html_file.exists():
        return {
            "ok": True,
            "status": "CACHED",
            "objective": None,
            "faults": [],
            "warnings": [],
            "csv_url": "/api/routine/download/csv",
            "html_url": "/api/routine/download/html",
            "timestamp": datetime.fromtimestamp(html_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        }

    return {
        "ok": False,
        "status": "NONE",
        "message": "No routine has been generated yet.",
    }


@app.get("/api/routine/download/csv")
def download_csv():
    csv_file = OUT_DIR / "routine.csv"
    if not csv_file.exists():
        raise HTTPException(status_code=404, detail="routine.csv not generated yet")
    return FileResponse(csv_file, media_type="text/csv", filename="routine.csv")


@app.get("/api/routine/download/html")
def download_html():
    html_file = OUT_DIR / "routine.html"
    if not html_file.exists():
        raise HTTPException(status_code=404, detail="routine.html not generated yet")
    return FileResponse(html_file, media_type="text/html")


@app.middleware("http")
async def add_no_cache_headers(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static") or request.url.path == "/" or request.url.path.endswith(".js") or request.url.path.endswith(".css"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


# Mount /out for direct file access
app.mount("/out", StaticFiles(directory=str(OUT_DIR)), name="out")

# Mount /static for frontend CSS and JS
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
def index_page():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return HTMLResponse(content=index_file.read_text(encoding="utf-8"))
    return HTMLResponse("<h2>Routine Maker</h2><p>Static files loading...</p>")
