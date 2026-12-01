"""Domain objects for the departmental routine problem."""

from __future__ import annotations

from dataclasses import dataclass, field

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

    @property
    def is_theory(self) -> bool:
        return self.kind == THEORY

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
        if not self.allowed_rooms and self.course and hasattr(self.course, "allowed_rooms") and self.course.allowed_rooms:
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

            if home_id and home_id in self.rooms:
                h_room = self.rooms[home_id]
                res = [h_room]
                for sr in slot_rooms:
                    if sr not in res:
                        res.append(sr)
                return res

            cand = [
                r
                for r in self.rooms.values()
                if r.kind == "theory" and r.capacity >= event.size
            ]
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
