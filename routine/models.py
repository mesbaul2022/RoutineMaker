"""Domain objects for the departmental routine problem."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import json

from .timegrid import TimeGrid

THEORY = "theory"
SESSIONAL = "sessional"


@dataclass
class Teacher:
    id: str
    name: str
    short: str
    unavailable: set[int] = field(default_factory=set)  # flat slot indices
    max_periods_per_day: int = 4
    department: str = "CSE"
    no_consecutive_classes: bool = False  # H10 Flag: True = strictly no consecutive classes (same or diff course)

    def is_free(self, slots: list[int]) -> bool:
        return all(s not in self.unavailable for s in slots)


@dataclass
class Room:
    id: str
    name: str
    kind: str  # "theory", or a lab kind such as "software" / "hardware" / "network"
    capacity: int


@dataclass
class Batch:
    id: str
    name: str
    sections: list[str]
    groups: list[str]
    section_size: int
    group_size: int


@dataclass
class Course:
    code: str
    title: str
    batch: str
    kind: str  # THEORY or SESSIONAL
    room_kind: str = "theory"
    periods_per_week: int = 0  # theory only
    blocks_per_week: int = 0  # sessional only
    credit: float = 3.0
    paired_course_id: str | None = None
    teacher1_id: str | None = None
    teacher2_id: str | None = None
    # theory:    {section -> teacher_id}
    # sessional: {section -> {group -> [teacher_id, ...]}}
    teachers: dict = field(default_factory=dict)
    # Constraint 3: Course slot availability & fixed slots
    allowed_slots: set[int] = field(default_factory=set)
    blocked_slots: set[int] = field(default_factory=set)
    section_allowed_slots: dict[str, set[int]] = field(default_factory=dict)
    section_blocked_slots: dict[str, set[int]] = field(default_factory=dict)
    slot_room_rules: dict[int, str] = field(default_factory=dict)  # slot -> room_id
    section_slot_room_rules: dict[str, dict[int, str]] = field(default_factory=dict)  # sec -> slot -> room_id
    # Specific assigned rooms (overrides default room category matching if specified)
    allowed_rooms: list[str] = field(default_factory=list)
    section_allowed_rooms: dict[str, list[str]] = field(default_factory=dict)  # sec -> [room_id, ...]
    category: str | None = None
    # Section offering restriction (e.g. ["A"] or ["B"]); empty means all batch sections
    allowed_sections: list[str] = field(default_factory=list)

    @property
    def is_theory(self) -> bool:
        return self.kind == THEORY

    def active_sections(self, batch: Batch) -> list[str]:
        """Return ordered sections of `batch` in which this course is offered."""
        if not self.allowed_sections:
            return list(batch.sections)
        allowed_set = {s.strip().upper() for s in self.allowed_sections if s and s.strip()}
        if not allowed_set:
            return list(batch.sections)
        matched = [s for s in batch.sections if s.strip().upper() in allowed_set]
        return matched if matched else list(batch.sections)

    def theory_teacher(self, section: str) -> str:
        return self.teachers.get(section, "")

    def lab_teachers(self, section: str, group: str) -> list[str]:
        sec_val = self.teachers.get(section, {})
        if isinstance(sec_val, list):
            return list(sec_val)
        if isinstance(sec_val, dict):
            val = sec_val.get(group, [])
            return [val] if isinstance(val, str) else list(val)
        return [sec_val] if isinstance(sec_val, str) else []


def parse_target_sections(raw: str | list[str] | None, valid_sections: list[str] | None = None) -> list[str]:
    """Parse stored comma-separated or list target_sections into ordered unique tokens."""
    if not raw:
        return []
    tokens = raw if isinstance(raw, list) else str(raw).replace("/", ",").replace("+", ",").split(",")
    cleaned = []
    seen = set()
    valid_map = {s.strip().upper(): s.strip() for s in valid_sections} if valid_sections else None
    for tok in tokens:
        t = str(tok).strip().upper()
        if not t or t == "ALL":
            continue
        if valid_map is not None:
            if t not in valid_map:
                continue
            norm = valid_map[t]
        else:
            norm = t
        if norm.upper() not in seen:
            seen.add(norm.upper())
            cleaned.append(norm)
    if valid_sections and cleaned:
        order = {s.strip().upper(): i for i, s in enumerate(valid_sections)}
        cleaned.sort(key=lambda s: order.get(s.strip().upper(), 999))
    return cleaned


def format_target_sections(raw: str | list[str] | None, valid_sections: list[str] | None = None) -> str | None:
    """Serialize target sections to canonical comma-separated string, or None when unset."""
    if raw is None:
        return None
    if isinstance(raw, str) and not raw.strip():
        return None
    parsed = parse_target_sections(raw, valid_sections)
    if not parsed:
        return None
    return ",".join(parsed)


def infer_sections_from_allowed_rules(
    rule_sections: list[str | None], batch_sections: list[str]
) -> list[str] | None:
    """If allowed slot rules exclusively target a strict subset of batch sections, return them; else None."""
    if not rule_sections or not batch_sections:
        return None
    valid_upper = {s.strip().upper(): s.strip() for s in batch_sections if s and s.strip()}
    if len(valid_upper) <= 1:
        return None
    collected: set[str] = set()
    for raw_sec in rule_sections:
        sec = (raw_sec or "").strip().upper()
        if not sec or sec == "ALL":
            return None
        base = None
        if sec in valid_upper:
            base = sec
        elif len(sec) >= 2 and sec[-1].isdigit() and sec[:-1] in valid_upper:
            base = sec[:-1]
        if base is None:
            return None
        collected.add(base)
    inferred = [s for s in batch_sections if s.strip().upper() in collected]
    if inferred and 0 < len(inferred) < len(batch_sections):
        return inferred
    return None


def parse_section_allowed_rooms(
    raw: str | dict[str, list[str]] | None, valid_sections: list[str] | None = None
) -> dict[str, list[str]]:
    """Parse per-section room preferences from JSON dict string, compact 'A:R1;B:R2' text, or dict."""
    if not raw:
        return {}
    data: dict = {}
    if isinstance(raw, dict):
        data = raw
    elif isinstance(raw, str):
        s = raw.strip()
        if not s:
            return {}
        if s.startswith("{"):
            try:
                loaded = json.loads(s)
                if isinstance(loaded, dict):
                    data = loaded
            except ValueError:
                data = {}
        elif ":" in s or "=" in s:
            for part in s.split(";"):
                part = part.strip()
                if not part:
                    continue
                sep = ":" if ":" in part else ("=" if "=" in part else None)
                if not sep:
                    continue
                sec_tok, rms_raw = part.split(sep, 1)
                data[sec_tok.strip()] = [rm.strip() for rm in rms_raw.split(",") if rm.strip()]

    valid_map = {sec.strip().upper(): sec.strip() for sec in valid_sections} if valid_sections else None
    out: dict[str, list[str]] = {}
    for sec_k, rms in data.items():
        s_clean = str(sec_k).strip().upper()
        if not s_clean:
            continue
        if valid_map is not None:
            if s_clean not in valid_map:
                continue
            s_norm = valid_map[s_clean]
        else:
            s_norm = s_clean
        items = [rms] if isinstance(rms, str) else list(rms or [])
        cleaned = list(dict.fromkeys(str(r).strip() for r in items if str(r).strip()))
        if cleaned:
            out[s_norm] = cleaned
    return out


def format_section_allowed_rooms(
    raw: str | dict[str, list[str]] | None, valid_sections: list[str] | None = None
) -> str | None:
    """Serialize per-section allowed rooms to JSON string or None when empty."""
    parsed = parse_section_allowed_rooms(raw, valid_sections)
    if not parsed:
        return None
    return json.dumps(parsed, sort_keys=True)


def format_section_allowed_rooms_text(sec_rooms: dict[str, list[str]]) -> str:
    """Serialize per-section rooms into readable CSV format 'A:R1, R2; B:R3'."""
    if not sec_rooms:
        return ""
    return "; ".join(f"{sec}:{', '.join(rms)}" for sec, rms in sorted(sec_rooms.items()) if rms)


@dataclass
class Event:
    """One meeting that must be placed on the grid.

    A theory course meeting 3x/week produces 3 separate Events.
    A sessional produces one Event per (section, group) per weekly block.
    """

    eid: int
    course: Course
    batch_id: str
    section: str
    group: str | None  # None for theory (the whole section attends)
    length: int  # periods
    teacher_ids: list[str]
    room_kind: str
    size: int  # head count, for room capacity
    meeting_index: int  # 0-based index among sibling meetings of same course+section
    display_teacher: str = ""
    is_shared: bool = False
    paired_event_id: int | None = None
    allowed_slots: set[int] = field(default_factory=set)
    blocked_slots: set[int] = field(default_factory=set)
    allowed_rooms: list[str] = field(default_factory=list)
    slot_room_rules: dict[int, str] = field(default_factory=dict)  # slot -> room_id

    def __post_init__(self) -> None:
        if not self.allowed_rooms and self.course:
            sec_rooms = getattr(self.course, "section_allowed_rooms", None) or {}
            if self.section and self.section in sec_rooms and sec_rooms[self.section]:
                self.allowed_rooms = list(sec_rooms[self.section])
            elif getattr(self.course, "allowed_rooms", None):
                self.allowed_rooms = list(self.course.allowed_rooms)

    @property
    def is_lab(self) -> bool:
        return self.group is not None or self.length > 1 or not self.course.is_theory

    @property
    def cohort_keys(self) -> list[tuple]:
        """Which student cohorts are occupied by this event.

        A cohort is (batch, section, group). A theory class occupies EVERY
        group of its section, because the whole section sits in that room.
        """
        return []  # filled in by Problem, which knows the group list

    @property
    def label(self) -> str:
        tag = f"{self.batch_id} {self.section}"
        if self.group:
            tag += self.group
        return f"{self.course.code} ({tag})"


@dataclass
class Problem:
    grid: TimeGrid
    teachers: dict[str, Teacher]
    rooms: dict[str, Room]
    batches: dict[str, Batch]
    courses: list[Course]
    events: list[Event]
    options: dict

    def __post_init__(self) -> None:
        if "NO_ROOM" not in self.rooms:
            self.rooms["NO_ROOM"] = Room(id="NO_ROOM", name="", kind="no_room", capacity=999)

    # ------------------------------------------------------------- cohorts

    def cohorts(self) -> list[tuple]:
        keys = []
        for b in self.batches.values():
            for s in b.sections:
                for g in b.groups:
                    keys.append((b.id, s, g))
        return keys

    def cohorts_of(self, event: Event) -> list[tuple]:
        batch = self.batches[event.batch_id]
        if event.section in ("A/B", "ALL", "A+B", "AB"):
            return [(event.batch_id, s, g) for s in batch.sections for g in batch.groups]
        if event.group is None:
            return [(event.batch_id, event.section, g) for g in batch.groups]
        if "/" in event.group or "," in event.group:
            grps = [g.strip() for g in event.group.replace("/", ",").split(",") if g.strip()]
            return [(event.batch_id, event.section, g) for g in grps]
        return [(event.batch_id, event.section, event.group)]

    def feasible_rooms(self, event: Event) -> list[Room]:
        clean_code = event.course.code.replace(" ", "").upper()
        if clean_code in ("CSE3200", "CSE4000") or clean_code.startswith("CSE4000") or event.room_kind in ("no_room", "none", ""):
            return [self.rooms["NO_ROOM"]]

        # Specific user-selected rooms take highest priority
        if event.allowed_rooms:
            cand = []
            for r_raw in event.allowed_rooms:
                r_key = r_raw.strip()
                if not r_key:
                    continue
                # 1. Match room ID directly
                if r_key in self.rooms:
                    r = self.rooms[r_key]
                    if r.capacity >= event.size and r not in cand:
                        cand.append(r)
                    continue
                # 2. Match room ID or Room Name case-insensitively
                matches = [
                    r for r in self.rooms.values()
                    if r.id.lower() == r_key.lower() or r.name.lower() == r_key.lower()
                ]
                for r in matches:
                    if r.capacity >= event.size and r not in cand:
                        cand.append(r)
            if cand:
                return cand
            # If all assigned rooms exist but capacity was slightly below threshold, return them anyway
            lenient = [
                r for r in self.rooms.values()
                if any(r.id.lower() == r_raw.strip().lower() or r.name.lower() == r_raw.strip().lower() for r_raw in event.allowed_rooms if r_raw.strip())
            ]
            if lenient:
                return lenient

        if not event.is_lab:
            home_rooms = self.options.get("home_rooms", {})
            home_id = home_rooms.get(f"{event.batch_id}|{event.section}")
            slot_rooms = []
            if hasattr(event, "slot_room_rules") and event.slot_room_rules:
                for rid in event.slot_room_rules.values():
                    if rid in self.rooms and self.rooms[rid] not in slot_rooms:
                        slot_rooms.append(self.rooms[rid])
                    else:
                        for r in self.rooms.values():
                            if (r.id.lower() == rid.lower() or r.name.lower() == rid.lower()) and r not in slot_rooms:
                                slot_rooms.append(r)

            cand = [
                r
                for r in self.rooms.values()
                if r.kind in ("theory", "year1_theory") and r.capacity >= event.size
            ]
            # Put section homeroom first as default priority without hard-blocking other theory rooms
            if home_id and home_id in self.rooms:
                h_room = self.rooms[home_id]
                if h_room in cand:
                    cand.remove(h_room)
                cand.insert(0, h_room)
            for sr in slot_rooms:
                if sr not in cand:
                    cand.append(sr)
            if cand:
                return cand

        # Specific hardware labs
        if event.room_kind == "hardware_lab_107" or clean_code in ("CSE3106", "CSE2104"):
            if "CSE-107" in self.rooms:
                return [self.rooms["CSE-107"]]
        if event.room_kind == "hardware_lab_108" or clean_code == "CSE1204":
            if "CSE-108" in self.rooms:
                return [self.rooms["CSE-108"]]

        # Technical Writing and Seminar (CSE 3230) in CSE Room 501
        if event.room_kind == "seminar_501" or clean_code == "CSE3230":
            if "CSE-501" in self.rooms:
                return [self.rooms["CSE-501"]]

        # Non-Departmental Specific Labs
        if event.room_kind == "eee_lab" or clean_code in ("EEE1208", "EEE2118"):
            if "EEE-LAB" in self.rooms:
                return [self.rooms["EEE-LAB"]]
        if event.room_kind == "mecha_lab" or clean_code == "ME2170":
            if "MECHA-LAB" in self.rooms:
                return [self.rooms["MECHA-LAB"]]
        if event.room_kind == "ece_lab" or clean_code in ("ECE2214", "ECE2208"):
            if "ECE-104" in self.rooms:
                return [self.rooms["ECE-104"]]
        if event.room_kind == "chem_lab" or clean_code == "CHEM1208":
            if "CHEM-LAB" in self.rooms:
                return [self.rooms["CHEM-LAB"]]
        if event.room_kind == "hum_lab" or clean_code == "HUM1108":
            if "HUM-LAB" in self.rooms:
                return [self.rooms["HUM-LAB"]]
        if event.room_kind == "phy_lab" or clean_code == "PHY1108":
            if "PHY-LAB" in self.rooms:
                return [self.rooms["PHY-LAB"]]

        # Departmental Software Labs: CSE Lab 103, 104, 201, 202, 305, and dual-use backup CSE Room 306
        if event.room_kind in ("cse_lab", "year1_cse_lab", "ai_lab", "network_lab"):
            software_ids = ["CSE-103", "CSE-104", "CSE-201", "CSE-202", "CSE-305", "CSE-306"]
            cand = [
                self.rooms[rid]
                for rid in software_ids
                if rid in self.rooms and self.rooms[rid].capacity >= event.size
            ]
            if cand:
                return cand

        return [
            r
            for r in self.rooms.values()
            if r.kind == event.room_kind and r.capacity >= event.size
        ]

    def feasible_starts(self, event: Event) -> list[int]:
        """Start slots allowed by the grid, assigned teachers, and course slot constraints (Constraint 3)."""
        if event.is_lab:
            candidates = self.grid.lab_start_slots(event.length)
        else:
            candidates = self.grid.theory_start_slots()

        allowed = []
        for s in candidates:
            covered = self.grid.covered_slots(s, event.length)
            # 1. Teacher unavailability
            if not all(self.teachers[t].is_free(covered) for t in event.teacher_ids):
                continue
            # 2. Course blocked slots (blacklist)
            if any(slot in event.blocked_slots for slot in covered):
                continue
            # 3. Course allowed slots (whitelist / fixed slots)
            if event.allowed_slots and not all(slot in event.allowed_slots for slot in covered):
                continue
            allowed.append(s)
        return allowed


def _resolve_forced_room_at_slot(problem: Problem, ev: Event, start: int) -> str | None:
    """Return physical room_id if `ev` can only take a single physical room at `start`."""
    clean_code = ev.course.code.replace(" ", "").upper()
    if clean_code in ("CSE3200", "CSE4000") or clean_code.startswith("CSE4000") or ev.room_kind in ("no_room", "none", ""):
        return None
    rooms = problem.feasible_rooms(ev)
    if getattr(ev, "slot_room_rules", None):
        covered = problem.grid.covered_slots(start, ev.length)
        for c_slot in covered:
            if c_slot in ev.slot_room_rules:
                req = ev.slot_room_rules[c_slot].strip()
                if req in problem.rooms and req not in ("NO_ROOM", ""):
                    return req
                for r in problem.rooms.values():
                    if r.id.lower() == req.lower() or r.name.lower() == req.lower():
                        return r.id if r.id not in ("NO_ROOM", "") else None
    if len(rooms) == 1 and rooms[0].id not in ("NO_ROOM", "", None):
        return rooms[0].id
    return None


def find_fixed_slot_collisions(
    problem: Problem,
    freeze: dict[int, tuple[str, int]] | None = None,
) -> tuple[list[str], list[str], list[str]]:
    """Detect H3 room, H2 teacher, and H1 cohort collisions on forced/pinned slots.

    Checks frozen placements, single-slot pinned events, AND saturated multi-meeting bundles
    (e.g., co-taught courses with m meetings forced 1-to-1 onto m allowed slots).
    Returns (room_errors, teacher_errors, cohort_errors).
    """
    grid = problem.grid
    starts_map = {
        ev.eid: ([freeze[ev.eid][1]] if (freeze and ev.eid in freeze) else problem.feasible_starts(ev))
        for ev in problem.events
    }

    fixed_room_slot: dict[tuple[str, int], dict[tuple, Event]] = defaultdict(dict)
    fixed_teacher_slot: dict[tuple[str, int], dict[tuple, Event]] = defaultdict(dict)
    fixed_cohort_slot: dict[tuple[tuple, int], dict[tuple, Event]] = defaultdict(dict)

    def _bkey(ev: Event) -> tuple:
        return (ev.course.code, ev.batch_id, ev.section, ev.group)

    bundles: dict[tuple, list[Event]] = defaultdict(list)
    for ev in problem.events:
        bundles[_bkey(ev)].append(ev)
        starts = starts_map[ev.eid]
        if len(starts) != 1:
            continue
        s0 = starts[0]
        if freeze and ev.eid in freeze:
            rid = freeze[ev.eid][0]
            if rid in ("NO_ROOM", "", None):
                rid = None
        else:
            rid = _resolve_forced_room_at_slot(problem, ev, s0)
        bkey = _bkey(ev)
        for t in range(s0, s0 + ev.length):
            if rid:
                fixed_room_slot[(rid, t)][bkey] = ev
            for tid in dict.fromkeys(ev.teacher_ids):
                if tid:
                    fixed_teacher_slot[(tid, t)][bkey] = ev
            for ck in problem.cohorts_of(ev):
                fixed_cohort_slot[(ck, t)][bkey] = ev

    # Saturated multi-meeting bundles (co-taught fixed slots: m meetings == m distinct start slots)
    for bkey, grp_evs in bundles.items():
        if len(grp_evs) < 2:
            continue
        if any(freeze and e.eid in freeze for e in grp_evs):
            continue
        if any(not starts_map[e.eid] for e in grp_evs):
            continue
        union_starts: set[int] = set()
        for e in grp_evs:
            union_starts.update(starts_map[e.eid])
        if len(union_starts) != len(grp_evs):
            continue
        distinct_days = {grid.day_of(s) for s in union_starts}
        if len(distinct_days) != len(grp_evs):
            continue
        rep = grp_evs[0]
        common_tids = set.intersection(*(set(e.teacher_ids) for e in grp_evs if e.teacher_ids)) if all(e.teacher_ids for e in grp_evs) else set()
        for s0 in sorted(union_starts):
            cands_at_s = [e for e in grp_evs if s0 in starts_map[e.eid]]
            forced_rids = {_resolve_forced_room_at_slot(problem, e, s0) for e in cands_at_s}
            forced_rid = next(iter(forced_rids)) if len(forced_rids) == 1 else None
            for t in range(s0, s0 + rep.length):
                for ck in problem.cohorts_of(rep):
                    fixed_cohort_slot[(ck, t)][bkey] = rep
                if forced_rid:
                    fixed_room_slot[(forced_rid, t)][bkey] = rep
                for tid in common_tids:
                    if tid:
                        fixed_teacher_slot[(tid, t)][bkey] = rep

    room_errors: list[str] = []
    seen_room: set[tuple[str, int]] = set()
    for (rid, t), bdict in sorted(fixed_room_slot.items(), key=lambda x: (x[0][1], x[0][0])):
        if len(bdict) > 1 and (rid, t) not in seen_room:
            seen_room.add((rid, t))
            rname = problem.rooms[rid].name if rid in problem.rooms else rid
            labels = sorted({e.label for e in bdict.values()})
            room_errors.append(
                f"Fixed Slot Room Collision in {rname} ({rid}) at {grid.describe(t)}: {', '.join(labels)}."
            )

    teacher_errors: list[str] = []
    seen_teacher: set[tuple[str, int]] = set()
    for (tid, t), bdict in sorted(fixed_teacher_slot.items(), key=lambda x: (x[0][1], x[0][0])):
        if len(bdict) > 1 and (tid, t) not in seen_teacher:
            seen_teacher.add((tid, t))
            t_obj = problem.teachers.get(tid)
            tlabel = f"{t_obj.name} ({t_obj.short})" if t_obj else tid
            labels = sorted({e.label for e in bdict.values()})
            teacher_errors.append(
                f"H2 Teacher Fixed-Slot Conflict — {tlabel} is pinned to multiple classes at "
                f"{grid.describe(t)}: {', '.join(labels)}."
            )

    cohort_errors: list[str] = []
    seen_cohort: set[tuple[str, int, tuple[str, ...]]] = set()
    for (ck, t), bdict in sorted(fixed_cohort_slot.items(), key=lambda x: (x[0][1], str(x[0][0]))):
        if len(bdict) > 1:
            cevs = list(bdict.values())
            if len(cevs) == 2 and cevs[0].paired_event_id == cevs[1].eid:
                continue
            cohort_str = f"{ck[0]} Sec {ck[1]}" if len(ck) >= 2 else str(ck)
            labels = sorted({e.label for e in cevs})
            dedup_key = (cohort_str, t, tuple(labels))
            if dedup_key in seen_cohort:
                continue
            seen_cohort.add(dedup_key)
            cohort_errors.append(
                f"H1 Student Cohort Fixed-Slot Conflict for {cohort_str} at {grid.describe(t)}: {', '.join(labels)}."
            )

    return room_errors, teacher_errors, cohort_errors
