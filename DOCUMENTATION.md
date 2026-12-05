# KUET CSE Class Routine Maker: Comprehensive Technical Documentation & User Guide

**Department of Computer Science and Engineering**  
**Khulna University of Engineering & Technology (KUET)**  
*Automated Academic Timetabling Platform powered by Google OR-Tools CP-SAT*

> **Live Interactive Web Application**: Start the server (`python run_app.py --port 8000`) and open [http://localhost:8000](http://localhost:8000/) to explore the **Home Dashboard & Fresh User Guide**, configure faculty, courses, classrooms, custom time slots, and generate mathematically verified timetables interactively.

---

## Table of Contents
1. [Executive Overview & System Architecture](#1-executive-overview--system-architecture)
2. [End-to-End System Workflow](#2-end-to-end-system-workflow)
3. [Core Features, UI Workspace & User Guide](#3-core-features-ui-workspace--user-guide)
   - 3.1 [Home Dashboard & Fresh User Onboarding (`Home`)](#31-home-dashboard--fresh-user-onboarding-home)
   - 3.2 [Flexible Bulk Import / Export Hub & Input Formats (`Bulk I/O`)](#32-flexible-bulk-import--export-hub--input-formats-bulk-io)
   - 3.3 [Department Class Time Slots & Schedule Customizer (`Time Slots`)](#33-department-class-time-slots--schedule-customizer-time-slots)
   - 3.4 [Classrooms & Laboratories Facility Manager (`Rooms & Labs`)](#34-classrooms--laboratories-facility-manager-rooms--labs)
   - 3.5 [Faculty Management & Manual Slot Flexibility (`Teachers` — Constraint 1, Flagged `H10`/`S10` & `H12`/`S11`)](#35-faculty-management--manual-slot-flexibility-teachers--constraint-1-flagged-h10s10--h12s11)
   - 3.6 [Course Room Preferences, Hierarchical Slot + Room Pinning (`Courses` — Constraint 3 / H11)](#36-course-room-preferences-hierarchical-slot--room-pinning-courses--constraint-3--h11)
   - 3.7 [Dynamic Term Status Control (`ON` vs `OFF`) & Resource Refresh](#37-dynamic-term-status-control-on-vs-off--resource-refresh)
   - 3.8 [Course Assignment, Section Offering Scope & Batch Scoping (`Assignments` — H8)](#38-course-assignment-section-offering-scope--batch-scoping-assignments--h8)
   - 3.9 [Master Routine, Concurrent Multi-Group Lab Rendering & Multi-Perspective Views (`Master Routine`)](#39-master-routine-concurrent-multi-group-lab-rendering--multi-perspective-views-master-routine)
   - 3.10 [Incremental / Freeze Routine Generation & Diagnostics (`Generate`)](#310-incremental--freeze-routine-generation--diagnostics-generate)
   - 3.11 [Project & Thesis (`CSE 3200` / `CSE 4000`) & Joint Seminar (`CSE 3230`)](#311-project--thesis-cse-3200--cse-4000--joint-seminar-cse-3230)
4. [Mathematical Formulation & CP-SAT Implementation Logic](#4-mathematical-formulation--cp-sat-implementation-logic)
   - 4.1 [Configurable Time Grid, Contiguous Blocks & Break Boundaries](#41-configurable-time-grid-contiguous-blocks--break-boundaries)
   - 4.2 [Domain Pruning, Decision Variables & $O(1)$ Coverage Indexing](#42-domain-pruning-decision-variables--o1-coverage-indexing)
   - 4.3 [All Hard Constraints & Pins (`H0`–`H13` & `Freeze`)](#43-all-hard-constraints--pins-h0h13--freeze)
   - 4.4 [Academic & Domain Event Compilation Rules](#44-academic--domain-event-compilation-rules)
   - 4.5 [All Soft Constraints (`S1`–`S12`) & Objective Function](#45-all-soft-constraints-s1s12--objective-function)
   - 4.6 [Three-Stage Warm-Start Solving Pipeline](#46-three-stage-warm-start-solving-pipeline)
   - 4.7 [Exact Pre-Solve Validator & Root-Cause Ablation Engine](#47-exact-pre-solve-validator--root-cause-ablation-engine)
   - 4.8 [Independent Zero-Trust Verification Auditor](#48-independent-zero-trust-verification-auditor)
5. [Database Schema & REST API Reference](#5-database-schema--rest-api-reference)
6. [Visual Walkthrough & Feature Verification](#6-visual-walkthrough--feature-verification)
7. [Operational Scenario: Preserving Running Routines](#7-operational-scenario-preserving-running-routines)
8. [Constraint Quick-Reference Matrix & Summary](#8-constraint-quick-reference-matrix--summary)

---

## 1. Executive Overview & System Architecture

The **KUET CSE Class Routine Maker** solves the NP-hard departmental University Timetabling Problem (UTP) using **Google OR-Tools CP-SAT**. Rather than relying on heuristic swaps that break when constraints interact tightly, the system encodes all institutional rules as an exact constraint satisfaction and linear optimization program backed by a mathematical pre-solve prover, a post-solve ablation diagnostician, and a full-featured interactive web application.

Key capabilities handled natively:
- **Project-Tailored Home Dashboard & Onboarding**: Landing portal (`🏠 Home`) displaying live active terms, department schedule topology, resource KPIs, and a 5-step quick-start guide for first-time coordinators.
- **Flexible Bulk Data Import/Export (`Bulk I/O`)**: Multi-sheet Excel Master Workbook (`.xlsx`) with auto-generated `Instructions` documentation tabs and per-entity `.xlsx`/`.csv` import/export pipelines (`app/bulk_io.py`) for **Teachers**, **Courses**, and **Rooms & Labs**.
- **Customizable Department Time Grid (`Time Slots`)**: Persistent UI and API customizer (`AppSetting` key `time_grid`) configuring daily start times, period length, periods per day, lab block length, working days, and named breaks (Snack/Lunch) with live timeline preview.
- **Granular 3-Mode Room Assignment Preferences**: Dedicated `Rooms & Labs` manager plus course-level switching between **`Auto (Category)`** (dynamic category pool with soft theory homeroom preference `S12`), **`Specific Room(s)`** (`Course.allowed_rooms` — allowing Section A & B to share a single room like `CSE Room 105`), and **`Per-Section Room(s)`** (`Course.section_allowed_rooms` — assigning distinct custom rooms to `Sec A` vs `Sec B`).
- **Course, Section & Group-Level Slot + Target Room Pinning (`Constraint 3` / `H11`)**: Interactive weekly grid and rule builder allowing fixed/blocked slots optionally scoped to **`All Sections & Groups`**, **`Section A` / `Section B`**, or **1.5-credit lab groups (`Group A1`, `Group A2`, `Group B1`, `Group B2`)**, paired with an optional target room selector (`CourseSlotRule.room_id`).
- **Concurrent Multi-Group Lab Cell Rendering**: Timetable cells stack multiple distinct lab courses or rooms running simultaneously for different groups of the same section (e.g., `CSE1204 (B1)` in `CSE Lab 107` and `CSE1206 (B2)` in `CSE Lab 104` in Monday `P7–P9`) inside both Section timetables and the Master Batches view.
- **Constraint 1 (`H7`)**: Per-teacher daily/weekly slot unavailability matrices plus full-week `on_leave` blocking.
- **Per-Teacher Consecutive Classes Flag (`H10` / `S10`)**:
  - **Flag `ON` (`no_consecutive_classes = True`)**: Hard rule **`H10`** strictly forbids **ANY** two separate consecutive classes (`eid1 != eid2`)—covering **both** same-course (Section A/B) and different-course transitions—and automatically excludes Soft Constraint **`S10`** for that teacher.
  - **Flag `OFF` (`no_consecutive_classes = False`)**: Other teachers may take consecutive classes of **both** same and different courses freely, while Soft Constraint **`S10`** (`-30` bonus) actively prioritizes assigning back-to-back Section A & B classes of the same course whenever possible.
- **Teacher Daily Lab & Theory Caps (`H12`, `H13`, `S11`)**: Strict daily per-teacher ceilings of at most `2` lab sessions (`H12`) and at most `3` theory classes (`H13`) per day—allowing mixed days with `2` labs + up to `3` theory classes (`S11` still rewards $\le 1$ lab/day when feasible, and student cohorts remain uncapped).
- **Dynamic Term Control & Freeze Scheduling**: Toggling any term `OFF` automatically clears its stale `scheduled_assignments` rows to free teachers and rooms immediately; **Incremental / Freeze Mode** locks existing ongoing batches (`x == 1`) while fitting new terms around them.

### System Architecture Diagram

```mermaid
graph TD
    UI["Web Frontend (app/static/index.html, app.js, style.css)"] <-->|"REST API / JSON"| API["FastAPI Backend (app/main.py)"]
    BulkUI["Bulk I/O Hub & Templates (.xlsx / .csv)"] <-->|"Upload / Download"| BulkEngine["Bulk I/O Engine (app/bulk_io.py)"]
    BulkEngine <-->|"SQLAlchemy Upsert / Export"| DB

    subgraph Storage["Persistence Layer"]
        DB[("SQLite: routine.db (app/db.py)")]
        API <-->|"SQLAlchemy ORM"| DB
    end

    subgraph ProblemModeling["Dynamic TimeGrid, Compilation & Exact Pre-Validation"]
        TG["Configurable TimeGrid Builder (routine/timegrid.py)"]
        DBLoader["Event & Rule Compiler (app/db_loader.py)"]
        Validator["8-Step Pre-Solve Validator + H10/H12/H13 DP (validate_db_problem)"]
        DB --> TG --> DBLoader --> Validator
    end

    subgraph OptimizationEngine["CP-SAT Staged Optimization Engine (routine/scheduler.py)"]
        Solver["RoutineScheduler"]
        Phase1["Phase 1: Pure Feasibility (w = 0)"]
        Phase1b["Phase 1b: Lab Spread S11 + Room Priority S9 Polish"]
        Phase2["Phase 2: Full Objective S1-S11 Warm-Start (AddHint)"]
        Diag["Post-Failure Root-Cause Ablation (diagnose_infeasibility)"]
        Validator -->|"0 Errors"| Solver
        Solver --> Phase1 --> Phase1b --> Phase2
        Solver -.->|"INFEASIBLE / UNKNOWN"| Diag
    end

    subgraph PostProcessing["Independent Audit & Rendering"]
        HardVerify["Zero-Trust Checker H0-H13 (tools/verify.py)"]
        ReportGen["HTML & CSV Renderer (routine/report.py)"]
        Phase2 --> HardVerify
        HardVerify -->|"0 Faults"| ReportGen
        ReportGen --> MasterHTML["Interactive Routine (out/routine.html)"]
        ReportGen --> FlatCSV["CSV Export (out/routine.csv)"]
    end

    ReportGen --> API
    Diag --> API
```

---

## 2. End-to-End System Workflow

Timetable generation executes through a deterministic pipeline orchestrated by [`generate_routine`](app/main.py#L1769-L1927):

1. **Department Schedule & Resource Setup**: Configure working days, period durations, and break boundaries in SQLite (`AppSetting` key `time_grid`, [`get_db_time_grid_config`](app/db.py#L805-L822)), and populate [`Teacher`](app/db.py#L19-L31), [`Room`](app/db.py#L34-L40), and [`Course`](app/db.py#L58-L82) rows manually or via Excel/CSV upload ([`app/bulk_io.py`](app/bulk_io.py)).
2. **Faculty Availability & Course Constraints**: Define teacher unavailability ([`TeacherUnavailable`](app/db.py#L98-L105)) and course/section/group slot + optional room rules ([`CourseSlotRule`](app/db.py#L108-L120)), plus optional shared (`Course.allowed_rooms`) or per-section (`Course.section_allowed_rooms`) specific rooms.
3. **Term Activation & Teacher Assignments**: Only batches toggled `status='on'` are compiled into active scheduling events. Turning any batch `'off'` via [`update_batch_status`](app/main.py#L1544-L1566) deletes its `ScheduledAssignment` records immediately so classrooms, labs, and teachers become free. Assigning `teacher1_id` / `teacher2_id` activates elective (`optional_ii` / `optional_iii`) offerings.
4. **Dynamic Domain Compilation**: [`load_problem_from_db`](app/db_loader.py#L182-L444) builds the configured [`TimeGrid`](app/db_loader.py#L137-L179) and compiles active rows into [`Problem`](routine/models.py#L294-L464), [`Course`](routine/models.py#L48-L101), and [`Event`](routine/models.py#L239-L290) objects via [`_build_events`](app/db_loader.py#L447-L785), resolving Constraint 1, hierarchical Group $\to$ Section $\to$ Course Constraint 3 rules, custom/per-section room assignments, and per-slot target room bindings (`slot_room_rules`).
5. **Exact Mathematical Pre-Validation**: [`validate_db_problem`](app/db_loader.py#L980-L1306) runs 8 soundness checks—including [`find_fixed_slot_collisions`](routine/models.py#L488-L606) covering single-slot pins, saturated co-taught multi-slot fixed bundles, and frozen placements (`H3` room, `H2` teacher, and `H1` cohort collisions), Kuhn bipartite matchings ([`_has_bipartite_matching`](app/db_loader.py#L788-L805)) for `H4`, `H12`, & `H13`, and an exact per-day bitmask + cross-day dynamic programming capacity proof ([`_max_teacher_capacity_under_h4_h10`](app/db_loader.py#L808-L977)).
6. **Incremental Freeze Pinning & Staged CP-SAT Solve**:
   - In **Incremental Mode**, prior placements for selected frozen batches are loaded from `scheduled_assignments` ([`get_saved_placements_map`](app/db.py#L682-L692)) and locked via [`_c_freeze`](routine/scheduler.py#L365-L385). In **Full Generation Mode**, all old `scheduled_assignments` rows are cleared prior to saving.
   - [`solve_routine`](routine/scheduler.py#L903-L988) executes Phase 1 (feasibility), Phase 1b (lab-spread & room-priority warm polish), and Phase 2 (full 12-term objective optimization including soft `homeroom_preference` `S12`).
7. **Failure Diagnostics (if unsolvable)**: [`diagnose_infeasibility`](routine/scheduler.py#L1048-L1269) runs [`find_fixed_slot_collisions`](routine/models.py#L488-L606) for direct & saturated co-taught fixed-slot collisions and controlled relaxation probes ([`_quick_phase1_ok`](routine/scheduler.py#L1007-L1045), checking `skip_h10+skip_h12+skip_h13` before blaming daily/consecutive caps) to pinpoint the exact frozen batch, slot collision, overloaded teacher (`H10`/`H12`/`H13`), Constraint 3 rule, Constraint 1 rule, or `H9` conflict.
8. **Zero-Trust Verification & Output Rendering**: [`verify`](tools/verify.py#L26-L305) independently audits `H0`–`H13`, after which assignments save to `scheduled_assignments` and render to [`out/routine.html`](out/routine.html) and [`out/routine.csv`](out/routine.csv) via [`routine/report.py`](routine/report.py).

---

## 3. Core Features, UI Workspace & User Guide

The web interface (`app/static/index.html`, `app/static/app.js`, `app/static/style.css`) organizes the workflow across **8 primary navigation tabs** plus the global **Bulk I/O** hub:

| Navigation Tab | Purpose & Key Capability |
|:---|:---|
| **`🏠 Home`** | Project landing portal with live active term pills, schedule summary, KPI cards, and 5-step onboarding guide. |
| **`👨‍🏫 Teachers`** | Add/edit/remove teachers, toggle `Active` / `On Leave`, manage Constraint 1 slot unavailability rules, and bulk import/export teachers. |
| **`📚 Courses`** | Canonical 8-term catalog (`1-1`..`4-2`), term `ON`/`OFF` controls, specific room preferences (`allowed_rooms`), Constraint 3 section/group slot + room pinning, and bulk import/export. |
| **`🏫 Rooms & Labs`** | Manage physical theory rooms, departmental software/hardware labs, and non-departmental labs with capacities and categories, plus bulk import/export. |
| **`📋 Assignments`** | Quick course-by-course assignment interface across active running terms enforcing `H8` and lab co-teaching. |
| **`📊 Master Routine`** | Embedded live HTML routine viewer (`Teachers`, `Labs & Rooms`, and `Batches & Sections` master tables + individual sheets) with CSV/PDF download. |
| **`⏰ Time Slots`** | Interactive department schedule customizer (day start, period duration, periods/day, lab length, working days, breaks) with live preview and reset. |
| **`⚡ Generate`** | CP-SAT generation center featuring **Incremental / Freeze Mode** vs **Full Generation Mode**, solve budget selector, validation diagnostics, and verification fault reporting. |
| **`📦 Bulk I/O`** *(header button)* | Unified modal hub for downloading formatted Excel/CSV templates, exporting live database records, and importing datasets with validation. |

---

### 3.1 Home Dashboard & Fresh User Onboarding (`Home`)
Opening [http://localhost:8000](http://localhost:8000/) takes the user to **`🏠 Home`** (`tab-home`), providing an immediate executive overview:
- **Live System Snapshot**: Displays currently running (`ON`) terms, active department hours & period configuration (e.g., `08:00 AM – 05:00 PM`, `9 periods/day · 50 min/class · Sun–Thu`), and CP-SAT optimization readiness.
- **Interactive Resource KPIs**: Clickable stat cards showing active vs total teachers, curriculum courses across running terms, categorized classrooms & labs, and department time grid settings.
- **5-Step Fresh User Onboarding Guide**: Walks new users chronologically from **Step 1 (Time Slots)** $\to$ **Step 2 (Bulk/Manual Teachers, Courses & Rooms)** $\to$ **Step 3 (Activate Terms & Assign Teachers)** $\to$ **Step 4 (Availability & Fixed Slots)** $\to$ **Step 5 (Generate, Verify & Export)**.

---

### 3.2 Flexible Bulk Import / Export Hub & Input Formats (`Bulk I/O`)

Manual one-by-one entry for an entire department (50+ teachers, ~100 courses, 20+ rooms) is tedious. Implemented in [`app/bulk_io.py`](app/bulk_io.py) and exposed via [`app/main.py`](app/main.py#L1821-L1895), the **Bulk I/O** system provides:
- **Downloadable Blank/Sample Templates**: Pre-styled `.xlsx` workbooks (including a dedicated `Instructions (...)` documentation worksheet and required-column color highlights) and clean `.csv` templates.
- **Live Database Export**: Export current live Teachers, Courses (all terms or filtered by batch), Rooms, or an **All-in-One Master Workbook (`.xlsx`)** containing synchronized `Overview & Guide`, `Rooms`, `Teachers`, and `Courses` sheets.
- **Idempotent Upsert Importing**: Uploading matches existing records case-insensitively by key identifier (`short_code` / slug for Teachers, uppercase `course_code` for Courses, uppercase `room_code` for Rooms), updating existing entries or creating new ones without duplicating records. Header normalization ([`_normalize_key`](app/bulk_io.py#L733-L738)) strips `*`, parentheses, slashes, and hyphens so flexible header spelling works seamlessly.
- **Strict Dependency Sequencing in Master Workbook Imports**: [`import_all_in_one_workbook`](app/bulk_io.py#L1152-L1177) always processes sheets in order **`Rooms` $\to$ `Teachers` $\to$ `Courses`**, and automatically runs `_sync_course_assignments` so teacher assignments immediately populate the `assignments` matrix.

#### Input Format Specification for Fresh Users

##### 1. Teachers Format (`Teachers` sheet or `teachers.csv` / `teachers.xlsx`)
Defined in [`TEACHER_COLUMNS`](app/bulk_io.py#L85-L122) and imported via [`import_teachers_data`](app/bulk_io.py#L809-L902):

| Column Header | Req. | Accepted Values / Format | Description & Example |
|:---|:---:|:---|:---|
| `Full Name *` | **Yes** | Non-empty text | Full faculty name, e.g., `Dr. M. M. A. Hashem` |
| `Short Code *` | **Yes** | 2–4 uppercase letters (unique) | Official display code used on routines, e.g., `MMA`, `DD`, `IH` |
| `Department` | No | `CSE`, `CHEM`, `ECE`, `EEE`, `HUM`, `IEM`, `MATH`, `ME`, `PHY` (or custom) | Defaults to `CSE`; unknown codes auto-register in `departments` |
| `Status` | No | `Active` or `On Leave` | Setting `On Leave` blocks all 45 weekly slots; defaults to `Active` |
| `Max Periods / Day` | No | Integer `1`–`9` | Daily load guideline (soft S4 & hard ceiling `cap * n_days`); defaults to `5` |
| `No Consecutive Classes` | No | `Yes`/`ON` or `No`/`OFF` | `Yes`/`ON` forbids consecutive same/different-course classes (`H10` strict, `S10` disabled); `No`/`OFF` allows both and prioritizes same-course back-to-back (`S10`). Default: `No` |

##### 2. Courses Format (`Courses` sheet or `courses.csv` / `courses.xlsx`)
Defined in [`COURSE_COLUMNS`](app/bulk_io.py#L124-L197) and imported via [`import_courses_data`](app/bulk_io.py#L905-L1089):

| Column Header | Req. | Accepted Values / Format | Description & Example |
|:---|:---:|:---|:---|
| `Course Code *` | **Yes** | Alphanumeric code (spaces stripped) | Unique course code, e.g., `CSE1203`, `CHEM1207`, `CSE3200` |
| `Course Title *` | **Yes** | Non-empty text | Full title, e.g., `Digital Logic Design` |
| `Batch / Term *` | **Yes** | `1-1`, `1-2`, `2-1`, `2-2`, `3-1`, `3-2`, `4-1`, `4-2` | Academic term ID (or matching term name e.g. `1st Year 2nd Term`) |
| `Course Type *` | **Yes** | `Theory` or `Sessional` | Accepts `Theory` or `Sessional` / `Lab` |
| `Credit` | No | `3.0`, `2.0`, `1.5`, `0.75` | `0.75` configures bi-weekly alternating lab blocks; default `3.0` (theory) / `1.5` (sessional) |
| `Required Room Kind` | No | `theory`, `cse_lab`, `hardware_lab_107`, `hardware_lab_108`, `seminar_501`, `chem_lab`, `phy_lab`, `hum_lab`, `ece_lab`, `eee_lab`, `mecha_lab`, `no_room` | Room pool category (`ROOM_KIND_NORMALIZATION` also accepts aliases like `seminar`, `hardware_lab`, `none`) |
| `Allowed Specific Rooms` | No | Shared list (`CSE-105`) OR Per-section map (`A:CSE-105; B:CSE-306`) or blank | Optional override list (blank = dynamic category pool with soft theory homeroom preference `S12`). Per-section mappings persist in `section_allowed_rooms`. |
| `Course Category` | No | `Core Course`, `Optional II`, `Optional III` | Electives (`Optional II`/`III`) only schedule when at least 1 teacher is assigned (`_parse_course_category` accepts both `II`/`III` and `2`/`3`) |
| `Target Sections` | No | `A`, `B`, `A, B`, or blank | Restricts course offering to specific section(s) (e.g. `B` for Section B Only); blank uses all batch sections (or slot-rule inference for optionals) |
| `Periods Per Week` | No | Integer (`2` or `3`) | Theory meetings per week (default `3`); leave blank for Sessional courses |
| `Teacher 1 (Short Code)` | No | Existing Teacher Short Code / Name / ID | 1st theory lecturer or lab instructor (`Teacher 1`), e.g., `IH` |
| `Teacher 2 (Short Code)` | No | Existing Teacher Short Code / Name / ID | 2nd theory lecturer or lab instructor (`Teacher 2`), e.g., `BS` |

##### 3. Classrooms & Labs Format (`Rooms` sheet or `rooms.csv` / `rooms.xlsx`)
Defined in [`ROOM_COLUMNS`](app/bulk_io.py#L199-L234) and imported via [`import_rooms_data`](app/bulk_io.py#L1092-L1149):

| Column Header | Req. | Accepted Values / Format | Description & Example |
|:---|:---:|:---|:---|
| `Room Code *` | **Yes** | Unique uppercase identifier | Room ID used internally and in `allowed_rooms`, e.g., `CSE-101`, `CSE-107`, `CHEM-LAB` |
| `Room Name *` | **Yes** | Display title | Readable name shown in printed routines, e.g., `CSE Room 101`, `Chemistry Lab` |
| `Category` | No | `Theory Classrooms`, `Departmental Labs`, `Non-Departmental Labs` | Auto-derived in UI from `kind` (`_categorize_room`) |
| `Room Kind *` | **Yes** | Valid room kind token (same list as Courses) | Determines which courses can use this room (e.g. `theory`, `cse_lab`, `eee_lab`) |
| `Capacity` | No | Positive integer | Seating count (`70` default for theory classrooms, `35` default for labs) |

> **API Endpoints**: `GET /api/templates/{entity}?format=xlsx|csv`, `GET /api/export/{entity}?format=xlsx|csv&batch=...`, and `POST /api/import/{entity}` (`entity` $\in \{\text{teachers}, \text{courses}, \text{rooms}, \text{all}\}$).

---

### 3.3 Department Class Time Slots & Schedule Customizer (`Time Slots`)

Departmental timings are no longer hard-coded. Implemented across [`routine/timegrid.py`](routine/timegrid.py#L241-L386), [`app/db.py`](app/db.py#L805-L847), and [`app/main.py`](app/main.py#L512-L565), administrators can open **`⏰ Time Slots`** to customize:
- **Day Start Time** (default `08:00 AM`), **Class Duration** (`50` min), **Classes per Day** (`9`, `P1`–`P9`), and **Lab Session Length** (`3` contiguous periods).
- **Institutional Working Days**: Toggle any subset of days (`Sunday`–`Thursday` by default).
- **Named Breaks (Academic Block Cutters)**: Add, edit duration, or remove breaks after specific periods (default: `Snack break` 10 min after `P3`, `Lunch & prayer` 80 min after `P6`). Every break partitions the daily timeline into contiguous teaching blocks that 3-period sessional labs cannot cross (`H6`).
- **Live Daily Timeline Preview & Persistence**: Edits trigger [`POST /api/time-grid/preview`](app/main.py#L545-L552) (`compute_time_grid_details`) to preview total teaching hours, break totals, day end time, and which blocks fit 3-period labs before saving to `app_settings` (`POST /api/time-grid`) or restoring institutional defaults via **Reset to Default** (`POST /api/time-grid/reset`).

---

### 3.4 Classrooms & Laboratories Facility Manager (`Rooms & Labs`)
Managed in **`🏫 Rooms & Labs`** and backed by [`/api/rooms`](app/main.py#L1743-L1812), all physical rooms are automatically classified ([`_categorize_room`](app/main.py#L1732-L1739)) into three clean hierarchies:
1. **Theory Classrooms** (`theory`, `seminar_501`): e.g., `CSE-101`, `CSE-102`, `CSE-105`, `CSE-306`, `CSE-401`, `CSE-402`, `CSE-501`, `CSE-502` (capacity `70`).
2. **Departmental Labs**:
   - *Software Labs* (`cse_lab`): `CSE-103`, `CSE-104`, `CSE-201`, `CSE-202`, `CSE-305` (plus dual-use backup `CSE-306` penalized by `S9` overflow).
   - *Hardware Labs*: `CSE-107` (`hardware_lab_107`) & `CSE-108` (`hardware_lab_108`).
3. **Non-Departmental Labs**: `CHEM-LAB` (`chem_lab`), `HUM-LAB` (`hum_lab`), `PHY-LAB` (`phy_lab`), `ECE-104` (`ece_lab`), `EEE-LAB` (`eee_lab`), `MECHA-LAB` (`mecha_lab`).

---

### 3.5 Faculty Management & Manual Slot Flexibility (`Teachers` — Constraint 1, Flagged `H10`/`S10` & `H12`/`S11`)
- **Dynamic Academic Departments (`🏛️ Departments` & Inline Quick-Add)**: Managed in SQLite [`Department`](app/db.py#L143-L148) and exposed via [`GET/POST/DELETE /api/departments`](app/main.py#L579-L648). Includes all standard engineering & service departments (`CSE`, `CHEM`, `ECE`, `EEE`, `HUM`, `IEM`, `MATH`, `ME`, `PHY`), supports adding new custom departments directly from the **Teachers** toolbar or inline inside the **Add / Edit Teacher** modal (`+ Add Dept`), and protects core `CSE` and in-use departments (`teacher_count > 0`) from accidental deletion. Filter pills and colored department badges update automatically across the UI and generated HTML routine (`routine/report.py`).
- **Teacher Profiles & Daily Ceilings**: Managed in [`Teacher`](app/db.py#L19-L31) with `short_code`, `department`, `status` (`active` or `on_leave`), `no_consecutive_classes` (`False` / `True`), and `max_periods_per_day` (soft threshold used in `S4` and hard weekly upper bound `max_periods_per_day * n_days`).
- **Per-Teacher Consecutive Classes Flag (`ON` vs `OFF`)**:
  - Toggleable directly from the **`Consecutive Classes Flag`** column in the Teachers table (`PATCH /api/teachers/{teacher_id}/consecutive-flag`), via the checkbox in the **Add / Edit Teacher** modal, or in bulk via the **`No Consecutive Classes`** column in Excel/CSV import/export ([`app/bulk_io.py#L114-L120`](app/bulk_io.py#L114-L120)).
  - **Flag `ON` (`🔒 Flag ON · No Consec.`)**: Teacher is prohibited by Hard Constraint `H10` from having ANY consecutive separate classes (whether same course or different courses), and Soft Constraint `S10` (`same_course_consecutive`) is turned OFF for them. Displayed with a `🚫 No Consec.` badge on the Master Routine and `🚫 No Consecutive Classes` on individual faculty cards.
  - **Flag `OFF` (`⚡ Flag OFF · Flexible`)**: Teacher can take consecutive classes of both same and different courses (`H10` not applied), while Soft Constraint `S10` (`-30` bonus) actively encourages scheduling back-to-back Section A & B lectures of the same course whenever possible.
- **Constraint 1 (Manual Slot Unavailability)**:
  - **Daily restrictions**: `day = "daily"` (or `"all"` / `"*"`), e.g. `P1,P2,P3` blocks 08:00–10:30 AM across all working days.
  - **Weekly day-specific restrictions**: e.g. Monday `P1,P2,P3` and Tuesday `P7,P8,P9`.
  - **On-Leave toggle**: Setting `status="on_leave"` expands blocked slots to all `grid.n_slots` slots (`0..44`).
  - Rendered with hatched `"Off"` indicators on both the Teachers Master Routine and individual teacher cards ([`routine/report.py#L557-L563`](routine/report.py#L557-L563)).
- **Teacher Daily Lab & Theory Workload Caps (`H12`, `H13` & `S11`)**:
  - **Hard Constraint H12**: No teacher is assigned more than `max_teacher_labs_per_day = 2` lab sessions on the same day.
  - **Hard Constraint H13**: No teacher is assigned more than `max_teacher_theory_per_day = 3` theory classes on the same day. Together, `H12` and `H13` permit valid mixed days of up to `2` lab sessions + `3` theory classes (total `9` periods) while barring 4+ theory-class or 3+ lab-session overloads.
  - **Soft Constraint S11**: Strongly rewards placing at most `1` lab session per day per teacher whenever mathematically possible (`weight = 120`). Student cohorts remain exempt so multi-lab student days pack legally.

---

### 3.6 Course Room Preferences, Hierarchical Slot + Room Pinning (`Courses` — Constraint 3 / H11)

Two major enhancements give coordinators pinpoint control over classrooms and lab groups:

1. **3-Mode Course Room Assignment (`Room Assignment Preference`)**:
   - Inside the **Add / Edit Course** modal (`Course.allowed_rooms` & `Course.section_allowed_rooms`), coordinators can switch between:
     - **`🏢 Auto (Category)`**: Dynamically schedules across all physical rooms matching the course's `room_kind` (for theory courses, section homerooms in `DEFAULT_HOME_ROOMS` act only as a gentle soft preference `S12`, never causing hard infeasibility if a section's homeroom is busy; departmental software labs use the full pool `CSE-103..306`).
     - **`🎯 Specific Room(s)`**: Restricts all offered sections of the course to chosen room(s) (with **`Select All`**, **`Clear All`**, and **`Show All Rooms`** cross-category toggle)—supporting both multi-room pools (e.g., `CSE-103, CSE-104`) and single shared rooms (e.g., assigning **both Section A and Section B** of Term `2-2` theory courses to **`CSE Room 105`**).
     - **`🔀 Per-Section Room(s)`**: Lets coordinators configure independent room sets per section (`Sec A` vs `Sec B`) via section tabs—supporting both identical (e.g., `Sec A: CSE-105; Sec B: CSE-105`) and distinct (e.g., `Sec A: CSE-105; Sec B: CSE-306`) classroom mappings, persisted in SQLite (`Course.section_allowed_rooms`) and editable in Bulk Excel/CSV (`A:CSE-105; B:CSE-306`).
   - Enforced at highest priority in [`Problem.feasible_rooms`](routine/models.py#L328-L442) and audited by [`tools/verify.py#L49-L91`](tools/verify.py#L49-L91).

2. **Hierarchical Slot Availability & Per-Rule Target Room Pinning (`Manage Course Slot Availability & Fixed Slots`)**:
   - Stored in [`CourseSlotRule`](app/db.py#L108-L120) with `day`, `periods`, `rule_type` (`"allowed"` / `"blocked"`), `section` scope, and optional `room_id`.
   - **Three-Level Scope Targeting**:
     - **Course-Wide**: `All Sections & Groups` (`section = None`).
     - **Section-Specific**: `Section A` or `Section B` — ideal for pinning theory sections to distinct slots and rooms (e.g. `Sec A` Sunday `P1` in `CSE Room 105`; `Sec B` Sunday `P2` in `CSE Room 306`).
     - **Group-Level for 1.5-Credit Labs**: For `sessional` courses (`1.5` cr / `3.0` cr), the Section / Group Scope selector exposes **`Group A1`**, **`Group A2`**, **`Group B1`**, and **`Group B2`**, allowing each group to be pinned to its own block and specific laboratory room (e.g. `CSE1204 Group B1` $\to$ Monday `P7–P9` in `CSE Lab 107`, `CSE1206 Group B2` $\to$ Monday `P7–P9` in `CSE Lab 104`).
   - **Rule Precedence & Automatic Sync Relaxation**:
     - During compilation ([`_apply_course_slot_rules`](app/db_loader.py#L686-L765)), precedence resolves strictly from most specific to broadest: **Group Rule (`A1`/`A2`/`B1`/`B2`) $\to$ Section Rule (`A`/`B`) $\to$ Course-Wide Rule**.
     - In [`_c_sync_group_labs`](routine/scheduler.py#L285-L352), if sibling groups of the same section carry disjoint `allowed_slots` or conflicting `blocked_slots`, `H9` simultaneous-group locking is automatically waived so independent group pins never cause artificial infeasibility.
   - **Paired 0.75-Credit Labs**: Mutually paired courses (e.g. `CHEM1208`, `HUM1108`/`PHY1108`, `CSE3106`/`CSE3120`) automatically intersect `allowed_slots` and union `blocked_slots` ([`app/db_loader.py#L767-L785`](app/db_loader.py#L767-L785)).

---

### 3.7 Dynamic Term Status Control (`ON` vs `OFF`) & Resource Refresh
- Only batches with `Batch.status == "on"` are compiled into solver events by [`load_problem_from_db`](app/db_loader.py#L204-L222).
- **Immediate Resource Refresh on Term Deactivation**: When a term is toggled **`OFF`** via [`PATCH /api/batches/{batch_id}/status`](app/main.py#L1544-L1566), the backend immediately executes `db.query(ScheduledAssignmentModel).filter_by(batch_id=batch_id).delete()` so any rooms, labs, and teacher hours previously occupied by that term are released immediately while preserving syllabus courses and teacher assignments in the catalog for future reactivation.
- **Single-Term Schedule Fresh Fallback**: In the Generate tab ([`renderFreezeBatchSelector`](app/static/app.js#L3816)), when `activeBatches.length == 1`, that single active term defaults to unchecked (`⚡ Schedule Fresh`) rather than freezing against itself.

---

### 3.8 Course Assignment, Section Offering Scope & Batch Scoping (`Assignments` — H8)
- **Section-Scoped Optional / Elective Offerings (`target_sections`)**:
  - Electives (`optional_ii`, `optional_iii`) and special offerings can be restricted strictly to **`Section A Only`**, **`Section B Only`**, or explicitly **`All Sections (A & B)`** via [`Course.target_sections`](app/db.py#L58-L82), compiled via [`Course.active_sections`](routine/models.py#L81-L89).
  - **Multi-Surface Controls**: Editable inside the **Add / Edit Course** modal (`Section Offering Scope`), directly on each **Assignments** card (`Offered To` dropdown via [`PATCH /api/courses/{id}/target-sections`](app/main.py#L1305-L1324)), inside the **Course Slot Availability** modal (`Offered In`), or via Bulk Excel/CSV (`Target Sections`). Restricted courses display `🎯 Sec A Only` / `🎯 Sec B Only` badges in Courses & Assignments and `[Sec A Only]` / `[Sec B Only]` tags in [`_render_term_reference_section`](routine/report.py#L2712-L2868).
  - **Smart Auto-Scoping & Migration Fallback**: When an `optional_ii`/`optional_iii` course leaves `target_sections` unset (`NULL`) and all of its `allowed` [`CourseSlotRule`](app/db.py#L108-L120) entries target strictly one base section, [`infer_sections_from_allowed_rules`](routine/models.py#L143-L168) (used by [`_migrate_schema`](app/db.py#L579-L617), [`update_course_availability`](app/main.py#L1432-L1453), and [`load_problem_from_db`](app/db_loader.py#L182-L444)) automatically scopes that elective to the targeted section and prunes excluded-section assignments (leaving unpaired `0.75`-cr optional labs in disjoint sections as clean `G1/G2` events). Choosing explicit `All Sections` stores `A,B` and overrides rule inference.
- **Theory Co-Teaching**: Assigning `Teacher 1` and `Teacher 2` compiles weekly lectures $k=0,1,\dots$ into:
  - Meeting 1 (`k=0`): `[T1]` individual
  - Meeting 2 (`k=1`): `[T2]` individual
  - Meeting 3 (`k>=2`): `[T1, T2]` joint shared class (`is_shared=True`, displayed `T1/T2`)
- **Lab Co-Teaching**: Every weekly or alternating lab is conducted jointly by `[T1, T2]` (displayed `T1+T2`).
- **H8 Batch-Scoped Theory Limit**: Within any single active batch (`1-1`..`4-2`), a teacher may hold **at most one distinct theory course** across both `Teacher 1` and `Teacher 2` roles (`validate_db_problem`, [`tools/verify.py#L144-L157`](tools/verify.py#L144-L157)). Holding theory courses in *separate* batches is permitted.

---

### 3.9 Master Routine, Concurrent Multi-Group Lab Rendering & Multi-Perspective Views (`Master Routine`)
- Generates synchronized tabs inside [`routine/report.py`](routine/report.py): **Master Routine** (`Teachers`, `Labs & Rooms`, and `Batches & Sections`), **Teachers** filterable individual cards (with hatched `Unavailable / Off Slot` cells and `⚡ Same Course Back-to-Back` badges), and **Termwise Section Sheets**.
- **Concurrent Different-Course Group Lab Stacking**:
  - When different student groups of the same section attend different laboratory courses in separate rooms at the exact same slot (e.g., `B1` in `CSE1204` @ `CSE Lab 107` and `B2` in `CSE1206` @ `CSE Lab 104` on Monday `P7–P9`), [`_section_grid`](routine/report.py#L177-L270) buckets all labs at `(d, p, "lab")` together rather than overwriting by course code, sorting concurrent entries deterministically by `(e["group"], e["code"])` (`A1` before `A2`, `B1` before `B2`).
  - Both the **Section Timetable** and **Batches & Sections Master Routine** render all concurrent lab entries stacked vertically inside the cell with dashed row separators (`.m-cell-lab .m-meta + .m-code`), course codes, 📌 `Fixed` badges, group tags, rooms, and instructor initials.

---

### 3.10 Incremental / Freeze Routine Generation & Diagnostics (`Generate`)
- **Incremental / Freeze Mode**: Selected checked active terms stay 100% locked in `scheduled_assignments` via $x_{e, r^*, s^*} = 1$ while unchecked newly activated terms schedule cleanly around remaining rooms and teacher hours. Active freeze locks are passed directly into `validate_db_problem` upfront inside [`generate_routine`](app/main.py#L1912-L2076).
- **Full Generation Mode**: Rebuilds all active (`ON`) terms from scratch and clears stale `scheduled_assignments` rows belonging to inactive (`OFF`) terms ([`app/main.py#L2047-L2055`](app/main.py#L2047-L2055)).
- **Pre-Validation & Root-Cause Ablation**: Instant error feedback naming exact slot/room/cohort collisions (including co-taught saturated 3-slot bundles and frozen placements via `find_fixed_slot_collisions`) plus post-failure diagnostics (`FREEZE_CONFLICT`, `H10`, `H12`, `Constraint 3`, `Constraint 1`, `H9`).

---

### 3.11 Project & Thesis (`CSE 3200` / `CSE 4000`) & Joint Seminar (`CSE 3230`)
- **`CSE 3200` (3-2, 1.5 cr, 1 block/wk)** and **`CSE 4000` (4-1 1.5 cr 1 block/wk; 4-2 3.0 cr 2 distinct-day blocks/wk)**: Section-wide (`group=None`), zero central instructors (`teacher_ids=[]`), virtual room `NO_ROOM` (`room_kind="no_room"`), exempt from physical room conflicts, teacher lab caps (`H10`, `H12`), and the Rooms Master table.
- **`CSE 3230` (Technical Writing and Seminar, 0.75 cr)**: Compiled as a single batch-wide joint event (`section="A/B"`, occupying all `(section, group)` cohorts simultaneously) scheduled exclusively inside `CSE-501` (`room_kind="seminar_501"`), with room demand accounted inside `theory` capacity validation.

---

## 4. Mathematical Formulation & CP-SAT Implementation Logic

The optimization model is constructed inside [`RoutineScheduler`](routine/scheduler.py#L63-L897) over [`TimeGrid`](routine/timegrid.py#L39-L221) and [`Problem`](routine/models.py#L294-L464).

### 4.1 Configurable Time Grid, Contiguous Blocks & Break Boundaries

Implemented in [`routine/timegrid.py`](routine/timegrid.py#L39-L386) with institutional defaults in [`app/db_loader.py#L40-L78`](app/db_loader.py#L40-L78) (customizable via UI/DB):

- **Days ($D$)**: $d \in \{0, \dots, n_{\text{days}}-1\}$ (default `5`: `Sunday`–`Thursday`).
- **Periods ($P$)**: $p \in \{0, \dots, n_{\text{periods}}-1\}$ (default `9`: `P1`–`P9`, `50` minutes each).
- **Flat Slot Index ($S$)**: $n_{\text{slots}} = n_{\text{days}} \cdot n_{\text{periods}}$ (default `45`, indexed `0..44`):
  $$\text{slot}(d, p) = d \cdot n_{\text{periods}} + p, \qquad d = \lfloor s / n_{\text{periods}} \rfloor, \quad p = s \bmod n_{\text{periods}}$$

Default KUET CSE schedule topology:

| Period | Index ($p$) | Time Window | Block Assignment |
|:---|:---:|:---|:---|
| `P1`, `P2`, `P3` | `0, 1, 2` | `08:00–08:50`, `08:50–09:40`, `09:40–10:30` | **Block 1** `[0, 1, 2]` |
| *Snack Break* | — | `10:30–10:40` (10 min break after `P3`) | *Hard block cut* |
| `P4`, `P5`, `P6` | `3, 4, 5` | `10:40–11:30`, `11:30–12:20`, `12:20–13:10` | **Block 2** `[3, 4, 5]` |
| *Lunch & Prayer* | — | `13:10–14:30` (80 min break after `P6`) | *Hard block cut* |
| `P7`, `P8`, `P9` | `6, 7, 8` | `14:30–15:20`, `15:20–16:10`, `16:10–17:00` | **Block 3** `[6, 7, 8]` |

[`TimeGrid._compute_blocks`](routine/timegrid.py#L69-L87) splits period indices at every configured break. Multi-period sessional labs (`lab_periods = 3`) restrict candidate start slots via [`lab_start_slots`](routine/timegrid.py#L123-L135) solely to unbroken intra-block start positions (`{0, 3, 6} + 9d` by default).

---

### 4.2 Domain Pruning, Decision Variables & $O(1)$ Coverage Indexing

Implemented in [`RoutineScheduler._create_variables`](routine/scheduler.py#L119-L172):

1. **Pruned Variable Creation (`x`, `slot_var`)**:
   For each event $e \in E$:
   - Candidate rooms $R_e$ come from [`Problem.feasible_rooms(e)`](routine/models.py#L328-L442) (respecting `ev.allowed_rooms`, which merges per-section custom rooms into each section event, or falling back dynamically across all matching-kind rooms when unset—never hard-locking theory events solely to homerooms), unioned with any explicit room targets in [`ev.slot_room_rules`](routine/scheduler.py#L146-L162).
   - Candidate starts $S_e$ come from [`Problem.feasible_starts(e)`](routine/models.py#L444-L464), pre-filtered for break cuts, Constraint 1 teacher unavailability, and Constraint 3 course/section/group slot rules.
   - Any `(r, s)` pair whose covered slots include a slot mapped in `ev.slot_room_rules` to a different room is excluded immediately before creating variables ([`routine/scheduler.py#L140-L162`](routine/scheduler.py#L140-L162)):
     $$x_{e, r, s} \in \{0, 1\} \iff \text{event } e \text{ starts in room } r \text{ at flat slot } s$$
2. **Start-Slot Channeling Variable**:
   $$S_e \in \{0, \dots, n_{\text{slots}}-1\}, \qquad S_e = \sum_{(r, s)} s \cdot x_{e, r, s}$$
3. **$O(1)$ Coverage Indexes (`cover` & `cover_room`)**:
   - `self.cover[ev.eid][t]` = all literals $x_{e, r, s}$ with $s \le t < s + \text{length}(e)$
   - `self.cover_room[ev.eid][(rid, t)]` = all literals $x_{e, rid, s}$ occupying room `rid` at slot `t`
4. **Derived Boolean Occupancy Indicators**:
   - `self.cohort_busy[ck][t]` $\in \{0, 1\}$ and `self.teacher_busy[tid][t]` $\in \{0, 1\}$.

---

### 4.3 All Hard Constraints & Pins (`H0`–`H13` & `Freeze`)

Every schedule accepted by the system satisfies **all 14 hard constraints (`H0`–`H13`)** plus optional Freeze pins.

#### H0: Exact Placement (Completeness)
- **Formulation**: $\sum_{(r, s)} x_{e, r, s} = 1, \; \forall e \in E$.
- **Code**: `AddExactlyOne(cells.values())` in [`_create_variables`](routine/scheduler.py#L168); audited in [`tools/verify.py#L30-L33`](tools/verify.py#L30-L33).

#### H1: Student Cohort Non-Overlap (Zero Student Clashes)
- **Cohort Expansion** ([`Problem.cohorts_of`](routine/models.py#L317-L326)): Theory/project courses occupy all groups; joint `CSE 3230` (`"A/B"`) occupies every section & group; standalone bi-weekly `0.75`-cr labs (`"G1/G2"`) occupy both groups of the section; weekly/paired labs occupy only their single subgroup.
- **Formulation**: $b^{\text{coh}}_{c, t} = \sum_{e : c \in \text{cohorts}(e)} \sum_{x \in \text{cover}[e][t]} x \in \{0, 1\}$.
- **Code**: [`_c_cohort_conflicts`](routine/scheduler.py#L180-L202).

#### H2: Teacher Non-Overlap (Zero Faculty Clashes)
- **Formulation**: $b^{\text{tch}}_{T, t} = \sum_{e : T \in \text{teachers}(e)} \sum_{x \in \text{cover}[e][t]} x \in \{0, 1\}$.
- **Code**: [`_c_teacher_conflicts`](routine/scheduler.py#L204-L227).

#### H3: Physical Room Non-Overlap (`NO_ROOM` Excluded)
- **Formulation**: $\sum_{e \in E} \sum_{x \in \text{cover\_room}[e][(r, t)]} x \le 1, \; \forall r \in R \setminus \{\text{NO\_ROOM}, \text{""}\}, \; \forall t$.
- **Code**: [`_c_room_conflicts`](routine/scheduler.py#L229-L239).

#### H4: Same Course-Section Distinct-Day Spread & Symmetry Breaking
- **Formulation**: Within each cohort bundle $G_k = (\text{code}, b, \text{sec}, g)$, at most 1 meeting occurs on any day $d$ ($\le 1$). Strictly interchangeable meetings sharing identical `(teacher_ids, allowed_slots, blocked_slots, slot_room_rules)` break permutation symmetry via $S_{e_0} < S_{e_1} < \dots$; co-taught theory sections (`[T1]`, `[T2]`, `[T1, T2]`) remain free to swap across pinned slots so distinct courses sharing a common co-teacher never create artificial `H2` collisions.
- **Code**: [`_c_theory_spread_and_symmetry`](routine/scheduler.py#L241-L283).

#### H5: Room Matching, Custom / Per-Section Rooms, Flexible Theory Pool & Homeroom Preference
- **Resolution Order** ([`Problem.feasible_rooms`](routine/models.py#L328-L442) & [`_create_variables`](routine/scheduler.py#L119-L172)):
  1. **Project/Thesis (`CSE 3200`, `CSE 4000`, `no_room`)**: Always `[NO_ROOM]`.
  2. **Per-Slot Target Room Pinning (`ev.slot_room_rules`)**: Any slot mapped to a target room restricts valid variables at that slot to that exact room (`tools/verify.py#L49-L54`, `#L270-L276`).
  3. **Course-Specific & Per-Section Custom Rooms (`ev.allowed_rooms` / `Course.section_allowed_rooms`)**: If specific rooms are supplied for the course or for that specific section (e.g., `CSE-105` for both `Sec A` & `Sec B`, OR `A:CSE-105; B:CSE-306`), those exact rooms take top precedence—no hard code restriction forbids two sections from sharing a room or forces them into different rooms.
  4. **Dynamic Theory Fallback & Soft Homeroom Preference (`S12`)**: When **neither** `allowed_rooms` nor `section_allowed_rooms` is specified, non-lab `theory` events allow **all `theory` classrooms dynamically** (prioritizing `DEFAULT_HOME_ROOMS` candidate ordering without ever rejecting alternate free classrooms), while **Soft Constraint `S12` (`homeroom_preference = 10`)** gently rewards keeping unconfigured courses inside their default homeroom whenever available:

     | Section Key | Soft Home Room | Section Key | Soft Home Room |
     |:---|:---:|:---|:---:|
     | `1-1\|A`, `1-2\|A` | `CSE-101` | `3-1\|A`, `3-2\|A` | `CSE-401` |
     | `1-1\|B`, `1-2\|B` | `CSE-102` | `3-1\|B`, `3-2\|B` | `CSE-402` |
     | `2-1\|A`, `2-2\|A` | `CSE-105` | `4-1\|A`, `4-2\|A` | `CSE-501` |
     | `2-1\|B`, `2-2\|B` | `CSE-306` | `4-1\|B`, `4-2\|B` | `CSE-502` |

  5. **Specialized Lab & Seminar Bindings**: `CSE3106`/`CSE2104` $\to$ `CSE-107`, `CSE1204` $\to$ `CSE-108`, `CSE3230` $\to$ `CSE-501`, `EEE1208`/`EEE2118` $\to$ `EEE-LAB`, `ME2170` $\to$ `MECHA-LAB`, `ECE2214`/`ECE2208` $\to$ `ECE-104`, `CHEM1208` $\to$ `CHEM-LAB`, `HUM1108` $\to$ `HUM-LAB`, `PHY1108` $\to$ `PHY-LAB`.
  6. **Software Lab Pool** (`cse_lab`, `year1_cse_lab`, `ai_lab`, `network_lab`): `["CSE-103", "CSE-104", "CSE-201", "CSE-202", "CSE-305", "CSE-306"]` (steered softly away from overflow `CSE-306` via `S9`).

#### H6: Single-Day & Break-Free Contiguous Block Containment
- **Rule**: No event may exit the week, span multiple days, or cross any configured break cut (`TimeGrid.lab_start_slots` [`L123-L135`](routine/timegrid.py#L123-L135)). Audited in [`tools/verify.py#L93-L103`](tools/verify.py#L93-L103).

#### H7: Manual Teacher Slot Flexibility & Leave Status (Constraint 1)
- **Rule**: A teacher cannot teach in any slot in $U(T)$, built from daily/weekly `TeacherUnavailable` records plus `status == "on_leave"` ($U(T) = \{0..n_{\text{slots}}-1\}$) ([`app/db_loader.py#L224-L288`](app/db_loader.py#L224-L288)). Enforced via start pruning and `lit == 0` in [`_c_teacher_conflicts`](routine/scheduler.py#L220-L227).

#### H8: One Theory Course per Batch per Teacher
- **Rule**: Within any single active batch $b$, each teacher may teach at most **1 distinct theory course** across `Teacher 1` & `Teacher 2` assignments ([`validate_db_problem`](app/db_loader.py#L1053-L1068), [`tools/verify.py#L144-L157`](tools/verify.py#L144-L157)).

#### H9: Conditional Lab Group Sync & Paired 0.75-Credit Lab Sync
1. **Conditional Group Lab Sync** ([`_c_sync_group_labs`](routine/scheduler.py#L285-L352)): Locks $S_{e_1} = S_{e_2} = \dots$ when `sync_group_labs=True` **only if**:
   - **Room Supply Sufficiency**: Both `len(feasible_rooms(ev)) >= len(evs)` and `room_supply[kind] >= len(evs)`.
   - **Disjoint Group Teachers**: No teacher is shared across groups in the bundle.
   - **Compatible Group Slot Constraints**: Sibling groups do not hold disjoint fixed `allowed_slots` or mutually conflicting `blocked_slots` (e.g. `Group B1` fixed to Sunday vs `Group B2` fixed to Monday waives hard sync automatically).
2. **Paired 0.75-Credit Sync** ([`_c_sync_paired_labs`](routine/scheduler.py#L354-L363)): Links mutually paired `0.75`-cr events (`G1` $\leftrightarrow$ `G2`) unconditionally to the exact same block start ($S_{e_A} = S_{e_B}$).

#### H10: Per-Teacher Flagged Prohibition of Consecutive Classes (Hard Rule for Flag ON Teachers)
- **Rule & Scope (`teacher.no_consecutive_classes`)**:
  - **Teachers with Flag `ON` (`no_consecutive_classes = True`)**: Must **never** be assigned two separate consecutive classes (`eid1 != eid2`) on adjacent periods on the same day—covering **BOTH same-course (`Sec A` + `Sec B`) AND different-course** sessions (excluding single continuous multi-period lab sessions `eid1 == eid2` and roomless projects `CSE 3200`/`4000`).
  - **Other Teachers with Flag `OFF` (`no_consecutive_classes = False`)**: Completely exempt from `H10`, allowing consecutive classes of both same and different courses while Soft Constraint `S10` guides the solver toward back-to-back same-course sections when possible.
- **Dynamic Adjacent Period Pairs** ([`TimeGrid.adjacent_period_pairs`](routine/timegrid.py#L157-L186)):
  On the default KUET topology, includes within-block transitions plus short breaks `< 30` min (`Snack break` `(2, 3)`):
  $$A_{\text{pairs}} = \{(0,1), (1,2), \underbrace{(2,3)}_{\text{10m Snack}}, (3,4), (4,5), (6,7), (7,8)\}$$
  excluding long `Lunch & prayer` (`>= 30` min, `(5, 6)`) unless `teacher_consecutive_include_lunch=True`.
- **Implementation Logic** ([`_c_teacher_diff_course_consecutive`](routine/scheduler.py#L425-L498)):
  1. **Unified Deduplicated Clique Mutex (`L447-L473`)**: For every flagged teacher $T$ (`no_consecutive_classes = True`), day $d$, and $(p_1, p_2) \in A_{\text{pairs}}$, collects placement literals covering $t_1 = d P + p_1$ or $t_2 = d P + p_2$ deduplicated by variable index (`v.Index()`):
     $$\text{AddAtMostOne}\!\left( L_T(t_1) \cup L_T(t_2) \right)$$
     Because a single continuous 3-period lab variable spanning both $t_1$ and $t_2$ is deduplicated to a single literal, `AddAtMostOne` natively permits one unbroken lab block while strictly forbidding any two separate classes (same or different course, theory+theory, or lab+theory) from touching.
  2. **Implied Block-Capacity Cut (`L475-L498`)**: Within every contiguous block $B$ of length $k \ge 3$ where every internal step is adjacent, caps separate theory classes plus weighted lab starts to at most $\lceil k/2 \rceil = 2$ (e.g., `P1` and `P3`, or 1 lab):
     $$\sum_{s \in B_d} \sum_{x \in \text{th\_lits}(T, s)} x \;+\; \lceil k / 2 \rceil \sum_{x \in \text{lab\_starts}(T, B_d[0])} x \;\le\; \lceil k / 2 \rceil$$

#### H11: Hierarchical Course Slot Availability, Fixed Slots & Target Rooms (Constraint 3)
- **Resolution & Rule Merging** ([`_apply_course_slot_rules`](app/db_loader.py#L686-L765)):
  1. Computes group key (`"A1"`, `"A2"`, `"B1"`, `"B2"`) for group labs (`G1`/`G2` $\to$ `Sec1`/`Sec2`).
  2. `ev.blocked_slots` = union of course-wide, section, and group blocked slots.
  3. `effective_allowed` = intersection cascading **`Group Allowed`** $\to$ **`Section Allowed`** $\to$ **`Course Allowed`**. If a theory course defines $k \le \text{periods\_per\_week}$ allowed slots, each `meeting_index` maps 1-to-1 to a distinct chosen allowed slot so meetings don't collide on one slot.
  4. `ev.slot_room_rules` merges course, section, and group `slot -> room_id` overrides cleanly.
- **Enforcement**: Filtered directly out of variable domains in `Problem.feasible_starts` and `_create_variables`, and verified exhaustively in [`tools/verify.py#L245-L276`](tools/verify.py#L245-L276).

#### H12: Teacher Maximum Daily Lab Session Limit (`max_teacher_labs_per_day = 2`)
- **Formulation**: For any teacher $T$ with $> 2$ weekly non-project labs and each day $d$, $\sum_{e \in L(T), s \in \text{Day}(d)} x_{e, r, s} \le 2$.
- **Scope**: Applies **strictly to teachers**, **never student cohorts**, excluding `CSE 3200`/`4000`, with teacher IDs deduplicated (`dict.fromkeys`). Enforced via [`_c_teacher_max_labs_per_day`](routine/scheduler.py#L534-L539) ([`_enforce_teacher_daily_session_cap`](routine/scheduler.py#L500-L532)), pre-checked via Kuhn bipartite matching + exact DP in [`validate_db_problem`](app/db_loader.py#L1157-L1306), and audited in [`tools/verify.py#L277-L303`](tools/verify.py#L277-L303).

#### H13: Teacher Maximum Daily Theory Class Limit (`max_teacher_theory_per_day = 3`)
- **Formulation**: For any teacher $T$ with $> 3$ weekly non-project theory meetings and each day $d$, $\sum_{e \in \Theta(T), s \in \text{Day}(d)} x_{e, r, s} \le 3$.
- **Scope**: Caps single-day theory lectures at `3` per day while explicitly permitting mixed schedules up to `2` lab sessions + `3` theory classes (`9` total periods/day). Enforced via [`_c_teacher_max_theory_per_day`](routine/scheduler.py#L541-L546), pre-checked via Kuhn bipartite matching + exact DP in [`validate_db_problem`](app/db_loader.py#L1157-L1306), and audited in [`tools/verify.py#L277-L303`](tools/verify.py#L277-L303).

#### Incremental / Freeze Pinning Constraint
- **Formulation**: $x_{e, r^*, s^*} = 1, \; \forall e \in E_{\text{frozen}}$ ([`_c_freeze`](routine/scheduler.py#L365-L385)). Falls back to `("NO_ROOM", s^*)` if mapped, or raises `FREEZE_CONFLICT` (`ValueError`) if subsequent rule edits invalidated $(r^*, s^*)$.

---

### 4.4 Academic & Domain Event Compilation Rules

[`load_problem_from_db`](app/db_loader.py#L182-L444) and [`_build_events`](app/db_loader.py#L447-L785) compile curriculum records uniformly:

| Rule / Course Pattern | Compilation Behavior | Code Location |
|:---|:---|:---|
| **Elective Gating (`optional_ii`, `optional_iii`)** | Omitted unless `teacher1_id`, `teacher2_id`, or `Assignment` rows exist for that elective. | [`app/db_loader.py#L316-L320`](app/db_loader.py#L316-L320) |
| **Section Offering Scope (`allowed_sections`)** | Iterates strictly `course.active_sections(batch)`; optional courses with unset `target_sections` infer single-section restriction from allowed rules, and 0.75-cr partners in disjoint sections stay unpaired (`G1/G2`). | [`app/db_loader.py#L321-L347`](app/db_loader.py#L321-L347) |
| **Theory Co-Teaching (`T1`, `T2`)** | Across `periods_per_week`: $k=0 \to [T_1]$, $k=1 \to [T_2]$, $k \ge 2 \to [T_1, T_2]$ (`is_shared=True`). | [`app/db_loader.py#L540-L580`](app/db_loader.py#L540-L580) |
| **Weekly Labs (`1.5` or `3.0` cr)** | One event per `(section, group, meeting_index)` of length `grid.lab_periods` (`3`), co-taught by `[T1, T2]`. | [`app/db_loader.py#L645-L684`](app/db_loader.py#L645-L684) |
| **Paired Bi-Weekly Labs (`0.75` cr + partner)** | First partner in the same active section creates `group="G1"`, second creates `group="G2"`, cross-linked via `paired_event_id`. | [`app/db_loader.py#L590-L632`](app/db_loader.py#L590-L632) |
| **Standalone Bi-Weekly Labs (`0.75` cr)** | Single `group="G1/G2"` event per active section (`CHEM1208`, `ME2170`, `ECE2214`, `EEE2118`, disjoint optionals) occupying both groups. | [`app/db_loader.py#L633-L644`](app/db_loader.py#L633-L644) |
| **`CSE 3230` (Seminar)** | Single joint batch event `section="A/B"` (or single offered section), `group=None`, `room_kind="seminar_501"` (`CSE-501`). | [`app/db_loader.py#L492-L538`](app/db_loader.py#L492-L538) |
| **`CSE 3200` / `CSE 4000` (Project/Thesis)** | Section-wide `group=None`, `teacher_ids=[]`, `room_kind="no_room"`; 1 block/wk in `3-2` & `4-1`, 2 blocks/wk in `4-2`. | [`app/db_loader.py#L455-L491`](app/db_loader.py#L455-L491) |

---

### 4.5 All Soft Constraints (`S1`–`S12`) & Objective Function

Implemented in [`RoutineScheduler._objective`](routine/scheduler.py#L579-L860) with default weights in [`app/db_loader.py#L80-L95`](app/db_loader.py#L80-L95). Zero-weight terms are skipped completely via [`_wants`](routine/scheduler.py#L571-L577):

$$\min Z = \sum_{k \in \{1..9, 11, 12\}} w_k \cdot \text{Penalty}_k \;-\; w_{10} \cdot \text{SameCourseConsecutive}$$

| ID | Key (`options["weights"]`) | Default Weight | Target | Optimization Intent | Code Lines |
|:---:|:---|:---:|:---|:---|:---|
| **S1** | `cohort_gap` | `8` | Students | Minimizes free idle periods between a cohort's first and last class each day. | [`L583-L590`](routine/scheduler.py#L583-L590) |
| **S2** | `teacher_gap` | `4` | Teachers | Minimizes idle waiting gaps on a teacher's daily schedule. | [`L591-L598`](routine/scheduler.py#L591-L598) |
| **S3** | `last_period` | `2` | Students | Penalizes booking cohorts in the final period (`P9`, `16:10–17:00`). | [`L599-L606`](routine/scheduler.py#L599-L606) |
| **S4** | `teacher_daily_overload` | `6` | Teachers | Penalizes daily teaching periods above `teacher.max_periods_per_day`. | [`L607-L617`](routine/scheduler.py#L607-L617) |
| **S5** | `consecutive_overrun` | `5` | Students | Penalizes > `max_consecutive_periods` (`3`) continuous classes inside a block window. | [`L618-L631`](routine/scheduler.py#L618-L631) |
| **S6** | `room_churn` | `4` | Sections | Penalizes extra distinct theory rooms used by a section beyond 1 room/week. | [`L632-L656`](routine/scheduler.py#L632-L656) |
| **S7** | `theory_slot_priority` | `2` | Theory | Steers lectures to prime mid-morning slots ($P4 > P5 > P6 > P3 > P2 > P1 > P7 > P8 > P9$). | [`L657-L670`](routine/scheduler.py#L657-L670) |
| **S8** | `block_gap` | `10` | Students | Penalizes U-shaped gaps inside Block 1 (`P1&P3` busy, `P2` free) & Block 2 (`P4&P6` busy, `P5` free). | [`L671-L685`](routine/scheduler.py#L671-L685) |
| **S9** | `lab_room_priority` | `2` | Labs | Ranks `CSE-103/104/201/202/305` affinity (`CSE3218`, `42xx`, `41xx`) and penalizes overflow `CSE-306` (`cost 1000`). | [`L686-L732`](routine/scheduler.py#L686-L732) |
| **S10** | `same_course_consecutive` | `-30` (bonus) | Flexible Teachers (`Flag OFF`) | Maximizes back-to-back Section A & B classes of the same course; automatically excluded for `Flag ON` teachers. | [`L733-L795`](routine/scheduler.py#L733-L795) |
| **S11** | `teacher_extra_lab_day` | `120` | Teachers | Strongly favors $\le 1$ lab session/day per teacher (`2`/day permitted only when necessary). | [`L796-L830`](routine/scheduler.py#L796-L830) |
| **S12** | `homeroom_preference` | `10` | Theory (`Auto / Category`) | Gently steers unconfigured (`not allowed_rooms`) theory events toward their default section homeroom when free instead of hard-failing. | [`L831-L847`](routine/scheduler.py#L831-L847) |

---

### 4.6 Three-Stage Warm-Start Solving Pipeline

Implemented in [`solve_routine`](routine/scheduler.py#L903-L988) (default `180s`, `workers=8`):

```
[Phase 1: Feasibility]  ──► [Phase 1b: Lab-Spread & Room Pre-Polish] ──► [Phase 2: Full Optimality]
  w = 0 for all S1-S12        w_S11 = 100, w_S9 = max(1, saved_S9)         All S1-S12 weights active
  budget = max(10s, 0.25B)    Triggered if S11 or S9 active & rem > 15s    budget = max(10s, rem)
  Returns `first`             budget = min(12s, 0.25 * rem); AddHint(first) AddHint(warm_sol) -> best
```

---

### 4.7 Exact Pre-Solve Validator & Root-Cause Ablation Engine

#### 8-Step Mathematical Pre-Solve Validator ([`validate_db_problem`](app/db_loader.py#L980-L1306))
1. **Structural Completeness (`L1005-L1051`)**: Room capacity/kind check, teacher existence, `on_leave` detection, non-empty `feasible_starts`.
2. **H8 Theory-per-Batch Limit (`L1053-L1068`)**: Rejects teachers assigned $> 1$ distinct theory course in the same batch.
3. **Paired 0.75-cr Teacher Disjointness (`L1070-L1086`)**: Rejects paired simultaneous labs sharing a teacher.
4. **H4 Distinct-Day Kuhn Matching (`L1088-L1110`)**: Proves whether weekly meetings can scatter onto distinct days via [`_has_bipartite_matching`](app/db_loader.py#L788-L805).
5. **Direct & Saturated Co-Taught Fixed-Slot Collision Checks (`L1112-L1116` via [`find_fixed_slot_collisions`](routine/models.py#L488-L606))**: Checks single-slot pins, active **freeze placements** (`freeze`), **AND saturated co-taught multi-slot fixed bundles** ($m$ distinct-day meetings across an exact union of $m$ slots), reporting exact `Fixed Slot Room Collision` (`H3`), `H2 Teacher Fixed-Slot Conflict`, and `H1 Student Cohort Fixed-Slot Conflict` messages naming the exact room, day, period, and colliding courses.
6. **Room Supply vs Demand (`L1118-L1141`)**: Checks period-slot utilization per `room_kind` (folding `seminar_501` demand into `theory`, excluding `NO_ROOM`).
7. **Cohort Weekly Load (`L1143-L1155`)**: Audits total cohort periods vs `grid.n_slots`.
8. **H12/H13 Bipartite Checks + Exact H4/H10/H12/H13/Availability Capacity DP (`L1157-L1306`)**: Combines per-day bitmask reachability (`_max_teacher_capacity_under_h4_h10`, [`L808-L977`](app/db_loader.py#L808-L977)) across days via `dp[used_labs]` to compute a provably sound weekly upper bound `exact_cap`.

#### Post-Failure Root-Cause Ablation ([`diagnose_infeasibility`](routine/scheduler.py#L1048-L1269))
Runs [`find_fixed_slot_collisions`](routine/models.py#L488-L606) first across all frozen and saturated fixed bundles, checks `freeze=None`, and then tests `skip_h10+skip_h12+skip_h13` before blaming `H10`, `H12`, or `H13` on per-teacher subproblems, followed by system-wide `skip_h10`, `skip_h12`, `skip_h13`, cleared Constraint 3, cleared Constraint 1, and relaxed `H9` to identify the exact culprit automatically.

---

### 4.8 Independent Zero-Trust Verification Auditor

Implemented in [`tools/verify.py`](tools/verify.py#L26-L305) independently of CP-SAT internals, validating **all 14 constraints (`H0`–`H13`)**:
- `H0` placement completeness (`L30-L33`)
- `H5` `slot_room_rules`, custom `allowed_rooms`, specialized labs, flexible theory/software pools, capacity (`L49-L91`)
- `H6` week bounds, single day, and break-free lab blocks (`L93-L103`)
- `H1`/`H2`/`H3`/`H7` cohort/teacher/room non-overlap and teacher unavailability (`L105-L133`)
- `H4` distinct days (`L135-L142`)
- `H8` one theory course per batch per teacher (`L144-L157`)
- `H9` conditional syncable group labs (`L159-L206`)
- `H10` strict per-teacher `no_consecutive_classes` check verifying Flag ON teachers have zero consecutive separate classes (same or different course) across [`adjacent_period_pairs`](routine/timegrid.py#L157-L186), while allowing consecutive classes for Flag OFF teachers ([`tools/verify.py#L208-L244`](tools/verify.py#L208-L244))
- `H11` course blocked/allowed slot and specific target `slot_room_rules` compliance (`L245-L276`)
- `H12` / `H13` teacher daily lab (`<= 2`) and daily theory (`<= 3`) ceilings ([`tools/verify.py#L277-L303`](tools/verify.py#L277-L303))

---

## 5. Database Schema & REST API Reference

### SQLite ORM Schema (`app/db.py`)

| Table (`Class`) | Purpose | Key Columns & Notable Extensions | Line Ref |
|:---|:---|:---|:---|
| `teachers` ([`Teacher`](app/db.py#L19-L31)) | Faculty profiles | `id`, `full_name`, `short_code`, `department`, `status`, `max_periods_per_day`, **`no_consecutive_classes`** | [`L19-L31`](app/db.py#L19-L31) |
| `rooms` ([`Room`](app/db.py#L34-L40)) | Classrooms & labs | `id`, `name`, `kind`, `capacity` | [`L34-L40`](app/db.py#L34-L40) |
| `batches` ([`Batch`](app/db.py#L43-L55)) | Academic terms (`1-1`..`4-2`) | `id`, `name`, `sections`, `groups`, `section_size`, `group_size`, `status` (`on`/`off`) | [`L43-L55`](app/db.py#L43-L55) |
| `courses` ([`Course`](app/db.py#L58-L82)) | Syllabus courses | `id`, `title`, `batch_id`, `kind`, `room_kind`, `credit`, `category`, **`allowed_rooms`**, **`section_allowed_rooms`**, **`target_sections`**, `paired_course_id`, `teacher1_id`, `teacher2_id` | [`L58-L82`](app/db.py#L58-L82) |
| `assignments` ([`Assignment`](app/db.py#L85-L95)) | Instructor links | `id`, `course_id`, `section`, `group`, `teacher_id` | [`L85-L95`](app/db.py#L85-L95) |
| `teacher_unavailable` ([`TeacherUnavailable`](app/db.py#L98-L105)) | Constraint 1 rules | `id`, `teacher_id`, `day`, `periods` | [`L98-L105`](app/db.py#L98-L105) |
| `course_slot_rules` ([`CourseSlotRule`](app/db.py#L108-L120)) | Constraint 3 rules | `id`, `course_id`, `day`, `periods`, `rule_type`, `section` (`A`/`B`/`A1`/`A2`/`B1`/`B2`), **`room_id`**, `note` | [`L108-L120`](app/db.py#L108-L120) |
| `scheduled_assignments` ([`ScheduledAssignment`](app/db.py#L123-L133)) | Saved / frozen schedule | `id`, `batch_id`, `course_code`, `section`, `group`, `meeting_index`, `room_id`, `start_slot` | [`L123-L133`](app/db.py#L123-L133) |
| `departments` ([`Department`](app/db.py#L143-L148)) | Academic department registry | `code` (PK, e.g. `CSE`, `CHEM`, `IEM`), `name`, `is_core` | [`L143-L148`](app/db.py#L143-L148) |
| `app_settings` ([`AppSetting`](app/db.py#L136-L140)) | Persistent config JSON | `key` (e.g. `"time_grid"`, `"departments_seeded_v1"`), `value` | [`L136-L140`](app/db.py#L136-L140) |

### Core FastAPI Endpoints (`app/main.py`)

- **Time Grid**: `GET /api/time-grid`, `POST /api/time-grid`, `POST /api/time-grid/preview`, `POST /api/time-grid/reset`
- **Departments**: [`GET/POST /api/departments`](app/main.py#L579-L626), [`DELETE /api/departments/{dept_code}`](app/main.py#L630-L648)
- **Teachers & Availability**: `GET/POST /api/teachers`, `PUT/DELETE /api/teachers/{id}`, `PATCH /api/teachers/{id}/status`, `PATCH /api/teachers/{id}/consecutive-flag`, `GET/PUT/DELETE /api/teachers/{id}/availability`, `POST/DELETE /api/teachers/{id}/availability/rule`
- **Courses & Slot/Room Rules**: `GET/POST /api/courses`, `PUT/DELETE /api/courses/{id}`, `PATCH /api/courses/{id}/target-sections`, `POST /api/courses/{id}/assign-teachers`, `GET/PUT/DELETE /api/courses/{id}/availability`, `POST/DELETE /api/courses/{id}/availability/rule`
- **Rooms & Labs**: `GET/POST /api/rooms`, `PUT/DELETE /api/rooms/{id}`
- **Batches & Assignments**: `GET /api/batches`, `PATCH /api/batches/{batch_id}/status`, `GET/POST /api/assignments`, `POST /api/assignments/save-slot`, `DELETE /api/assignments/{id}`
- **Bulk Import / Export**: `GET /api/templates/{entity}`, `GET /api/export/{entity}`, `POST /api/import/{entity}`
- **Solver & Routine Artifacts**: `GET /api/routine/scheduled-batches`, `POST /api/generate-routine`, `GET /api/routine/latest`, `GET /api/routine/download/csv`, `GET /api/routine/download/html`

---

## 6. Visual Walkthrough & Feature Verification

Below are live screenshots captured from the production web application and generated timetables demonstrating all core and newly added capabilities.

---

### Screenshot 1: Home Dashboard & Fresh User Guide
*Opening interface showing the live system snapshot (active terms, department hours, optimization readiness), resource KPIs, and the 5-step onboarding guide.*

![Home Dashboard and Fresh User Guide](screenshots/home_01_above_fold.png)

---

### Screenshot 2: Bulk Data Import & Export Hub
*Unified modal providing pre-formatted Master Workbook (`.xlsx`) and entity templates (`.xlsx`/`.csv`), live data export, and multi-sheet validation.*

![Bulk Import and Export Hub](screenshots/bulk_04_hub_master_workbook.png)

---

### Screenshot 3: Classrooms & Laboratories Management (`Rooms & Labs`)
*Structured table displaying theory lecture halls, departmental software/hardware labs, non-departmental labs, room kinds, and seating capacities.*

![Rooms and Labs Tab](screenshots/bulk_02_rooms_tab.png)

---

### Screenshot 4: Department Class Time Slots & Live Schedule Preview
*Interactive customizer for start time, class duration, periods per day, working days, and break dividers with real-time contiguous lab block verification.*

![Time Slots Customizer and Timeline Preview](screenshots/timeslots_decorated_full.png)

---

### Screenshot 5: Course-Specific Room Assignment (`Specific Room(s)` Selector)
*Course editor allowing selection between default category rooms (`All Category Rooms`) and explicit multi-room pinning (`Specific Room(s)` for both theory classrooms and departmental labs).*

![Specific Rooms Selection in Edit Course](screenshots/room_02_theory_specific_rooms_modal.png)

---

### Screenshot 6: Section-Level Slot & Target Room Pinning (`Courses` Constraint 3)
*Decorated rule builder pinning `Section A` and `Section B` of a theory course to distinct time slots and target rooms inside the Course Availability modal.*

![Section-Level Slot and Room Pinning](screenshots/slot_room_02_rules_with_rooms.png)

---

### Screenshot 7: Group-Level Slot & Room Pinning for 1.5-Credit Labs (`A1`, `A2`, `B1`, `B2`)
*Rule builder scoped to individual laboratory student groups (`Group A1`, `Group A2`, `Group B1`, `Group B2`), pinning each group to its own block and lab room while auto-waiving H9 group sync.*

![Group-Level Lab Slot and Room Pinning](screenshots/group_slot_02_rules_with_groups.png)

---

### Screenshot 8: Incremental / Freeze Generation & Single-Term Fallback
*Generation control panel showing active running terms, Freeze Mode controls, single-term auto-fresh selection (`Schedule Fresh`), and zero-fault verification confirmation.*

![Generate Routine Controls and Success Notification](screenshots/term_off_01_generate_success.png)

---

### Screenshot 9: Concurrent Multi-Group Different-Course Lab Cell Rendering
*Term `1-2` Section B timetable displaying both `CSE1204 (B1)` in `CSE Lab 107` and `CSE1206 (B2)` in `CSE Lab 104` simultaneously in Monday `P7–P9` with clean stacked formatting and `Fixed` badges.*

![Section B Concurrent Lab Cell](screenshots/multilab_01_section_b_cell.png)

---

### Screenshot 10: Batches & Sections Master Routine with Concurrent Multi-Lab Cell
*Complete Batches Master Routine plotting all active student sections, clearly stacking concurrent group lab sessions (`CSE1204 (B1)` above `CSE1206 (B2)`) separated by dashed dividers.*

![Master Batches View with Concurrent Labs](screenshots/multilab_02_master_batches_view.png)

---

### Screenshot 11: Canonical Term Curriculum & Assignments Workspace
*Canonical 8-term curriculum ordering (`1-1` to `4-2`) with dynamic `ON`/`OFF` controls and rapid co-teaching assignments.*

![Academic Curriculum in Strict Order](docs/images/courses_tab_1790927443382.png)

![Assignments Tab for Running Terms](docs/images/assignments_tab_1790927506588.png)

---

### Screenshot 12: Per-Teacher Consecutive Classes Flag Control & Verification
*Interactive `Flag ON` / `Flag OFF` toggles inside the Teachers tab, Master Teachers Routine (`🚫 No Consec.` for Flag ON teachers vs `⚡ Same Course` back-to-back synergy for Flag OFF teachers), and an individual Flag ON teacher routine showing zero consecutive separate sessions across all 5 weekdays.*

![Teachers Consecutive Classes Flag Toggle](screenshots/consec_01_teachers_flag_table.png)

![Master Routine Consecutive Flag vs Same Course Synergy](screenshots/consec_03_master_routine_badges.png)

![Individual Teacher Card Showing Zero Consecutive Classes](screenshots/consec_04_teacher_cards_comparison.png)

---

### Screenshot 13: Labs & Rooms Master Routine & Individual Teacher Filtering
*Facility utilization matrix and individual faculty schedule card with Constraint 1 `Unavailable` markers and Constraint 2 `Same Course` indicators.*

![Labs and Rooms Master Routine](docs/images/labs_rooms_master_routine_1790890918333.png)

![Teacher Individual Routine View](docs/images/teachers_filtered_by_sadi_1790891291265.png)

---

### Screenshot 14: Dynamic Department Registry (`CHEM`, `IEM` & Manage Departments)
*Dynamic department filter dropdown displaying `CHEM` and `IEM` faculty (including Mr. Jahid Hasan Ashik `JHA` and Mr. Kazi Md. Tanvir Anzum `KMTA`), plus the **Manage Academic Departments** modal supporting adding and safely removing departments.*

![IEM Filtered Teachers Table](screenshots/dept_04_teachers_iem_filtered.png)

![Manage Academic Departments Modal](screenshots/dept_03_manage_departments_modal.png)

---

### Screenshot 15: Section-Scoped Optional Offerings (`Sec A Only` / `Sec B Only`) & Term `4-2` Output
*Optional courses display explicit offering scope (`🎯 Sec A Only` / `🎯 Sec B Only`) in Courses & Assignments, auto-default `Section Scope` inside the Slot Availability modal, and generate strictly isolated Section A (`CSE4217`, `CSE4218`, `CSE4239`, `CSE4241`) and Section B (`CSE4223`, `CSE4224`, `CSE4233`, `CSE4247`) timetables with reference legend tags (`[Sec A Only]`, `[Sec B Only]`).*

![Courses Table Optional Section Badges](screenshots/opt_01_courses_badges.png)

![Course Slot Availability Section Scope Modal](screenshots/opt_02_cse4233_slot_modal.png)

![Assignments Card Offered Section Selector](screenshots/opt_03_assignments_scope.png)

![Term 4-2 Section-Isolated Timetable & Legend](screenshots/opt_05_42_routine_tables.png)

---

### Screenshot 16: Flexible Rooms (`Auto` / `Specific` / `Per-Section`), Soft Homeroom Preference & Pinpoint Co-Taught Collision Diagnostics
*3-mode Room Assignment Preference (`Auto (Category)`, `Specific Room(s)`, `Per-Section Room(s)`) with per-section tabs, exact pre-solve detection of overlapping fixed co-taught slots (`HUM2207` vs `MATH2207` at `Wednesday P3` in `CSE Room 105`), and successful incremental `2-2` generation with both Section A and Section B sharing single room `CSE Room 105` alongside frozen `1-2` and `4-2` routines.*

![Pinpoint Co-Taught Fixed Slot Collision Error](screenshots/room_flex_01_exact_collision_error.png)

![Edit Course 3-Mode Per-Section Room Modal](screenshots/room_flex_02_per_section_modal.png)

![Term 2-2 Incremental Optimal Generation With Frozen 1-2 and 4-2](screenshots/room_flex_03_22_incremental_optimal.png)

![Term 2-2 Both Sections Scheduled in CSE Room 105](screenshots/room_flex_04_22_cse105_routine.png)

---

## 7. Operational Scenario: Preserving Running Routines

### Practical Scenario: Advancing 4th Year to Term `4-2`
Suppose terms `1-1`, `2-1`, `2-2`, and `3-2` are actively ongoing. Term `4-1` finishes, and term `4-2` is ready to begin. The department must create a timetable for `4-2` **without moving any classes** of the ongoing batches.

#### Step-by-Step Procedure:
1. **Deactivate Completed Term & Activate New Term (`Courses` tab)**:
   - Click `4-1`'s status badge to toggle it **`⚪ Term: OFF`**. `PATCH /api/batches/4-1/status` immediately removes `4-1`'s stale `scheduled_assignments` rows so all teachers and classrooms used by `4-1` become free immediately, while keeping `4-1` syllabus data preserved.
   - Click `4-2`'s status badge to toggle it **`🟢 Term: ON`**.
2. **Assign Teachers & Specific Rooms (`Assignments` / `Courses` tabs)**:
   - Assign faculty to `4-2` core courses and chosen `optional_ii` / `optional_iii` electives (electives without teachers are automatically skipped).
   - Optionally configure shared **Specific Room(s)**, **Per-Section Room(s)**, or pin external course slots/rooms via **Slots**.
3. **Open `⚡ Generate` Tab**:
   - **Generation Strategy** defaults to **`🔒 Incremental / Freeze Mode (Recommended)`**.
   - Ongoing terms (`1-1`, `2-1`, `2-2`, `3-2`) with existing schedules are automatically **CHECKED** (`🔒 Keep Unchanged`), while `4-2` is **UNCHECKED** (`⚡ Schedule Fresh`).
4. **Click "Schedule Routine"**:
   - Ongoing classes remain locked via $x_{e, r^*, s^*} = 1$; the 3-stage CP-SAT solver schedules `4-2` cleanly into remaining slots and labs with **`0` hard verification faults**.

---

## 8. Constraint Quick-Reference Matrix & Summary

| Code | Constraint Name | Type | Enforcement Mechanism | Primary File & Location |
|:---:|:---|:---:|:---|:---|
| **H0** | Exact Event Placement | Hard | `AddExactlyOne(cells.values())` | [`routine/scheduler.py#L168`](routine/scheduler.py#L168) |
| **H1** | Student Cohort Non-Overlap | Hard | `cbusy == sum(cover)` (`BoolVar <= 1`) | [`routine/scheduler.py#L180-L202`](routine/scheduler.py#L180-L202) |
| **H2** | Teacher Non-Overlap | Hard | `tbusy == sum(cover)` (`BoolVar <= 1`) | [`routine/scheduler.py#L204-L227`](routine/scheduler.py#L204-L227) |
| **H3** | Physical Room Non-Overlap (`NO_ROOM` exempt) | Hard | `AddAtMostOne(cover_room)` | [`routine/scheduler.py#L229-L239`](routine/scheduler.py#L229-L239) |
| **H4** | Course-Section Distinct-Day Spread + Interchangeable Symmetry | Hard | `sum_day <= 1` & `slot_var[a] < slot_var[b]` (same teachers/rules only) | [`routine/scheduler.py#L241-L283`](routine/scheduler.py#L241-L283) |
| **H5** | Room Kind, Custom / Per-Section Rooms, Flexible Theory Pool | Hard | `feasible_rooms` + variable room filtering (no rigid homeroom lock) | [`routine/models.py#L328-L442`](routine/models.py#L328-L442) |
| **H6** | Single-Day & Break-Free Block Containment | Hard | Start pruning (`lab_start_slots`) | [`routine/timegrid.py#L123-L135`](routine/timegrid.py#L123-L135) |
| **H7** | Teacher Slot Flexibility & On-Leave (Constraint 1) | Hard | Start domain pruning + `lit == 0` in `unavailable` | [`routine/scheduler.py#L220-L227`](routine/scheduler.py#L220-L227) |
| **H8** | Max 1 Theory Course per Batch per Teacher | Hard | Admission check (T1 & T2) + verifier | [`app/db_loader.py#L1053-L1068`](app/db_loader.py#L1053-L1068) |
| **H9** | Conditional Group Lab Sync & Paired 0.75-cr Sync | Hard | `slot_var[a] == slot_var[b]` (supply, teacher & group-slot guarded) | [`routine/scheduler.py#L285-L363`](routine/scheduler.py#L285-L363) |
| **H10** | Per-Teacher Flagged No Consecutive (Same & Diff Course) | Hard (Flag ON) | Deduplicated `AddAtMostOne` cliques + block cut (`no_consecutive_classes=True`) | [`routine/scheduler.py#L425-L498`](routine/scheduler.py#L425-L498) |
| **H11** | Hierarchical Group/Sec/Course Slots & Target Rooms (Constraint 3) | Hard | Group $\to$ Sec $\to$ Course cascade + `slot_room_rules` | [`app/db_loader.py#L686-L785`](app/db_loader.py#L686-L785) |
| **H12** | Teacher Max 2 Labs/Day (Not Students) | Hard | `sum(day_lab_starts) <= max_teacher_labs_per_day` | [`routine/scheduler.py#L534-L539`](routine/scheduler.py#L534-L539) |
| **H13** | Teacher Max 3 Theory Classes/Day | Hard | `sum(day_theory_starts) <= max_teacher_theory_per_day` | [`routine/scheduler.py#L541-L546`](routine/scheduler.py#L541-L546) |
| **Pin** | Incremental / Freeze Mode Locks | Hard | `cells[key] == 1` | [`routine/scheduler.py#L365-L385`](routine/scheduler.py#L365-L385) |
| **S1–S12** | Weighted Quality Objective (`S10` Flag OFF; `S12` Soft Homeroom) | Soft | Lazy-built linear terms, `S10` bonuses (`_wants`) & `S12` `homeroom_preference` | [`routine/scheduler.py#L579-L860`](routine/scheduler.py#L579-L860) |

The **KUET CSE Routine Maker** unites exact CP-SAT constraint satisfaction, flexible Excel/CSV onboarding, customizable institutional time grids, granular shared or per-section room and lab-group control, pre-solve collision & dynamic programming feasibility proofs, and zero-trust verification into an end-to-end production departmental scheduling suite.
