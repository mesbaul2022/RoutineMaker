# RoutineMaker — KUET CSE Class Routine Maker: Comprehensive Technical Documentation & Project Reference

**Department of Computer Science and Engineering**  
**Khulna University of Engineering & Technology (KUET)**  
*Automated Academic Timetabling Platform Powered by Google OR-Tools CP-SAT*

**Project Credits**
- **Supervisor**: Waliul Islam Sumon (`Lecturer, KUET` — `waliul@cse.kuet.ac.bd`)
- **Developers**:
  - Md. Safiul Islam (`KUET` — `mdsafiulislam391@gmail.com`)
  - Md. Mesbaul Islam (`KUET` — `mesbaulislam778@gmail.com`)

> **Live Web Application**: Start the FastAPI server via `python run_app.py --port 8000` (using your project `.venv`) and visit [http://127.0.0.1:8000](http://127.0.0.1:8000/) to launch **RoutineMaker**, explore the **Smart Routine Scheduler** dashboard, manage faculty, courses, facilities, and schedules, and export HTML, CSV, and landscape PDF routines.

---

## Table of Contents

1. [Executive Overview & System Architecture](#1-executive-overview--system-architecture)
2. [Project Evolution & Development History (Initial Build to Latest Release)](#2-project-evolution--development-history-initial-build-to-latest-release)
3. [Technology Stack, Repository Structure & Setup](#3-technology-stack-repository-structure--setup)
4. [Execution Modes: Web Platform, CLI Solver & Independent Auditor](#4-execution-modes-web-platform-cli-solver--independent-auditor)
5. [Web Frontend Architecture & Complete User Guide](#5-web-frontend-architecture--complete-user-guide)
   - 5.1 [Welcome Screen (`#welcome-page`) & Global UI Theme](#51-welcome-screen-welcome-page--global-ui-theme)
   - 5.2 [Home Dashboard (`Home`)](#52-home-dashboard-home)
   - 5.3 [Bulk Data Import / Export Hub & Workbook Specifications (`Bulk I/O`)](#53-bulk-data-import--export-hub--workbook-specifications-bulk-io)
   - 5.4 [Department Class Time Slots & Schedule Customizer (`Time Slots`)](#54-department-class-time-slots--schedule-customizer-time-slots)
   - 5.5 [Classrooms & Laboratories Facility Manager (`Rooms & Labs`)](#55-classrooms--laboratories-facility-manager-rooms--labs)
   - 5.6 [Faculty, Academic Departments & Slot Unavailability (`Teachers` — `H7`, `H10`/`S10`, `H12`/`H13`/`S11`)](#56-faculty-academic-departments--slot-unavailability-teachers--h7-h10s10-h12h13s11)
   - 5.7 [Curriculum Catalog, Term Controls, 3-Mode Room Preferences, Section Scope & Slot Pinning (`Courses`)](#57-curriculum-catalog-term-controls-3-mode-room-preferences-section-scope--slot-pinning-courses)
   - 5.8 [Co-Teaching Matrix & Course Assignments (`Assignments` — `H8`)](#58-co-teaching-matrix--course-assignments-assignments--h8)
   - 5.9 [Master Routine, Term Sheets, Fixed-Slot `📌` Indicators & Client-Side PDF/Print Export (`Master Routine`)](#59-master-routine-term-sheets-fixed-slot--indicators--client-side-pdfprint-export-master-routine)
   - 5.10 [Incremental Freeze & Full Routine Generation (`Generate`)](#510-incremental-freeze--full-routine-generation-generate)
6. [Mathematical Formulation & CP-SAT Solver Engine (`routine/`)](#6-mathematical-formulation--cp-sat-solver-engine-routine)
   - 6.1 [Configurable Time Grid, Contiguous Blocks & Break Adjacency](#61-configurable-time-grid-contiguous-blocks--break-adjacency)
   - 6.2 [Academic Event Compilation Rules (`loader.py` & `db_loader.py`)](#62-academic-event-compilation-rules-loaderpy--db_loaderpy)
   - 6.3 [Domain Pruning, Decision Variables & $O(1)$ Coverage Indexes](#63-domain-pruning-decision-variables--o1-coverage-indexes)
   - 6.4 [Hard Constraints & Freeze Pins (`H0`–`H13` & `Freeze`)](#64-hard-constraints--freeze-pins-h0h13--freeze)
   - 6.5 [Soft Constraints & Weighted Objective (`S1`–`S12`)](#65-soft-constraints--weighted-objective-s1s12)
   - 6.6 [Three-Stage Warm-Start Solving Pipeline & Batch Rescheduling](#66-three-stage-warm-start-solving-pipeline--batch-rescheduling)
   - 6.7 [8-Step Pre-Solve Validator, Kuhn Bipartite Proofs & Exact Bitmask DP](#67-8-step-pre-solve-validator-kuhn-bipartite-proofs--exact-bitmask-dp)
   - 6.8 [Post-Failure Root-Cause Ablation Engine (`diagnose_infeasibility`)](#68-post-failure-root-cause-ablation-engine-diagnose_infeasibility)
   - 6.9 [Zero-Trust Independent Verification Auditor (`tools/verify.py`)](#69-zero-trust-independent-verification-auditor-toolsverifypy)
7. [Persistence Layer (`app/db.py`) & Complete REST API Reference (`app/main.py`)](#7-persistence-layer-appdbpy--complete-rest-api-reference-appmainpy)
   - 7.1 [SQLite ORM Schema (All 10 Tables)](#71-sqlite-orm-schema-all-10-tables)
   - 7.2 [Startup Schema Migration & Idempotent Seeding Pipeline](#72-startup-schema-migration--idempotent-seeding-pipeline)
   - 7.3 [Complete FastAPI Endpoint Catalog (50 Endpoints)](#73-complete-fastapi-endpoint-catalog-50-endpoints)
8. [Datasets, Verification Scripts & Simulation Tooling (`data/`, `tools/`)](#8-datasets-verification-scripts--simulation-tooling-data-tools)
   - 8.1 [Datasets & Live Database Metrics](#81-datasets--live-database-metrics)
   - 8.2 [Complete Catalog of All 31 Scripts in `tools/`](#82-complete-catalog-of-all-31-scripts-in-tools)
9. [Operational Playbooks & Constraint Quick-Reference Matrix](#9-operational-playbooks--constraint-quick-reference-matrix)

---

## 1. Executive Overview & System Architecture

<<<<<<< HEAD
**RoutineMaker** (titled **Department Routine Maker** across the departmental dashboard) solves the NP-hard University Timetabling Problem (UTP) for **KUET Department of Computer Science and Engineering** using **Google OR-Tools CP-SAT**. Unlike greedy swap heuristics that fail under tight faculty, laboratory, and room coupling, the platform models all institutional scheduling policies as an exact Constraint Programming and Linear Integer Optimization problem supported by:
=======
The ** Routine Maker** solves the NP-hard departmental University Timetabling Problem (UTP) using **Google OR-Tools CP-SAT**. Rather than relying on heuristic swaps that break when constraints interact tightly, the system encodes all institutional rules as an exact constraint satisfaction and linear optimization program backed by a mathematical pre-solve prover, a post-solve ablation diagnostician, and a full-featured interactive web application.
>>>>>>> aa28e6836a926f35d641b48913711b4dbc86a906

1. **An Exact Pre-Solve Feasibility Prover (`validate_db_problem`)**: Detects direct and saturated co-taught fixed-slot collisions, checks Kuhn bipartite matchings for distinct-day theory spreads and daily caps, and computes exact per-teacher weekly period ceilings under consecutive-class rules via per-day bitmask enumeration and cross-day dynamic programming before CP-SAT is invoked.
2. **A Three-Stage Warm-Start CP-SAT Engine (`RoutineScheduler`)**: Finds an initial feasible assignment, polishes high-impact laboratory dispersion and room affinity (`S11`, `S9`), and optimizes the full 12-term soft objective (`S1`–`S12`) while enforcing all 14 hard constraints (`H0`–`H13`) plus optional Incremental Freeze pins.
3. **A Post-Failure Root-Cause Ablation Engine (`diagnose_infeasibility`)**: Pinpoints exact conflicting frozen terms, saturated fixed-slot bundles, per-teacher daily/consecutive bottlenecks, Constraint 1/3 rule conflicts, or group synchronization deadlocks if a schedule is infeasible.
4. **An Independent Zero-Trust Verifier (`tools/verify.py`)**: Independently audits every scheduled assignment from first principles against `H0`–`H13` prior to saving database placements or publishing reports.
5. **A Full-Stack Web Workspace & Reporting Suite**: Features a dedicated Welcome screen, luminous gradient-themed management tabs, Excel/CSV Bulk I/O workbooks, customizable time grids, hierarchical group/section/course room and slot pinning, multi-perspective Master Routine HTML views, CSV exports, and landscape A3/A4 client-side PDF generation.

### System Architecture Diagram

```mermaid
graph TD
    Welcome["WelcomePage (#welcome-page: RoutineMaker / Start / About Us)"] -->|"enterMainApp()"| UI
    UI["Web Workspace (app/static/index.html, style.css, app.js)"] <-->|"50 REST Endpoints (JSON)"| API["FastAPI Backend (app/main.py)"]
    BulkUI["Bulk I/O Modal & Excel/CSV Templates"] <-->|"Upload / Export"| BulkEngine["Bulk I/O Engine (app/bulk_io.py)"]
    BulkEngine <-->|"Idempotent Upsert / Export"| DB

    subgraph Storage["Persistence Layer"]
        DB[("SQLite: routine.db (app/db.py)")]
        API <-->|"SQLAlchemy 2.0 ORM"| DB
    end

    subgraph ModelingValidation["Dynamic Grid, Event Compilation & Exact Pre-Validation"]
        TG["Configurable TimeGrid (routine/timegrid.py)"]
        DBLoader["Event & Rule Compiler (app/db_loader.py)"]
        CLI["Standalone CLI (run.py + routine/loader.py)"]
        Validator["8-Step Pre-Solve Prover (validate_db_problem + Bitmask DP)"]
        DB --> TG --> DBLoader --> Validator
        CLI --> Validator
    end

    subgraph Optimization["3-Stage CP-SAT Solver & Diagnostics (routine/scheduler.py)"]
        Solver["RoutineScheduler"]
        Phase1["Phase 1: Feasibility (w = 0)"]
        Phase1b["Phase 1b: Lab Spread S11 + Room Priority S9 Polish"]
        Phase2["Phase 2: Full Objective S1-S12 (AddHint)"]
        Diag["Root-Cause Ablation Engine (diagnose_infeasibility)"]
        Validator -->|"0 Errors"| Solver
        Solver --> Phase1 --> Phase1b --> Phase2
        Solver -.->|"INFEASIBLE / UNKNOWN"| Diag
    end

    subgraph VerificationReporting["Zero-Trust Audit & Publishing"]
        Auditor["Independent Verifier H0-H13 (tools/verify.py)"]
        Report["HTML / CSV / PDF Report Engine (routine/report.py)"]
        Phase2 --> Auditor
        Auditor -->|"0 Faults"| Report
        Report --> HTML["Interactive Report (out/routine.html)"]
        Report --> CSV["Flat CSV (out/routine.csv)"]
        HTML -->|"html2pdf.bundle.min.js (Strips .badge-fixed)"| PDF["Landscape A3/A4 PDF"]
    end

    Report --> API
    Diag --> API
```

---

## 2. Project Evolution & Development History (Initial Build to Latest Release)

The repository evolved chronologically across seven major engineering phases, verifiable through its Git history (`de9866d` through `f94856b` and the latest reporting refinements):

### Phase 1: Core CP-SAT Solver & KUET Real Curriculum Foundation (Sept 30 – Oct 2, 2026)
- **Initial Foundation (`de9866d`, `5687a6f`)**: Established the Google OR-Tools CP-SAT solver (`routine/scheduler.py`), JSON data loader (`routine/loader.py`), time-grid partitioner (`routine/timegrid.py`), FastAPI application (`app/main.py`), SQLite persistence (`app/db.py`), and verification harness (`tools/verify.py`), followed immediately by fixes to theory co-teaching scheduling (`Teacher 1` / `Teacher 2` split).
- **Incremental Freeze & Curriculum Ordering (`2a7f4ed`, `e29c57b`)**: Introduced `ScheduledAssignment` persistence, **Incremental / Freeze Mode** (`freeze` pins preserving running terms while scheduling newly activated terms), and strict canonical term ordering (`1-1` through `4-2`).

### Phase 2: Co-Teaching Labs, Multi-Batch Scale & Report Refinement (Oct 8 – Oct 15, 2026)
- **Universal Lab Co-Teaching & 5-Batch Stress Simulation (`8e5f9bf`)**: Enforced `[T1, T2]` joint instructors across weekly and alternating `0.75`-credit labs and validated two full 5-batch stress tests (`220` meetings each) documented in `simulation.md`.
- **Projects, Seminar, Physical Lab Categorization & Report Polishing (`3cc490a` – `ae84e4a`)**:
  - Modeled `CSE 3200` and `CSE 4000` as section-wide, instructor-free supervision blocks using virtual `NO_ROOM` (`room_kind="no_room"`), freeing physical room and teacher slots.
  - Modeled `CSE 3230` (Technical Writing and Seminar) as a batch-wide joint `A/B` session in `CSE-501` (`seminar_501`).
  - Standardized physical rooms (`ROOM_SPECS`), added non-departmental labs (`EEE-LAB`, `MECHA-LAB`, `CHEM-LAB`, `PHY-LAB`, `HUM-LAB`, `ECE-104`), added categorized Master Labs/Rooms views, center-aligned timetable grids, and widened break columns in HTML/print views.

### Phase 3: Constraints 1, 2, 3, Daily Caps, Configurable Grid & Bulk I/O (Nov 16 – Nov 17, 2026)
- **Constraints 1, 2, 3 & `H12` (`d96f9c5`, `756d409`)**:
  - **Constraint 1 (`H7`)**: Per-teacher daily/weekly slot unavailability matrices and full-week `on_leave` blocking.
  - **Constraint 2 (`H10` / `S10`)**: Initial prevention of different-course consecutive classes paired with `S10` back-to-back synergy for same-course sections.
  - **Constraint 3 (`H11`)**: Interactive weekly course slot availability rules (`allowed` vs `blocked`), fixed-slot badges, and categorized room options.
  - **Teacher Daily Lab Cap (`H12`)**: Strict `<= 2` labs/day per teacher paired with `S11` soft spread (`<= 1` lab/day preferred).
- **Configurable Time Grid (`c9a49ab`, `b6c6b11`)**: Replaced hard-coded timings with SQLite-backed `AppSetting` (`"time_grid"`), live timeline preview (`compute_time_grid_details`), and break-aware `TimeGrid` block computation.
- **Bulk Excel/CSV Hub & Rooms Manager (`3494f29`)**: Added `app/bulk_io.py`, styled `.xlsx`/`.csv` templates with embedded `Instructions` sheets, `Overview & Guide`, Master Workbook export/import, and the dedicated `Rooms & Labs` tab.
- **Home Onboarding Dashboard (`5e0b2be`)**: Added the landing `Home` dashboard with live term snapshot, interactive resource KPIs, and 5-step onboarding guide.

### Phase 4: Granular Room Selection, Hierarchical Slot+Room Pinning & Multi-Lab Stacking (Nov 24 – Nov 25, 2026)
- **Course Specific Rooms (`0070952`, `a7e3a7d`)**: Added `Course.allowed_rooms` UI & solver filtering for explicit shared or multi-room pools alongside category defaults.
- **Section & Group Slot+Room Pinning (`71b7c5d`, `d4bf23d`, `f93c8f5`)**: Extended `CourseSlotRule` with `section` (`A`, `B`, `A1`, `A2`, `B1`, `B2`) and target `room_id`, hierarchical `Group -> Section -> Course` precedence (`_apply_course_slot_rules`), and automatic `H9` group-sync relaxation when sibling groups hold incompatible fixed slots.
- **Term-OFF Cleanup & Multi-Group Concurrent Lab Stacking (`2aa8db3`, `b8331d2`)**:
  - Turning a batch `OFF` immediately deletes its `ScheduledAssignment` rows to release teachers/rooms.
  - Updated `_section_grid` and Master Batches rendering (`routine/report.py`) to stack multiple distinct lab courses running concurrently for `A1`/`A2` or `B1`/`B2` in the same slot instead of overwriting cells.

### Phase 5: Flagged Strict `H10`, Dynamic Departments, `H13` Theory Cap & Section-Scoped Electives (Dec 1 – Dec 2, 2026)
- **Per-Teacher Consecutive Flag (`a3b8133`)**: Added `Teacher.no_consecutive_classes`. Flag `ON` enforces strict `H10` prohibiting **any** two consecutive separate classes (both same-course and different-course) and disables `S10`; Flag `OFF` permits consecutive teaching freely while prioritizing same-course `Sec A`/`Sec B` pairs via `S10`. Added per-day bitmask + cross-day DP capacity proof (`_max_teacher_capacity_under_h4_h10`).
- **Dynamic Department Registry (`dba65d9`)**: Added SQLite `departments` table, `/api/departments` endpoints, inline `+ Add Dept` quick-add, `CHEM` rendering fixes, and one-time seeding for `IEM` faculty (`JHA`, `KMTA`).
- **Co-Taught Pin Fix, DB Seed Guards & `H13` Daily Theory Cap (`fc7a580`)**: Fixed permutation/symmetry swaps across pinned co-taught `teacher1`/`teacher2` slots, guarded legacy DB seeds so manual deletions/edits persist across restarts, and added **`H13`** (`max_teacher_theory_per_day = 3`).
- **Optional Section Scope, Per-Section Rooms, Soft Homeroom `S12` & Exact Collision Diagnostics (`10810dc`, `f94856b`)**:
  - Added `Course.target_sections` (`Sec A Only`, `Sec B Only`, `All Sections`) with `infer_sections_from_allowed_rules` auto-scoping for `optional_ii`/`optional_iii`.
  - Added 3rd room mode **`Per-Section Room(s)`** (`Course.section_allowed_rooms`, e.g., `A:CSE-105; B:CSE-306`).
  - Relaxed theory category fallback to allow all `theory` rooms dynamically while adding **`S12` (`homeroom_preference = 10`)** as a gentle soft penalty.
  - Enhanced `find_fixed_slot_collisions` with saturated multi-slot co-taught bundle collision detection and upgraded `diagnose_infeasibility` ablation order (`skip_h10 + skip_h12 + skip_h13` checks before blaming daily/consecutive rules).

### Phase 6: WelcomePage, Modern Gradient Theme, Streamlined Copy & Enlarged Navigation (Dec 5, 2026 — `d1d560b`)
- **Dedicated Welcome Screen (`#welcome-page`)**: Added minimalist full-viewport `RoutineMaker` landing screen with `Start` button and `About Us` cards featuring Supervisor and Developer credits, crisp inline `<svg>` mail icons (no blur-prone `📧`), and direct Gmail web compose links (`https://mail.google.com/mail/?view=cm&fs=1&to=...`).
- **Global Visual Redesign & UI Copy Polish**:
  - Applied luminous multi-stop gradient borders and `Outfit` gradient typography uniformly across the sticky header, navigation pills, Home KPIs, Hero, Snapshot, Setup Steps, Modals, Tables, and Toolbars.
  - Streamlined verbose titles and descriptions across `#tab-home` (`Smart Routine Scheduler`, concise 5-step guide & feature cards) and `#tab-generate` (`Freeze Mode (Recommended)` / `Full Rebuild`).
  - Removed header nav/button emojis and enlarged header nav (`0.92rem`) and `Bulk I/O` (`0.94rem`) typography with responsive breakpoints.

### Phase 7: Latest Reporting Refinement — Clean `📌` Fixed Badges & PDF/Print Strip (`routine/report.py`)
- **Term Web Routine**: Updated `_render_table` (`routine/report.py#L373`) so `.badge-fixed` displays **only `📌`** (removing the word `Fixed` while preserving the hover tooltip `Pre-assigned / Fixed Slot (Constraint 3)`).
- **Downloaded PDF & Print Views**: Updated `downloadElementAsPDF` (`routine/report.py#L2533`) to strip `.badge-fixed` completely from the export DOM clone before `html2pdf.js` rasterization, and added `.badge-fixed` to `@media print` `display: none !important;` (`routine/report.py#L2150`), ensuring zero fixed-slot badges wrap over or clip course codes in landscape PDFs and printed copies.

---

## 3. Technology Stack, Repository Structure & Setup

### Python & Frontend Dependencies (`requirements.txt`)
| Dependency / Asset | Version / Source | Role |
| :--- | :--- | :--- |
| `ortools` | `>=9.8` | Google OR-Tools CP-SAT constraint & integer optimization solver (`routine/scheduler.py`) |
| `fastapi` | `>=0.100.0` | Asynchronous-ready REST API & static file server (`app/main.py`) |
| `uvicorn` | `>=0.23.0` | ASGI server runner (`run_app.py`) |
| `sqlalchemy` | `>=2.0.0` | SQLite ORM models & session management (`app/db.py`) |
| `openpyxl` | `>=3.1.0` | Styled `.xlsx` workbook generation & multi-sheet parsing (`app/bulk_io.py`) |
| `python-multipart` | `>=0.0.9` | FastAPI multipart file upload handling for Bulk I/O imports |
| `html2pdf.bundle.min.js` | Bundled in `app/static/` (`905,956 B`, CDN fallback `0.10.1`) | Client-side landscape A3/A4 PDF rendering inside generated `out/routine.html` |
| **Typography** | Google Fonts CDN | `Inter` (`400–800`), `Outfit` (`700–900`), `Source Serif 4` (`600`), `Source Sans 3` (reports) |

### Repository Layout

```text
f:\routine_maker\
├── run_app.py                      # Web server entrypoint (`uvicorn app.main:app`)
├── run.py                          # Standalone JSON CLI solver & HTML/CSV exporter
├── requirements.txt                # Python package dependencies
├── DOCUMENTATION.md                # This comprehensive technical & user manual
├── RUNNING_IN_ANTIGRAVITY.md       # Quickstart workspace & CLI walkthrough
├── simulation.md                   # Historical 5-batch co-teaching simulation study
├── routine.db                      # Live SQLite database (created/migrated on startup)
│
├── app/                            # FastAPI Web Backend, ORM, Pre-Validator & Bulk I/O
│   ├── __init__.py
│   ├── db.py                       # 10 SQLAlchemy ORM tables, startup migrations, DB helpers
│   ├── db_loader.py                # DB->Problem compiler, TimeGrid config loader, 8-step validator & DP
│   ├── bulk_io.py                  # Excel (.xlsx) & CSV template, export, and upsert import engine
│   ├── main.py                     # 50 REST API endpoints, sync helpers, static mounting & no-cache headers
│   └── static/
│       ├── index.html              # Single-page UI (WelcomePage, 8 Tabs, 7 Modals; v4.1.x assets)
│       ├── style.css               # 4,960-line academic + gradient-border & WelcomePage stylesheet (?v=4.1.7)
│       ├── app.js                  # 4,694-line interactive vanilla JS state, grid & modal controller (?v=4.1.2)
│       └── html2pdf.bundle.min.js  # Local html2pdf.js + jsPDF + html2canvas bundle for routine reports
│
├── routine/                        # Pure Domain & CP-SAT Optimization Engine
│   ├── __init__.py
│   ├── timegrid.py                 # Period, Break, TimeGrid, lab block cuts & break-aware adjacency
│   ├── models.py                   # Dataclasses (Teacher, Room, Batch, Course, Event, Problem) & collision finder
│   ├── loader.py                   # JSON loader, DEFAULT_HOME_ROOMS, event compiler & lightweight validator
│   ├── scheduler.py                # RoutineScheduler (H0-H13, Freeze, S1-S12), 3-stage pipeline & ablation
│   └── report.py                   # HTML report generator (3 master views, teacher cards, terms), CSV & PDF JS
│
├── data/                           # JSON Problem Definitions
│   ├── kuet_cse.json               # Synthetic baseline instance (32 teachers, 17 rooms, 5 batches, 41 courses)
│   └── kuet_cse_real.json          # Full 8-term KUET CSE JSON dataset (55 teachers, 22 rooms, 8 batches, 74 courses)
│
├── tools/                          # 31 Verification, Migration, Data Prep & Playwright Test Scripts
│   └── verify.py                   # Independent zero-trust hard constraint auditor (H0-H13)
│
└── out/                            # Generated Artifacts
    ├── routine.html                # Latest self-contained interactive timetable report
    └── routine.csv                 # Latest flat CSV timetable export
```

### Initial Environment Setup
```powershell
# From project root (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(Note: Chromium via `playwright` is optional and used only when executing UI browser verification suites in `tools/`.)*

---

## 4. Execution Modes: Web Platform, CLI Solver & Independent Auditor

### Mode 1: Interactive Web Application (`run_app.py`)
```powershell
.\.venv\Scripts\python.exe run_app.py --host 127.0.0.1 --port 8000
# Optional dev auto-reload:
.\.venv\Scripts\python.exe run_app.py --port 8000 --reload
```
- Startup automatically invokes `init_db()` (`Base.metadata.create_all` + `_migrate_schema`), creates `out/` and `app/static/` if absent, serves static assets with strict `Cache-Control: no-cache, no-store, must-revalidate` headers (`add_no_cache_headers` at `app/main.py#L2123-L2130`), and exposes the UI at `http://127.0.0.1:8000/`.

### Mode 2: Standalone JSON CLI Solver (`run.py`)
Used for batch solving directly against JSON datasets (`routine/loader.py`):
```powershell
python run.py                                  # Solves data/kuet_cse.json (default)
python run.py --data data/kuet_cse_real.json   # Solves a custom JSON dataset
python run.py --seconds 300                    # Overrides options["solver"]["max_seconds"]
python run.py --check                          # Runs validate(problem) only, does not solve
python run.py --out out                        # Sets output directory for routine.csv & routine.html
python run.py --reschedule 3-1                 # Solves once, then freezes all except batch 3-1 and re-solves
```
- **Exit codes** (`run.py#L24-L105`): `0` (success / valid `--check`), `1` (validation errors or unknown `--reschedule` batch), `2` (solver failed to find a solution).

### Mode 3: Independent CLI Verification (`tools/verify.py`)
```powershell
python tools/verify.py                         # Uses routine.db if present, else data/kuet_cse.json (90s)
python tools/verify.py data/kuet_cse_real.json 120
```
- **Exit codes**: `0` (0 faults), `1` (H0–H13 faults printed up to first 40), `2` (no solution found).

---

## 5. Web Frontend Architecture & Complete User Guide

The single-page application (`app/static/index.html` [2,528 lines], `app/static/style.css` [4,960 lines], `app/static/app.js` [4,694 lines]) serves cache-busted assets (`style.css?v=4.1.7`, `app.js?v=4.1.2`) and initializes via `DOMContentLoaded` (`loadAllData()`, `setupBulkDropzones()`).

### 5.1 Welcome Screen (`#welcome-page`) & Global UI Theme
- **Display Isolation (`index.html#L16-L94`, `style.css#L3629-L3652`)**:
  - `<body class="welcome-active">` displays only `#welcome-page`, hiding `.app-header` and `main.container`.
  - Clicking **`Start`** (`#btn-welcome-start`) invokes `enterMainApp()` (`app.js#L51-L58`), removing `welcome-active`, adding `app-entered` (one-shot `welcomeAppReveal` fade/slide animation, `0.35s`), switching to `home`, and scrolling to top cleanly.
- **Minimalist Landing & Credits (`#welcome-about`)**:
  - Centered **`RoutineMaker`** display heading (`.welcome-title`, `"Outfit"` weight `900`, `clamp(3.35rem, 8.6vw, 6.25rem)`, extra padding + `line-height: 1.06` to prevent gradient text glyph clipping).
  - **`About Us`** grid (`.welcome-about-grid`, collapsing to 1 column below `780px`):
    - **Supervisor**: Waliul Islam Sumon (`Lecturer, KUET`) — `waliul@cse.kuet.ac.bd`
    - **Developer**: Md. Safiul Islam (`KUET`) — `mdsafiulislam391@gmail.com`
    - **Developer**: Md. Mesbaul Islam (`KUET`) — `mesbaulislam778@gmail.com`
  - All three cards render crisp vector `<svg class="welcome-mail-icon">` envelopes inside external Gmail web compose links (`https://mail.google.com/mail/?view=cm&fs=1&to=...`, `target="_blank" rel="noopener noreferrer"`).
  - Backdrop radial glows (`.welcome-glow`) live inside `.welcome-backdrop[aria-hidden="true"]` behind `.welcome-shell` (`z-index: 1`) with zero infinite animations.
- **Sticky Navigation & Luminous Gradient Theme (`style.css#L3947-L4953`)**:
  - `.app-header` pins to top (`backdrop-filter: blur(14px)`) with a 5-stop gradient bottom border (`#3B82F6 -> #6366F1 -> #EC4899 -> #06B6D4 -> #10B981`).
  - **8 Emoji-Free Enlarged Navigation Tabs** (`font-size: 0.92rem`, `Outfit` `800` gradient labels via `.nav-tab-label` with solid `#FFFFFF` override on `.nav-tab.active` and unique gradient border hues per tab): `Home`, `Teachers`, `Courses`, `Rooms & Labs`, `Assignments`, `Master Routine`, `Time Slots`, `Generate`, plus the right-aligned **`Bulk I/O`** header button (`0.94rem`).
  - Emoji elements inside gradient-clipped titles use `.emoji-keep` (`-webkit-text-fill-color: initial !important`) to avoid invisible or washed-out glyph clipping.

### 5.2 Home Dashboard (`Home`)
Implemented in `#tab-home` (`index.html#L145-L423`) and hydrated dynamically by `renderHomeDashboard()` (`app.js#L132-L199`):
- **Hero (`Smart Routine Scheduler`)**: Concise value summary paired with primary action buttons (`⚡ Generate Routine`, `📦 Bulk Import / Export (Excel & CSV)`, `📊 View Master Routine`) and the **Live System Snapshot** gradient card displaying active (`ON`) term pills (`#home-active-terms`), daily schedule window & period topology (`#home-schedule-window`, `#home-schedule-meta`), and **CP-SAT Solver** readiness indicator.
- **4 Clickable KPI Cards (`.home-stats-grid`)**: Live counts linking directly to their respective workspace tabs: Teachers (`#home-stat-teachers`), Curriculum Courses (`#home-stat-courses`), Classrooms & Labs (`#home-stat-rooms`), and Department Time Grid (`#home-stat-slots`).
- **5-Step Quick Setup Guide & Core Capabilities**: Concise cards linking straight to Time Slots, Bulk I/O / Teachers, Assignments, Slot & Room Rules, and Generate / Master Routine, followed by 6 capability cards and a compact Key Terms glossary (`Term ON / OFF`, `Course Credits`, `Short Codes`, `Freeze Mode`).

### 5.3 Bulk Data Import / Export Hub & Workbook Specifications (`Bulk I/O`)
Implemented in `app/bulk_io.py` (1,178 lines) and `#modal-bulk-import` (`index.html#L1904-L2518`, `app.js#L4498-L4694`):
- **4 Tabs**: **`Master Workbook (All-in-One)`**, **`Teachers`**, **`Courses`**, and **`Rooms`**, each offering styled `.xlsx` (with a generated `Instructions (...)` or `Overview & Guide` sheet) & `.csv` blank/sample templates, live database exports, drag-and-drop uploads, and import summary alerts.
- **Upsert / Merge Semantics**: **All Bulk Importers run idempotent Upsert/Merge only**—existing database records not included in an uploaded file are preserved untouched. Header matching uses `_normalize_key` (`app/bulk_io.py#L733-L738`), lowercasing and stripping `[*()/-]`, while Excel sheet lookup skips `"instruction"`/`"guide"` helper sheets automatically.
- **Master Workbook Processing Order**: `import_all_in_one_workbook` processes sheets strictly in dependency sequence **`Rooms` $\to$ `Teachers` $\to$ `Courses`** and triggers `_sync_course_assignments` so uploaded teacher codes immediately populate `assignments`.

#### Bulk Column Specifications (`TEACHER_COLUMNS`, `COURSE_COLUMNS`, `ROOM_COLUMNS`)
1. **Teachers (`Teachers` sheet / `teachers.xlsx` / `teachers.csv`)**:
   - `Full Name *` (matches/slugifies `id` if short code absent), `Short Code *` (primary lookup key, uppercased), `Department` (auto-creates missing department codes in `departments`; defaults `CSE`), `Status` (`Active` / `On Leave`), `Max Periods / Day` (integer `1`–`9` accepted via normalized aliases `max_periods` / `max_load`, defaults `5`), `No Consecutive Classes` (`Yes`/`ON`/`True`/`Strict` $\to$ `True`, `No`/`OFF`/`False` $\to$ `False`; blank preserves existing teacher value on update).
2. **Courses (`Courses` sheet / `courses.xlsx` / `courses.csv`)**:
   - `Course Code *` (uppercased, spaces removed; lookup key), `Course Title *`, `Batch / Term *` (`1-1`..`4-2` or batch name substring), `Course Type *` (`Theory` / `Sessional`), `Credit` (`3.0` theory / `1.5` sessional default, or `2.0` / `0.75`), `Required Room Kind` (normalized via `ROOM_KIND_NORMALIZATION`), `Allowed Specific Rooms` (comma-separated shared IDs e.g. `CSE-105` OR per-section mapping containing `:` or `=` e.g. `A:CSE-105; B:CSE-306`), `Course Category` (`Core Course`, `Optional II`, `Optional III`), `Target Sections` (`A`, `B`, `A, B`, or blank), `Periods Per Week` (integer for theory, blank for sessional), `Teacher 1 (Short Code)` & `Teacher 2 (Short Code)` (resolved by `short_code`, `id`, or `full_name`; duplicate `T2 == T1` stripped).
3. **Rooms (`Rooms` sheet / `rooms.xlsx` / `rooms.csv`)**:
   - `Room Code *` (uppercased lookup key), `Room Name *`, `Category` (informational on export, ignored on import), `Room Kind *` (normalized room kind token), `Capacity` (defaults to `70` for `theory`, `35` otherwise).

### 5.4 Department Class Time Slots & Schedule Customizer (`Time Slots`)
Implemented in `#tab-timeslots` (`index.html#L702-L924`), `app/app.js#L4123-L4470`, and `routine/timegrid.py#L228-L386`:
- **Configurable Fields**:
  - **Day Start Time** (`cfg-day-start`, default `08:00`), **Period Duration** (`cfg-period-duration`, clamped `15`–`180` min, default `50`), **Classes Per Day** (`cfg-periods-per-day`, clamped `4`–`16`, default `9`), and **Lab Block Length** (`cfg-lab-periods`, clamped `1..periods_per_day`, default `3`).
  - **Working Days**: Checkboxes across `Sunday`–`Saturday` (default `Sunday`–`Thursday`).
  - **Named Breaks**: Dynamic list (`after_period` + `duration_minutes` min `5`, default `Snack break` 10m after `P3`, `Lunch & prayer` 80m after `P6`). Breaks occurring after the final period are ignored cleanly (`i < periods_count`).
- **Live Debounced Preview & Reset**: Every input change queries `POST /api/time-grid/preview` (`compute_time_grid_details`) to preview Day Span, Total Teaching Time, Break Total, Contiguous Lab Blocks (`can_fit_lab`), and a slot-by-slot timeline table. Saving writes JSON to SQLite `app_settings` (`key = "time_grid"`) and immediately updates period dropdowns across Teacher and Course modals. **Reset to Default** restores institutional defaults (`DEFAULT_TIME_GRID_CONFIG`).

### 5.5 Classrooms & Laboratories Facility Manager (`Rooms & Labs`)
Managed in `#tab-rooms` (`index.html#L563-L635`), `#modal-room` (`L1431-L1493`), and `/api/rooms`:
- Categorizes every room dynamically (`_categorize_room`) into **Theory Classrooms** (`theory`, `seminar_501`), **Departmental Labs** (`cse_lab`, `hardware_lab_107`, `hardware_lab_108`), and **Non-Departmental Labs** (`chem_lab`, `phy_lab`, `hum_lab`, `ece_lab`, `eee_lab`, `mecha_lab`).
- Default KUET CSE seeded rooms (`ROOM_SPECS` in `app/db.py#L444-L482`, **21 physical rooms**):
  - **Theory Classrooms (`cap=70`)**: `CSE-101`, `CSE-102`, `CSE-105`, `CSE-306`, `CSE-401`, `CSE-402`, `CSE-501`, `CSE-502`.
  - **Departmental Software Labs (`cse_lab`, `cap=35`)**: `CSE-103` (Software Engineering Lab), `CSE-104` (Networking Lab), `CSE-201` (Programming Lab), `CSE-202` (Programming Lab), `CSE-305` (AI Lab). *(Note: `CSE-306` doubles as an overflow `cse_lab` in `Problem.feasible_rooms` at a `1000`-unit `S9` penalty.)*
  - **Departmental Hardware Labs (`cap=35`)**: `CSE-107` (`hardware_lab_107`), `CSE-108` (`hardware_lab_108`).
  - **Non-Departmental Labs (`cap=35`)**: `CHEM-LAB` (`chem_lab`), `HUM-LAB` (`hum_lab`), `PHY-LAB` (`phy_lab`), `ECE-104` (`ece_lab`), `EEE-LAB` (`eee_lab`), `MECHA-LAB` (`mecha_lab`).
  - Switching Category inside the Add/Edit Room modal auto-suggests default kind and standard capacity (`70` theory vs `35` lab).

### 5.6 Faculty, Academic Departments & Slot Unavailability (`Teachers` — `H7`, `H10`/`S10`, `H12`/`H13`/`S11`)
Implemented in `#tab-teachers`, `#modal-teacher`, `#modal-departments`, and `#modal-teacher-availability`:
- **Dynamic Department Registry (`#modal-departments` & Inline `+ Add Dept`)**:
  - Backed by SQLite `departments` (`9` seeded defaults: `CSE`, `CHEM`, `ECE`, `EEE`, `HUM`, `IEM`, `MATH`, `ME`, `PHY`).
  - Custom uppercase department codes (`^[A-Z0-9_-]{2,15}$`) can be added directly from **Manage Departments** or inline inside the Add/Edit Teacher modal; core `CSE` and departments with active faculty (`teacher_count > 0`) are deletion-protected.
- **Faculty Toggles**:
  - **Status Toggle** (`PATCH /api/teachers/{id}/status`): `Active` vs `On Leave` (`on_leave` blocks all weekly slots `0..n_slots-1`).
  - **Consecutive Classes Flag** (`PATCH /api/teachers/{id}/consecutive-flag`):
    - **`Flag ON` (`no_consecutive_classes = True`, badge `🔒 Flag ON · No Consec.`)**: Enforces **Hard Constraint `H10`** forbidding **any** two separate consecutive classes (`eid1 != eid2` — same course OR different courses) on adjacent periods (`< 30m` break transitions included), and disables `S10` for that teacher.
    - **`Flag OFF` (`no_consecutive_classes = False`, badge `⚡ Flag OFF · Flexible`)**: Exempt from `H10`; permits consecutive classes freely while **Soft Constraint `S10`** actively rewards scheduling back-to-back Section A & B lectures of the same course (`weight = 30`).
- **Teacher Slot Availability Modal (`#modal-teacher-availability`)**:
  - Interactive weekly period matrix where clicking single cells, entire Day headers, or Period headers marks slots Blocked vs Free, alongside 4 quick presets (`Morning Blocked P1–P3`, `Afternoon Blocked P7–P9`, `Midday Blocked P4–P6`, `Clear All`) and a Rule Builder (`day` = `"daily"` or weekday, `periods` = `"all"` or `"P1,P2,..."`).

### 5.7 Curriculum Catalog, Term Controls, 3-Mode Room Preferences, Section Scope & Slot Pinning (`Courses`)
Implemented in `#tab-courses`, `#modal-course`, and `#modal-course-availability`:
- **Canonical Ordering & Dynamic Term Toggle (`ON`/`OFF`)**:
  - Terms always display in canonical order (`1-1` through `4-2`), with `4-2` grouped into **Core Courses**, **Optional II**, and **Optional III**.
  - Clicking a term's `ON`/`OFF` badge (`PATCH /api/batches/{batch_id}/status`) activates/deactivates the term; turning a term **`OFF`** immediately deletes its `scheduled_assignments` rows so its rooms and teacher slots are released instantaneously while keeping catalog assignments intact.
- **Section Offering Scope (`target_sections`)**:
  - Courses can target **`All Sections (A & B)`**, **`Section A Only`**, or **`Section B Only`**.
  - Editable in the Course Modal, inline on Assignment cards for restricted/optional courses (`PATCH /api/courses/{id}/target-sections`), inside the Course Availability Modal (`Offered In`), or via Bulk `Target Sections`.
  - **Auto-Scoping**: When an `optional_ii`/`optional_iii` course leaves `target_sections` unset (`NULL`) and all of its `allowed` slot rules point strictly to one section, `infer_sections_from_allowed_rules` automatically scopes the elective to that section and prunes excluded-section `assignments` and `scheduled_assignments`.
- **3-Mode Room Assignment Selector (`#group-course-room-selection`)**:
  1. **`Auto (Category)`**: Uses dynamic category room matching (`theory` courses can flexibly use any theory classroom with soft `S12` homeroom preference; labs use their kind pool).
  2. **`Specific Room(s)`**: Constrains all offered sections of the course to chosen room(s) (`Course.allowed_rooms`), e.g. sharing a single room `CSE-105` across Section A & B, with `Select All`, `Clear All`, and `Show All Rooms` (cross-category override).
  3. **`Per-Section Room(s)`**: Configures independent room sets per section via dynamic tabs (`Course.section_allowed_rooms`), e.g., `Sec A -> CSE-105; Sec B -> CSE-306`.
- **Hierarchical Course Slot Availability & Fixed Slots Modal (`#modal-course-availability`)**:
  - **3-Level Scope (`section`)**: Supports **`ALL` (All Sections & Groups)**, **Section (`A`, `B`)**, and **Lab Group (`A1`, `A2`, `B1`, `B2`)** for sessional courses.
  - Interactive weekly grid toggling cells between **`📌 Fixed`** (`allowed`, `.slot-allowed`), **`🚫 Block`** (`blocked`, `.slot-blocked`), and **`Free`** (`.slot-free`), plus 6 presets (`Sun AM`, `Tue AM`, `Thu AM`, `Morning P1–P6`, `Afternoon P7–P9`, `Clear All`) and a Rule Builder with an optional **`Target Room`** selector (`CourseSlotRule.room_id`).

### 5.8 Co-Teaching Matrix & Course Assignments (`Assignments` — `H8`)
Implemented in `#tab-assignments` (`index.html#L640-L666`, `app.js#L3420-L3804`):
- Displays only courses belonging to **`ON`** batches, filterable by batch, course, search text, and `Show On-Leave Teachers`.
- **`CSE 3200` / `CSE 4000`** render read-only **Individual Faculty Supervision (No Room Needed)** cards (`teacher1_id`/`teacher2_id` remain unset).
- Every other course provides `Teacher 1` and `Teacher 2` selectors (preventing identical `T1 == T2`, warning if selected teacher is `on_leave`), saving via `POST /api/courses/{id}/assign-teachers` which atomically regenerates `assignments` rows across `effective_target_sections x groups` and clears `NO_ROOM` rules on project courses.
- Optional courses (`optional_ii`, `optional_iii`) with no teachers assigned are automatically excluded from event compilation and timetable generation.

### 5.9 Master Routine, Term Sheets, Fixed-Slot `📌` Indicators & Client-Side PDF/Print Export (`Master Routine`)
Implemented in `#tab-master` (`index.html#L671-L697`) and `routine/report.py` (3,170 lines):
- **Primary Report Views (`write_html`)**:
  1. **Master Routine (`#master`, active default)** with 3 subtabs:
     - **Teachers Master Routine**: All active teachers ordered by KUET seniority (`CSE_SENIORITY_ORDER` first, then `DEPT_PRIORITY_ORDER`), showing department badges, `🚫 No Consec.` flag badges, `Off` unavailable hatches, vertical break dividers, and `⚡ Same Course` consecutive badges.
     - **Labs & Rooms Master Routine**: Grouped columns matching `ROOM_HIERARCHY` (`Theory Classrooms`, `Departmental Labs` -> Software/Hardware, `Non-Departmental Labs`, `Other Facilities`), excluding roomless `NO_ROOM` events.
     - **Batches & Sections Master Routine**: Stacked multi-section matrix using `_section_grid` across all active terms (`CURRICULUM_ORDER`).
     - Live table search (`#master-search-input`) filters teachers, rooms, or courses cleanly (preserving original spans via `dataset.origHtml`).
  2. **Teachers (`#teachers`)**: Individual printable/PDF cards with department pills, dropdown, live search, `Prev`/`Next` navigation, weekly load/lab summary badges, `🚫 No Consecutive Classes` vs `⚡ Flexible (Prefer Same Course)` indicator, unavailable hatches, and `⚡ Same Course Back-to-Back` badges.
  3. **Individual Term Tabs (`#b-{batch.id}`)**: Section-by-section weekly tables (`_render_table`), two-column **Courses & Faculty Reference Legend** (`_render_term_reference_section` displaying `[Sec A Only]`/`[Sec B Only]` tags and `Alternate Weeks` lab notes), and a `.routine-download-bar`.
- **Concurrent Multi-Group Different-Course Lab Stacking (`_section_grid`)**:
  - When multiple groups of the same section attend different labs concurrently (e.g., `B1` in `CSE1204` @ `CSE-107` and `B2` in `CSE1206` @ `CSE-104`), `_section_grid` buckets all lab entries at `(d, p)` and sorts deterministically by `(group, code)` (`A1` before `A2`), rendering stacked entries separated by dashed dividers in both Section sheets and Batches Master views.
- **Fixed-Slot Badge (`📌`) Web vs PDF/Print Behavior**:
  - **In Generated HTML Term Routine**: Fixed-slot events (`ev.allowed_slots` / `course.allowed_slots` / `course.section_allowed_slots`) render `<span class='badge-fixed' title='Pre-assigned / Fixed Slot (Constraint 3)' ...>📌</span>` — showing **strictly the `📌` pin** (without the word `Fixed`).
  - **In Client-Side PDF Export (`downloadElementAsPDF`)**: Uses `/static/html2pdf.bundle.min.js` (with CDN `0.10.1` fallback) at `scale: 2`, JPEG `0.98`, `margin: [6,6,6,6]`. Wide master tables export to **A3 landscape** (`1700px` container); term and teacher sheets export to **A4 landscape** (`1050px` container, automatic page breaks between sections). `downloadElementAsPDF` removes `.badge-fixed` alongside toolbars, buttons, and inputs from `clone` (`routine/report.py#L2533`), completely eliminating both `📌` and `Fixed` from exported PDFs so narrow routine columns never wrap or occlude course codes.
  - **In Browser Print (`@media print`)**: `.badge-fixed` is likewise hidden via `display: none !important;` (`routine/report.py#L2150`).
- **CSV Export (`write_csv`)**: Exports 13 columns (`day, start_period, start_time, end_time, periods, batch, section, group, course_code, course_title, kind, room, teachers`), annotating paired alternating labs with ` (0.75cr alt)` and rendering empty `room`/`teachers` for roomless projects.

### 5.10 Incremental Freeze & Full Routine Generation (`Generate`)
Implemented in `#tab-generate` (`index.html#L929-L1068`, `app.js#L3810-L4089`):
- **`Freeze Mode (Recommended)` (`incremental`)**: Checks existing scheduled active terms (`has_routine` & `> 0` classes) to stay `🔒 Keep Unchanged` while unchecked newly enabled terms schedule around them (`renderFreezeBatchSelector`, automatically leaving a lone single active term unchecked for fresh solving).
- **`Full Rebuild` (`full`)**: Rebuilds all currently active (`ON`) terms simultaneously and clears stale `scheduled_assignments` belonging to inactive terms upon success.
- Supports configurable solve time budget (`60s`, `120s`, `180s` default, `300s`), pre-validation error reporting, root-cause infeasibility diagnostics, verification fault badges (`faults.length == 0`), quality counters (`Penalty`, `Solve Time`, `Same-Course Consec`, `Max Teacher Labs/Day`), direct CSV/PDF/HTML buttons, and embedded routine preview iframe.

---

## 6. Mathematical Formulation & CP-SAT Solver Engine (`routine/`)

### 6.1 Configurable Time Grid, Contiguous Blocks & Break Adjacency
Implemented in `routine/timegrid.py` (386 lines):
- Flat slot index maps day $d \in \{0, \dots, n_{\text{days}}-1\}$ and period $p \in \{0, \dots, n_{\text{periods}}-1\}$ via:
  $$s = d \cdot n_{\text{periods}} + p, \qquad d = \lfloor s / n_{\text{periods}} \rfloor, \quad p = s \bmod n_{\text{periods}}$$
- Default KUET CSE configuration (`DEFAULT_TIME_GRID_CONFIG`, `n_days=5`, `n_periods=9`, `n_slots=45`, `lab_periods=3`):

| Periods ($p$) | Time Window | Block Assignment | Contiguous Break Policy |
| :--- | :--- | :--- | :--- |
| `P1`–`P3` (`0, 1, 2`) | `08:00–08:50`, `08:50–09:40`, `09:40–10:30` | **Block 1** `[0, 1, 2]` | Fits 3-period Lab |
| *Snack break* | `10:30–10:40` (`10` min after `P3`) | Hard Lab Block Cut | **Adjacent** (`< 30` min) for `H10` / `S10` |
| `P4`–`P6` (`3, 4, 5`) | `10:40–11:30`, `11:30–12:20`, `12:20–13:10` | **Block 2** `[3, 4, 5]` | Fits 3-period Lab |
| *Lunch & prayer* | `13:10–14:30` (`80` min after `P6`) | Hard Lab Block Cut | **Non-adjacent** (`>= 30` min) unless option enabled |
| `P7`–`P9` (`6, 7, 8`) | `14:30–15:20`, `15:20–16:10`, `16:10–17:00` | **Block 3** `[6, 7, 8]` | Fits 3-period Lab |

- `TimeGrid.lab_start_slots` guarantees no multi-period lab can cross any break boundary or day boundary.
- `TimeGrid.adjacent_period_pairs(include_lunch=False)` returns `(p, p+1)` pairs whenever no break separates `p` and `p+1` **or** the break duration is `< 30` minutes (or `include_lunch=True`).

### 6.2 Academic Event Compilation Rules (`loader.py` & `db_loader.py`)

| Course / Rule Pattern | Compiled `Event` Structure | Details & Special Cases |
| :--- | :--- | :--- |
| **Elective Gating (`optional_ii`, `optional_iii`)** | Compiled only if teachers assigned | Courses lacking `teacher1_id`, `teacher2_id`, or `Assignment` rows are omitted from active problem compilation (`app/db_loader.py#L328-L330`). |
| **Section Offering Scope (`target_sections`)** | Iterates `course.active_sections(batch)` | Restricts events strictly to offered sections (`A`, `B`, or `A, B`); `optional_ii`/`optional_iii` with unset `target_sections` auto-infer single-section scope from `allowed` rules. |
| **Theory Co-Teaching (`T1`, `T2`)** | `periods_per_week` events (`length=1`) | If $T_1 \neq T_2$: meeting $k=0 \to [T_1]$, $k=1 \to [T_2]$, $k \ge 2 \to [T_1, T_2]$ (`is_shared=True`, displayed `T1/T2`). |
| **Weekly Sessional Labs (`1.5` / `3.0` cr)** | `blocks_per_week` per `(section, group)` (`length=grid.lab_periods`) | All co-teachers `[T1, T2]` attend together (`T1+T2`). |
| **Paired Alternating Labs (`0.75` cr + partner)** | Partnered `G1` & `G2` events | First active course creates `group="G1"`, partner creates `group="G2"`, mutually linked via `paired_event_id` (syncing allowed intersection & blocked union). If partner is not active in that same section, compiles standalone `G1/G2`. |
| **Standalone Alternating Labs (`0.75` cr)** | Single `group="G1/G2"` event per section | Occupies both `G1` and `G2` cohorts of the section simultaneously (`CHEM1208`, `ME2170`, `ECE2214`, `EEE2118`, unpaired optionals). |
| **Joint Seminar (`CSE 3230`)** | 1 batch-wide event (`section="A/B"` or lone offered section) | Scheduled jointly for all active cohorts in `CSE-501` (`room_kind="seminar_501"`, fallback instructors `km_azharul_hasan`, `kazi_saeed_alam`). |
| **Project / Thesis (`CSE 3200`, `CSE 4000`)** | `blocks_per_week` per section (`3-2`: 1, `4-1`: 1, `4-2`: 2) | `group=None`, `teacher_ids=[]`, `room_kind="no_room"` (`NO_ROOM`), exempt from room conflicts, teacher caps, and Rooms Master tables. |
| **Hierarchical Slot & Room Precedence (`_apply_course_slot_rules`)** | **Group $\to$ Section $\to$ Course** | Blocked slots = union across levels; Allowed slots = Group intersection with Section/Course (cascading down); `slot_room_rules` merges Course $\to$ Section $\to$ Group (`room_id` most specific wins). |
| **Pinned-Slot Meeting Allocation** | Co-taught vs single-teacher pins | When theory `allowed_slots` count $k \le \text{periods\_per\_week}$: single-teacher courses pin meeting $m$ strictly to `sorted_allowed[m]`; co-taught courses (`cotaught_sections`) keep the full `effective_allowed` set across meetings $0..k-1$ so `[T1]`, `[T2]`, `[T1,T2]` roles can permute freely around shared co-teacher conflicts (`fc7a580`). |

### 6.3 Domain Pruning, Decision Variables & $O(1)$ Coverage Indexes
Implemented inside `RoutineScheduler._create_variables` (`routine/scheduler.py#L119-L172`):
- **Candidate Rooms $R_e$**: `Problem.feasible_rooms(ev)` unioned with any rooms referenced in `ev.slot_room_rules`.
- **Candidate Starts $S_e$**: `Problem.feasible_starts(ev)` (pre-filtered for break cuts, Constraint 1 teacher unavailability, and Constraint 3 course blocked/allowed slots).
- **Per-Slot Target Room Filter**: Before creating any `BoolVar`, candidate pairs $(r, s)$ whose covered interval violates any entry in `ev.slot_room_rules` (`r.id != req_room` and lowercase name mismatch) are pruned statically.
- **Decision Variables & Indexes**:
  - $x_{e, r, s} \in \{0, 1\}$: Event $e$ starts at slot $s$ in room $r$.
  - $S_e = \sum_{(r,s)} s \cdot x_{e,r,s} \in \{0, \dots, n_{\text{slots}}-1\}$: Integer start-slot channeling variable.
  - `self.cover[eid][t]`: List of literals $x_{e,r,s}$ covering slot $t$ ($s \le t < s + \text{length}(e)$).
  - `self.cover_room[eid][(rid, t)]`: Literals covering physical room `rid` at slot $t$.

### 6.4 Hard Constraints & Freeze Pins (`H0`–`H13` & `Freeze`)

| Code | Constraint Name | Formulation & Behavior | Enforcement & Verifier |
| :---: | :--- | :--- | :--- |
| **H0** | **Exact Placement** | $\sum_{(r,s)} x_{e,r,s} = 1, \;\forall e \in E$. | `AddExactlyOne(cells.values())` (`scheduler.py#L154`); `verify.py#L30-L33` |
| **H1** | **Student Cohort Non-Overlap** | $\sum_{e: c \in \text{cohorts}(e)} \sum_{x \in \text{cover}[e][t]} x = b^{\text{coh}}_{c,t} \in \{0,1\}$. Expands `"A/B"` to all cohorts, `group=None` to section groups, `"G1/G2"` to both groups. | `_c_cohort_conflicts` (`scheduler.py#L180-L202`); `verify.py#L118-L120` |
| **H2** | **Teacher Non-Overlap** | $\sum_{e: T \in \text{teachers}(e)} \sum_{x \in \text{cover}[e][t]} x = b^{\text{tch}}_{T,t} \in \{0,1\}$. | `_c_teacher_conflicts` (`scheduler.py#L204-L227`); `verify.py#L121-L126` |
| **H3** | **Physical Room Non-Overlap** | $\sum_e \sum_{x \in \text{cover\_room}[e][(r,t)]} x \le 1, \;\forall r \neq \text{NO\_ROOM}$. | `_c_room_conflicts` (`scheduler.py#L229-L239`); `verify.py#L127-L133` |
| **H4** | **Distinct Days & Symmetry Breaking** | For each bundle `(code, batch, section, group)` with $\ge 2$ meetings, $\le 1$ meeting on any day $d$. Interchangeable meetings sharing identical `(teacher_ids, allowed_slots, blocked_slots, slot_room_rules)` enforce $S_{e_0} < S_{e_1} < \dots$ (permitting co-taught permutations). | `_c_theory_spread_and_symmetry` (`scheduler.py#L241-L283`); `verify.py#L135-L142` |
| **H5** | **Room Eligibility, Custom / Per-Section Pools & Capacity** | Precedence: (1) `CSE3200`/`CSE4000`/`no_room` $\to$ `NO_ROOM`; (2) `ev.allowed_rooms` (`section_allowed_rooms` then course `allowed_rooms`, lenient fallback if capacity tight); (3) Theory without custom rooms $\to$ **all `theory` rooms** (`DEFAULT_HOME_ROOMS` placed first, soft-steered by `S12`); (4) Specialized hardware/seminar/non-dept bindings (`CSE-107`, `CSE-108`, `CSE-501`, `EEE-LAB`, `MECHA-LAB`, `ECE-104`, `CHEM-LAB`, `HUM-LAB`, `PHY-LAB`); (5) Software lab pool (`CSE-103..305`, overflow `CSE-306`). Capacity `r.capacity >= ev.size`. | `Problem.feasible_rooms` (`models.py#L328-L442`); `verify.py#L43-L91` |
| **H6** | **Single-Day & Break-Free Containment** | Events stay within `[0, n_slots)`, never split across midnight, and labs fit inside unbroken blocks (`lab_start_slots`). | `TimeGrid.lab_start_slots` (`timegrid.py#L123-L135`); `verify.py#L93-L103` |
| **H7** | **Teacher Unavailability & On-Leave (Constraint 1)** | $U(T)$ blocked by `TeacherUnavailable` rules or full week (`0..n_slots-1`) when `status=="on_leave"`. | Start pruning + `lit == 0` (`scheduler.py#L220-L227`); `verify.py#L105-L114` |
| **H8** | **Max 1 Theory Course / Batch / Teacher** | Within any single batch, a teacher (`T1` or `T2`) may instruct at most 1 distinct non-lab theory course. | Admission check `validate_db_problem` (`db_loader.py#L1053-L1068`); `verify.py#L144-L157` |
| **H9** | **Conditional Lab Group Sync & Paired 0.75-cr Sync** | When `sync_group_labs=True`, locks sibling group labs ($S_{e_1}=S_{e_2}$) unless room supply `< len(evs)`, a teacher is shared across groups, or sibling group slot rules conflict (`allowed` disjoint or `allowed` vs `blocked` collision). Paired `0.75`-cr events unconditionally enforce $S_{e_A}=S_{e_B}$. | `_c_sync_group_labs` & `_c_sync_paired_labs` (`scheduler.py#L285-L363`); `verify.py#L159-L206` |
| **H10** | **Flagged Strict No Consecutive Classes** | For teachers with **`no_consecutive_classes=True`** (`CSE3200`/`CSE4000` exempt), deduplicated `AddAtMostOne(L_T(t_1) \cup L_T(t_2))` per `(d, (p1, p2))` in `adjacent_period_pairs` + implied block-capacity cut (`sum(th) + ceil(k/2)*sum(lab) <= ceil(k/2)`). Forbids **all** consecutive separate classes (same OR diff course). Flag `OFF` teachers are exempt. | `_c_teacher_diff_course_consecutive` (`scheduler.py#L425-L498`); `verify.py#L208-L243` |
| **H11** | **Hierarchical Slot & Target Room Pinning (Constraint 3)** | Group $\to$ Section $\to$ Course slot availability (`allowed_slots`, `blocked_slots`) and `slot_room_rules` (`(r, s)` invalid unless `r` matches target). | `_create_variables` (`scheduler.py#L138-L147`); `verify.py#L245-L275` |
| **H12** | **Teacher Max Daily Labs (`max_teacher_labs_per_day = 2`)** | $\sum_{e \in L(T), s \in \text{Day}(d)} x_{e,r,s} \le 2$ (`CSE3200`/`4000` exempt; teachers only, students uncapped). | `_c_teacher_max_labs_per_day` (`scheduler.py#L534-L539`); `verify.py#L277-L303` |
| **H13** | **Teacher Max Daily Theory (`max_teacher_theory_per_day = 3`)** | $\sum_{e \in \Theta(T), s \in \text{Day}(d)} x_{e,r,s} \le 3$ (`CSE3200`/`4000` exempt). Allows mixed schedules of up to 2 labs + 3 theory = 9 periods/day. | `_c_teacher_max_theory_per_day` (`scheduler.py#L541-L546`); `verify.py#L277-L303` |
| **Pin** | **Incremental / Freeze Mode** | $x_{e, r^*, s^*} = 1$ (fallback `NO_ROOM`), or raises `ValueError` (`FREEZE_CONFLICT`) if modified rules invalidate $(r^*, s^*)$. | `_c_freeze` (`scheduler.py#L365-L385`) |

#### Soft Default Homeroom Table (`DEFAULT_HOME_ROOMS` — `loader.py#L27-L44` / `db_loader.py#L61-L78`)
Used as soft priority `S12` (when `allowed_rooms` and `section_allowed_rooms` are both empty), never as a hard lock:

| Section Key | Soft Home Room | Section Key | Soft Home Room |
| :--- | :---: | :--- | :---: |
| `1-1\|A`, `1-2\|A` | `CSE-101` | `3-1\|A`, `3-2\|A` | `CSE-401` |
| `1-1\|B`, `1-2\|B` | `CSE-102` | `3-1\|B`, `3-2\|B` | `CSE-402` |
| `2-1\|A`, `2-2\|A` | `CSE-105` | `4-1\|A`, `4-2\|A` | `CSE-501` |
| `2-1\|B`, `2-2\|B` | `CSE-306` | `4-1\|B`, `4-2\|B` | `CSE-502` |

### 6.5 Soft Constraints & Weighted Objective (`S1`–`S12`)
Implemented lazily via `_wants(name)` in `RoutineScheduler._objective` (`routine/scheduler.py#L571-L860`):

$$\min Z = \sum_{k \in \{1..9,\,11,\,12\}} w_k \cdot \text{Penalty}_k \;-\; w_{10} \cdot \text{SameCourseConsecutive}$$

| ID | Config Weight Key | Default | Scope | Formulation / Purpose | Code Ref |
| :---: | :--- | :---: | :--- | :--- | :--- |
| **S1** | `cohort_gap` | `8` | Student Cohorts | Counts empty periods strictly between a cohort's first and last class each day (`_gap_vars`). | `scheduler.py#L583-L589` |
| **S2** | `teacher_gap` | `4` | Teachers | Counts daily idle gaps between a teacher's classes (`_gap_vars`). | `scheduler.py#L591-L597` |
| **S3** | `last_period` | `2` | Student Cohorts | Penalizes booking cohorts in period $P-1$ (`P9`, `16:10–17:00`). | `scheduler.py#L599-L605` |
| **S4** | `teacher_daily_overload` | `6` | Teachers | Linearly penalizes daily periods above `teacher.max_periods_per_day`. | `scheduler.py#L607-L616` |
| **S5** | `consecutive_overrun` | `5` | Student Cohorts | Penalizes exceeding `max_consecutive_periods` (`3`) inside any break-free `block_windows(max_run + 1)`. | `scheduler.py#L618-L630` |
| **S6** | `room_churn` | `4` | Sections (Theory) | Penalizes each distinct theory room used by a `(batch, section)` beyond 1 room/week. | `scheduler.py#L632-L655` |
| **S7** | `theory_slot_priority` | `2` | Theory Lectures | Per-slot preference cost (`P4:0, P5:1, P6:2, P3:4, P2:6, P1:8, P7:14, P8:18, P9:24`) favoring mid-morning slots. | `scheduler.py#L657-L669` |
| **S8** | `block_gap` | `10` | Student Cohorts | Penalizes U-gaps inside Block 1 (`P1 & P3` busy, `P2` idle) and Block 2 (`P4 & P6` busy, `P5` idle). | `scheduler.py#L671-L684` |
| **S9** | `lab_room_priority` | `2` | Software Labs | Assigns overflow `CSE-306` cost `1000`; guides `CSE3218`, `CSE42**`, `CSE41**` to `CSE-103`/`CSE-104` affinity (`0`/`15`/`25` vs backup `80`/`100`/`200`), keeping general labs on `CSE-201`/`202`/`305` (`CSE-103`/`104` cost `35`). | `scheduler.py#L686-L731` |
| **S10** | `same_course_consecutive` | `30` *(Bonus)* | Flag `OFF` Teachers | Maximizes back-to-back Section A & B lectures of the same course (`-weight * count`); omitted when `no_consecutive_classes=True`. | `scheduler.py#L733-L794` |
| **S11** | `teacher_extra_lab_day` | `120` | Teachers | Penalizes assigning `> 1` lab session to the same teacher on a single day (allowing `2`/day under `H12` only when unavoidable). | `scheduler.py#L796-L829` |
| **S12** | `homeroom_preference` | `10` | Unpinned Theory | Penalizes placements outside `DEFAULT_HOME_ROOMS` when neither `allowed_rooms` nor `slot_room_rules` specifies a custom room. | `scheduler.py#L831-L847` |

### 6.6 Three-Stage Warm-Start Solving Pipeline & Batch Rescheduling
Implemented in `solve_routine` (`routine/scheduler.py#L903-L988`, default budget `180s`, `workers=8`):
1. **Phase 1 — Pure Feasibility**: Sets all weights to `0` (`max_seconds = max(10.0, 0.25 * budget)`), enforcing hard constraints + `freeze` to obtain an immediate legal baseline (`first`). Returns immediately if infeasible.
2. **Phase 1b — Lab Spread & Room Priority Polish**: Triggered when (`S11` or `S9` is active) **and** remaining time $> 15\text{s}$. Runs up to `min(12.0, 0.25 * remaining)` seconds warm-started via `AddHint(first.freeze_map())` with `teacher_extra_lab_day=100` and saved `lab_room_priority` to eliminate unnecessary 2-lab days and `CSE-306` overflow before global optimization.
3. **Phase 2 — Full Objective Optimization**: Restores all `S1`–`S12` weights, injects `AddHint(warm_sol.freeze_map())`, and optimizes until convergence or remaining budget exhaustion (`max(10.0, budget - elapsed)`).
- **`reschedule_batch(problem, existing, batch_id)`** (`L991-L1004`): Locks every event where `ev.batch_id != batch_id` via `existing.freeze_map()` and re-solves the target batch cleanly.

### 6.7 8-Step Pre-Solve Validator, Kuhn Bipartite Proofs & Exact Bitmask DP
Implemented in `validate_db_problem` (`app/db_loader.py#L980-L1306`) alongside `find_fixed_slot_collisions` (`routine/models.py#L488-L606`):
1. **Structural & Domain Check**: Verifies non-empty `feasible_rooms`, non-missing teachers (exempting projects), emits deduplicated `on_leave` warnings, and fails on empty `feasible_starts`.
2. **H8 Theory Limit**: Rejects teachers holding $> 1$ distinct theory course in the same batch across `Teacher 1` & `Teacher 2`.
3. **Paired `0.75`-cr Teacher Disjointness**: Rejects paired partner labs sharing any instructor.
4. **H4 Distinct-Day Kuhn Matching (`_has_bipartite_matching`)**: Constructs event-to-day bipartite adjacency lists for multi-meeting courses (`len >= 2`) and proves whether all meetings can land on distinct days.
5. **Direct, Saturated Co-Taught & Frozen Slot Collision Detection (`find_fixed_slot_collisions`)**:
   - Inspects singleton-start pinned/frozen events (`len(starts) == 1`) **AND** saturated multi-meeting bundles ($m \ge 2$ meetings sharing an exact union of $m$ distinct-day start slots with a common instructor or forced room).
   - Emits exact **`Fixed Slot Room Collision` (`H3`)**, **`H2 Teacher Fixed-Slot Conflict`**, and **`H1 Student Cohort Fixed-Slot Conflict`** messages naming the colliding courses, day, period, and room (exempting valid paired `0.75`-cr partners).
6. **Room Utilization Bounds**: Sums period demand vs `supply * n_slots` per `room_kind` (folding `seminar_501` demand into `theory`, excluding `NO_ROOM`), erroring at $> 100\%$ and warning above $85\%$.
7. **Student Cohort Weekly Load**: Errors if cohort load $> n_{\text{slots}}$, warns above $80\%$.
8. **H12/H13 Bipartite Caps + Exact Weekly Capacity DP (`_max_teacher_capacity_under_h4_h10`)**:
   - Verifies weekly total `<= t.max_periods_per_day * grid.n_days`, Kuhn matching for daily labs (`max_teacher_labs_per_day` copies per day, **H12**), and Kuhn matching for daily theory meetings (`max_teacher_theory_per_day` copies per day, **H13**).
   - Runs **Exact Bitmask + Cross-Day DP** for every restricted/flagged/heavy teacher: on each day $d$, enumerates all valid subsets of lab blocks ($\le H_{12}$) and free theory periods (checking adjacent pairs against $H_{10}$ when `no_consecutive_classes=True`, max $H_{13}$, and Kuhn matching against distinct `(code, batch, section, group)` cohorts for $H_4$), then aggregates daily maximums via cross-day DP (`dp[used_labs] = max_total_periods`). Rejects impossible loads immediately before invoking CP-SAT and warns when flagged teachers sit at $100\%$ exact capacity (`>= 22` periods).

### 6.8 Post-Failure Root-Cause Ablation Engine (`diagnose_infeasibility`)
Implemented in `routine/scheduler.py#L1048-L1269`:
1. Re-runs `find_fixed_slot_collisions` across fixed, saturated co-taught, and frozen slots.
2. Probes `_quick_phase1_ok(problem, freeze=None, seconds=8.0)` to isolate **Incremental Freeze conflicts** (`freeze` vs live rule changes).
3. Isolates overloaded, restricted, or `no_consecutive_classes` teachers into individual subproblems (`2.0s` probes toggling `skip_h10`, `skip_h12`, `skip_h13` before diagnosing `H10`, `H12`, `H13`, or combined daily+consecutive bottlenecks).
4. Runs system-wide `8.0s` ablation probes disabling `skip_h10`, `skip_h12`, `skip_h13`, Constraint 3 rules, Constraint 1 rules, and `H9` (`sync_group_labs`) in sequence to surface actionable diagnostics.

### 6.9 Zero-Trust Independent Verification Auditor (`tools/verify.py`)
Implemented independently of CP-SAT in `tools/verify.py#L26-L305`:
- Audits `H0`–`H13` cell-by-cell directly on placed `(room_id, start)` assignments (including `H1` cohort clashes, `H2` teacher overlaps, `H3` room clashes, `H4` distinct days, `H5` custom/category rooms & seating capacity, `H6` break cuts, `H7` unavailability, `H8` theory/batch, `H9` conditional group sync, `H10` strict `no_consecutive_classes` adjacent-pair check, `H11` blocked/allowed & exact `slot_room_rules`, `H12` daily lab cap, and `H13` daily theory cap).

---

## 7. Persistence Layer (`app/db.py`) & Complete REST API Reference (`app/main.py`)

### 7.1 SQLite ORM Schema (All 10 Tables — `routine.db`)

| Table (`ORM Class`) | Columns & Types | Constraints / Notes |
| :--- | :--- | :--- |
| `teachers` (`Teacher`) | `id` (PK), `full_name`, `short_code`, `department` (`"CSE"`), `status` (`"active"`/`"on_leave"`), `max_periods_per_day` (`5`), `no_consecutive_classes` (`False`) | Cascade deletes `assignments` & `unavailable`. |
| `rooms` (`Room`) | `id` (PK), `name`, `kind`, `capacity` | `NO_ROOM` injected dynamically at solver compile time. |
| `batches` (`Batch`) | `id` (PK, `"1-1"`..`"4-2"`), `name`, `sections` (`"A,B"`), `groups` (`"G1,G2"`), `section_size` (`60`), `group_size` (`30`), `status` (`"on"`/`"off"`) | Only `status == "on"` batches compile into solver events. |
| `courses` (`Course`) | `id` (PK), `title`, `batch_id` (FK), `kind` (`"theory"`/`"sessional"`), `room_kind` (`"theory"`), `periods_per_week`, `blocks_per_week`, `credit` (`3.0`), `category` (`core`/`optional_ii`/`optional_iii`), `allowed_rooms`, `section_allowed_rooms` (JSON dict), `target_sections` (CSV `"A"`/`"B"`/`"A,B"`), `paired_course_id` (FK), `teacher1_id` (FK), `teacher2_id` (FK) | Cascade deletes `assignments` & `slot_rules`. |
| `assignments` (`Assignment`) | `id` (PK), `course_id` (FK), `section`, `group` (SQL col `"group"`), `teacher_id` (FK) | Materialized by `_sync_course_assignments` per offered section/group. |
| `teacher_unavailable` (`TeacherUnavailable`) | `id` (PK), `teacher_id` (FK), `day`, `periods` | Constraint 1 daily (`"daily"`) or weekday (`"Sunday"`) blocks. |
| `course_slot_rules` (`CourseSlotRule`) | `id` (PK, indexed `course_id`), `course_id` (FK), `day`, `periods`, `rule_type` (`"allowed"`/`"blocked"`), `section` (`None`/`A`/`B`/`A1`/`A2`/`B1`/`B2`), `room_id`, `note` | Constraint 3 hierarchical section/group slot & optional target room pins. |
| `scheduled_assignments` (`ScheduledAssignment`) | `id` (PK), `batch_id` (indexed), `course_code` (indexed), `section`, `group`, `meeting_index` (`0`), `room_id`, `start_slot` | Stores latest generated placements for Freeze Mode (`UNIQUE(batch_id, course_code, section, "group", meeting_index)` when migrated). |
| `app_settings` (`AppSetting`) | `key` (PK), `value` | Stores `"time_grid"` JSON & one-time seed marker flags. |
| `departments` (`Department`) | `code` (PK), `name`, `is_core` (`False`) | Dynamic academic department registry (`CSE` protected `is_core=True`). |

### 7.2 Startup Schema Migration & Idempotent Seeding Pipeline
On startup, `init_db()` calls `Base.metadata.create_all` then runs `_migrate_schema()` (`app/db.py#L174-L617`):
1. Ensures `app_settings` exists and adds `teachers.no_consecutive_classes` if missing.
2. Backfills `batches.status` and inserts `1-2`, `3-1`, `4-2` if absent (`status="off"`).
3. Inserts `CHEM-LAB` and adds missing `courses` / `course_slot_rules` columns (`credit`, `category`, `paired_course_id`, `teacher1_id`, `teacher2_id`, `allowed_rooms`, `section_allowed_rooms`, `target_sections`, `room_id`), backfilling `teacher1_id`/`teacher2_id` and pairing `HUM1108` $\leftrightarrow$ `PHY1108`.
4. Inserts/updates missing metadata for 39 `1-2`, `3-1`, and `4-2` courses (`Core`, `Optional II`, `Optional III`).
5. Runs **one-time** seeds gated by `app_settings` flags (preventing deleted edits from reappearing): `legacy_chem_12_seed_v1`, `departments_seeded_v1` (plus syncing any custom `teachers.department` codes), `iem_teachers_seeded_v1` (`JHA`, `KMTA`), and `optional_target_sections_v1` (one-time backfill via `infer_sections_from_allowed_rules`).
6. Normalizes `CSE3200`/`CSE4000`/`CSE4000_41` to `room_kind="no_room"` (clearing any instructor links), upserts all 21 `ROOM_SPECS`, removes 8 legacy obsolete room IDs with `scheduled_assignments` remapping, and enforces canonical `courses.room_kind` values across specialized labs and seminar `CSE3230`.

### 7.3 Complete FastAPI Endpoint Catalog (50 Endpoints)

| Domain | Method & Route | Purpose & Side Effects |
| :--- | :--- | :--- |
| **Root / Static** | `GET /` | Serves `app/static/index.html`; `/static` & `/out` mounted with no-cache headers. |
| **Time Grid** | `GET /api/time-grid` | Returns current DB `"time_grid"` config, computed blocks/periods, and `is_default`. |
| | `POST /api/time-grid` | Validates (`duration > 0`, `4 <= periods <= 16`, `days` non-empty) & persists `time_grid`. |
| | `POST /api/time-grid/preview` | Computes preview timeline & lab-fit blocks without writing to DB. |
| | `POST /api/time-grid/reset` | Restores `DEFAULT_TIME_GRID_CONFIG` in `app_settings`. |
| **Departments** | `GET /api/departments` | Auto-syncs teacher departments and returns `DepartmentOut` sorted (`CSE` first). |
| | `POST /api/departments` | Validates `^[A-Z0-9_-]{2,15}$` (`201 Created`) and creates department. |
| | `DELETE /api/departments/{dept_code}` | Deletes non-core department only if `teacher_count == 0`. |
| **Teachers** | `GET /api/teachers` | Filters by `department`, `status`, `no_consecutive`, or `search`. |
| | `POST /api/teachers` | Creates teacher (`201`), auto-slugifies unique `id`, registers department. |
| | `GET /api/teachers/{teacher_id}` | Fetches single `TeacherOut` with unavailability summary. |
| | `PUT /api/teachers/{teacher_id}` | Updates profile, `status`, `max_periods_per_day`, `no_consecutive_classes`. |
| | `PATCH /api/teachers/{teacher_id}/status` | Toggles `"active"` vs `"on_leave"`. |
| | `PATCH /api/teachers/{teacher_id}/consecutive-flag` | Toggles `no_consecutive_classes` (`H10` strict vs `S10` flexible). |
| | `DELETE /api/teachers/{teacher_id}` | Deletes teacher (cascades assignments & unavailability). |
| **Teacher Slots** | `GET /api/teachers/{teacher_id}/availability` | Returns rules, expanded `blocked_slots`, and period count. |
| | `PUT /api/teachers/{teacher_id}/availability` | Atomically replaces all `TeacherUnavailable` rules. |
| | `POST /api/teachers/{teacher_id}/availability/rule` | Appends a single unavailability rule. |
| | `DELETE /api/teachers/{teacher_id}/availability/rule/{rule_id}` | Removes a single unavailability rule. |
| | `DELETE /api/teachers/{teacher_id}/availability` | Clears all unavailability rules for teacher. |
| **Courses** | `GET /api/courses` | Lists courses (optional `batch_id`), sorted by `(BATCH_ORDER, id)`. |
| | `POST /api/courses` | Creates course (`201`), bi-directionally links `paired_course_id`, syncs assignments. |
| | `GET /api/courses/{course_id}` | Returns `CourseOut` with effective `target_sections` & `slot_rule_summary`. |
| | `PUT /api/courses/{course_id}` | Updates course, room preferences (`allowed_rooms` / `section_allowed_rooms`), `target_sections`, syncs assignments, & prunes excluded `scheduled_assignments`. |
| | `PATCH /api/courses/{course_id}/target-sections` | Updates `target_sections`, re-syncs assignments, & prunes excluded `scheduled_assignments`. |
| | `POST /api/courses/{course_id}/assign-teachers` | Sets `teacher1_id`/`teacher2_id` (deduplicated) and re-syncs `assignments`. |
| | `DELETE /api/courses/{course_id}` | Deletes course (cascades assignments & slot rules). |
| **Course Slots** | `GET /api/courses/{course_id}/availability` | Returns `CourseSlotRuleOut` list (with `room_name`), resolved slot sets & summary. |
| | `PUT /api/courses/{course_id}/availability` | Replaces `course_slot_rules` and runs optional auto-scoping (`_maybe_auto_scope_optional_course`). |
| | `POST /api/courses/{course_id}/availability/rule` | Appends `CourseSlotRule` (with optional `section` & `room_id`) and checks auto-scoping. |
| | `DELETE /api/courses/{course_id}/availability/rule/{rule_id}` | Removes single `CourseSlotRule`. |
| | `DELETE /api/courses/{course_id}/availability` | Clears all slot rules for course. |
| **Batches** | `GET /api/batches` | Lists terms in `BATCH_ORDER` (`1-1`..`4-2`) with `has_routine` flags. |
| | `PATCH /api/batches/{batch_id}/status` | Toggles `"on"`/`"off"`; turning **`"off"` deletes all `ScheduledAssignment` rows for `batch_id`**. |
| **Assignments** | `GET /api/assignments` | Lists `AssignmentOut` rows (optional `course_id` / `batch_id`). |
| | `POST /api/assignments` | Idempotently inserts `(course_id, section, group, teacher_id)` (`201`). |
| | `POST /api/assignments/save-slot` | Replaces slot teacher list and syncs `Course.teacher1_id`/`teacher2_id` on theory courses. |
| | `DELETE /api/assignments/{assignment_id}` | Deletes single assignment row. |
| **Rooms** | `GET /api/rooms` | Lists all `RoomOut` records sorted by `(kind, id)` with dynamic category. |
| | `POST /api/rooms` | Creates room (`201`). |
| | `PUT /api/rooms/{room_id}` | Updates room name, kind, capacity. |
| | `DELETE /api/rooms/{room_id}` | Deletes room. |
| **Bulk I/O** | `GET /api/templates/{entity}` | Downloads `.xlsx` (or `.csv`) blank/sample template (`teachers`/`courses`/`rooms`/`all`). |
| | `GET /api/export/{entity}` | Exports live DB rows as `.xlsx` or `.csv` (optional `&batch=` for courses). |
| | `POST /api/import/{entity}` | Multipart `.xlsx`/`.csv` upload performing upsert/merge (`teachers`/`courses`/`rooms`/`all`). |
| **Generation & Reports** | `GET /api/routine/scheduled-batches` | Returns counts in `scheduled_assignments` and currently active (`"on"`) batch IDs. |
| | `POST /api/generate-routine` | Loads DB -> validates (with freeze) -> solves 3 stages -> audits via `verify()` -> saves DB (wiping all old rows if `mode=="full"`) -> renders `out/routine.csv` & `out/routine.html`. |
| | `GET /api/routine/latest` | Returns cached `latest_generation_result` or `"CACHED"` metadata if `out/routine.html` exists. |
| | `GET /api/routine/download/csv` | Downloads `out/routine.csv`. |
| | `GET /api/routine/download/html` | Downloads standalone `out/routine.html`. |

---

## 8. Datasets, Verification Scripts & Simulation Tooling (`data/`, `tools/`)

### 8.1 Datasets & Live Database Metrics

| Dataset / Store | Scope & Schema Highlights | Exact Verified Counts |
| :--- | :--- | :--- |
| **`data/kuet_cse.json`** | Deterministic synthetic baseline (`seed: 2207075` from `tools/make_sample_data.py`), uses `config` key & generic `theory`/`software`/`hardware`/`network` kinds. | **32** teachers, **17** rooms, **5** batches (`1-1`, `2-1`, `3-1`, `4-1`, `4-2`), **41** courses (`25` theory, `16` sessional). |
| **`data/kuet_cse_real.json`** | Full 8-term KUET CSE institutional JSON dataset using newer `grid` key (5 days, 9 periods `08:00–16:30`), `max_periods_per_day=8`, `credits` `3.0`/`2.0`/`1.5`/`0.75`. | **55** teachers (8 depts), **22** rooms, **8** batches (`1-1`..`4-2`), **74** courses (`40` theory, `34` sessional; paired `PHY1108`<->`HUM1108` & `CSE3106`<->`CSE3120`). |
| **`routine.db` (Live Snapshot)** | Production SQLite database with active terms `1-2`, `2-2`, `4-2` (`OFF`: `1-1`, `2-1`, `3-1`, `3-2`, `4-1`), `time_grid` saved in `app_settings`. | **71** active teachers (`9` depts, `2` flagged `no_consecutive_classes=True`), **21** rooms, **98** courses, **344** assignments, **99** `CourseSlotRule`s, **1** `TeacherUnavailable` rule, **120** scheduled assignments. |

### 8.2 Complete Catalog of All 31 Scripts in `tools/`

#### A. Independent Verifiers & Inspection Utilities
- **`tools/verify.py`** (`342` lines): Independent post-solve **H0–H13** verifier (`verify(problem, solution)`) with CLI entry supporting JSON or `routine.db`.
- **`tools/verify_csv.py`** (`92` lines): Reconstructs `Solution` from `out/routine.csv` and runs `tools/verify.py` against all `H0`–`H13` rules.
- **`tools/verify_real_csv.py`** (`29` lines): Verifies `out/real_routine.csv` specifically against `data/kuet_cse_real.json`.
- **`tools/inspect_routine.py`** (`17` lines): Prints batch `1-1` rows from `out/routine.csv` sorted by section, day, and start time.

#### B. Data Generators, One-Time Migrations & Assignment Docs
- **`tools/make_sample_data.py`** (`249` lines): Generates deterministic synthetic `data/kuet_cse.json`.
- **`tools/from_real_routines.py`** (`439` lines): Initial KUET CSE real-routine transcriber with `# VERIFY` markers (`55` teachers, `21` rooms, `5` batches, `47` courses).
- **`tools/migrate_json_to_db.py`** (`225` lines): Initial one-time `routine.db` initializer expecting `51`/`21`/`5`/`47` JSON counts.
- **`tools/make_assignments_readme.py`** (`165` lines): Generates `TEACHER_COURSE_ASSIGNMENTS.md` summaries from `data/kuet_cse_real.json`.
- **`tools/setup_simulation_batches.py`** (`75` lines): Configures `3-1`/`4-2` assignments and `max_periods_per_day = 8` directly in `routine.db` for 5-batch stress simulations.

#### C. Solver & Backend Regression Tests
- **`tools/test_consecutive_flag.py`** (`197` lines): Unit tests `no_consecutive_classes=True` (strict `H10` barring both same- and different-course adjacent classes, `S10` disabled, `25`-slot DP cap) vs `False` (`S10` enabled, `15`-slot `H13` / `45`-slot uncapped DP).
- **`tools/test_daily_teacher_limits.py`** (`186` lines): Tests `H12` (`<=2` labs/day), `H13` (`<=3` theory/day), mixed `2 labs + 3 theory` days (`9` periods), rejection of `4` theory or `3` labs in validator/diagnostics/verifier, co-taught role permutation across pinned slots, and pinpoint `H2` diagnostics without false `H10`/`H12` blames.
- **`tools/test_group_slot_rules.py`** (`87` lines): Tests solver enforcement of group-level pins (`CSE1206` `A1` -> Sun P1–P3 `CSE-103`, `A2` -> Tue P1–P3 `CSE-104`) on `routine.db`.
- **`tools/test_optional_section_scope.py`** (`268` lines): Isolated temp-SQLite tests for `target_sections` (`CSE4233`/`CSE4241`/`CSE4218`/`CSE4224`), `infer_sections_from_allowed_rules`, `[Sec A Only]`/`[Sec B Only]` report legends, `PUT /availability` auto-scoping, `PATCH /target-sections` pruning, Bulk CSV round-trip, and `_migrate_schema` backfill.
- **`tools/test_room_flexibility_and_collisions.py`** (`221` lines): Isolated tests for shared vs `section_allowed_rooms` vs soft `S12` homeroom fallback, saturated fixed co-taught bundle collision detection (`Wednesday P3 HUM2207 vs MATH2207`), and CSV round-trip persistence.
- **`tools/test_section_slot_room.py`** (`179` lines): Live API + solver test for section-level `(slot, room)` pinning (`CSE1203`) with `verify()` confirming `0` faults.
- **`tools/test_specific_rooms.py`** (`128` lines): Live API + solver test for `Course.allowed_rooms` on theory and lab courses.
- **`tools/verify_constraint2_consecutive_classes.py`** (`245` lines): Solves `routine.db`, writes HTML/CSV, verifies consecutive class policies, and captures screenshots.
- **`tools/verify_constraint3_course_slots.py`** (`174` lines): Configures Constraint 3 slot rules (`CHEM1208`, `MATH1207`, `EEE2118`) in `routine.db`, solves, verifies `H0`–`H11`, and outputs HTML/CSV.

#### D. Playwright Browser E2E & Visual Verification Suites
- **`tools/verify_homepage_ui.py`** (`187` lines): End-to-end Playwright suite verifying `#welcome-page` (`RoutineMaker`, `Start`, `About Us` names/affiliations/Gmail compose links, vector `svg.welcome-mail-icon`, no `📧`), responsive viewports (`1440x900`, `1280x720`, `390x844`), `#tab-home` KPI hydration, navigation triggers, and `0` console errors.
- **`tools/verify_constraint1_teacher_flexibility.py`** (`257` lines): Tests Constraint 1 API (`mma_hashem`, `km_azharul_hasan`), generates schedule, asserts `0` H7 violations, and captures verification screenshots.
- **`tools/verify_bulk_io_and_rooms.py`** (`89` lines): Playwright test for Teachers export dropdown, Rooms tab/modal, Bulk I/O tabs, and live `/api/export/all?format=xlsx` round-trip re-import.
- **`tools/verify_rooms_ui.py`** (`11` lines): Inspects `<optgroup>`/`<option>` structure of `#course-room-kind`.
- **`tools/verify_ui_slot_rooms.py`** (`110` lines): Playwright E2E test for Section-level `(slot, room)` rules inside `#modal-course-availability`.
- **`tools/verify_group_slot_rules.py`** (`111` lines): Playwright E2E test for Lab Group (`A1`/`A2`/`B1`) slot/room rules inside `#modal-course-availability`.
- **`tools/test_button_clicks.py`** (`85` lines): Playwright test verifying 3-mode room mode buttons and zero JS errors.
- **`tools/test_timeslots_ui.py`** (`77` lines): Async Playwright test verifying `#tab-timeslots` live preview updates, modal dropdown propagation, and `Reset to Default`.
- **`tools/run_simulation_and_capture.py`** (`178` lines): Runs Scenario 1 & Scenario 2 5-batch stress tests behind `simulation.md` (`220/220` classes placed, `0` hard faults).
- **`tools/capture_constraint3_visuals.py`**, **`tools/capture_room_updates.py`**, **`tools/capture_specific_rooms_ui.py`**, **`tools/capture_term32.py`**: Targeted Playwright capture scripts covering Term tables, Course modals, Assignments, and `CSE3230` (`seminar_501`) views.

*(See also [RUNNING_IN_ANTIGRAVITY.md](RUNNING_IN_ANTIGRAVITY.md) for standalone workspace Python CLI workflows and [simulation.md](simulation.md) for historical 5-batch stress-test benchmarks.)*

---

## 9. Operational Playbooks & Constraint Quick-Reference Matrix

### Playbook: Advancing Terms in Freeze Mode Without Disturbing Running Routines
Suppose terms `1-2` and `2-2` are published and ongoing, while `4-1` finishes and `4-2` begins:
1. **Deactivate Completed Term & Enable New Term (`Courses`)**: Toggle `4-1` to **`OFF`** (`PATCH /api/batches/4-1/status` deletes `4-1` rows from `scheduled_assignments`, immediately freeing all its faculty hours and rooms while preserving syllabus entries) and toggle `4-2` to **`ON`**.
2. **Assign Faculty, Rooms & Offering Scope (`Assignments` / `Courses`)**:
   - Assign instructors to `4-2` core courses (`IEM4227`, `HUM4207`) and chosen electives (`optional_ii`/`optional_iii`; unassigned electives stay inactive automatically).
   - Where needed, restrict section-only electives via **`Section Offering Scope`** (`Section A Only` / `Section B Only`), pick **`Specific Room(s)`** or **`Per-Section Room(s)`**, or pin external courses/group labs via **`Slots`**.
3. **Generate Using Freeze Mode (`Generate`)**:
   - Keep **`Freeze Mode (Recommended)`** selected. `1-2` and `2-2` remain checked (`🔒 Keep Unchanged`) while newly enabled `4-2` is unchecked.
   - Click **`Schedule Routine`**. Ongoing terms remain locked via $x_{e,r^*,s^*} = 1$, new `4-2` courses pack around free capacity with `0` `tools/verify.py` faults, and both [out/routine.html](out/routine.html) (showing clean `📌` pins on web view and crisp badge-free landscape PDFs) and [out/routine.csv](out/routine.csv) update atomically.

### Complete Constraint Quick-Reference Matrix

| Code | Constraint Name | Type | Core Mechanism | Primary Implementation |
| :---: | :--- | :---: | :--- | :--- |
| **H0** | Exact Event Placement | Hard | `AddExactlyOne(cells.values())` | `routine/scheduler.py#L154` |
| **H1** | Student Cohort Non-Overlap | Hard | `cbusy[ck][t] == sum(cover) <= 1` (`"A/B"`, `"G1/G2"` expanded) | `routine/scheduler.py#L180-L202` |
| **H2** | Teacher Non-Overlap | Hard | `tbusy[tid][t] == sum(cover) <= 1` | `routine/scheduler.py#L204-L227` |
| **H3** | Physical Room Non-Overlap | Hard | `AddAtMostOne(cover_room)` (`NO_ROOM` exempt) | `routine/scheduler.py#L229-L239` |
| **H4** | Distinct Days + Interchangeable Symmetry | Hard | `sum(day) <= 1`; `S_a < S_b` only on identical `(teachers, rules)` | `routine/scheduler.py#L241-L283` |
| **H5** | Room Kind, Custom/Per-Section Pools & Capacity | Hard | `NO_ROOM` > Custom/Per-Section > Flexible Theory Pool / Fixed Labs | `routine/models.py#L328-L442` |
| **H6** | Single-Day & Break-Free Block Containment | Hard | `lab_start_slots` bounded by `_compute_blocks` | `routine/timegrid.py#L123-L135` |
| **H7** | Teacher Unavailability & On-Leave (Constraint 1) | Hard | Start pruning + `lit == 0` in `Teacher.unavailable` | `routine/scheduler.py#L220-L227` |
| **H8** | Max 1 Theory Course per Batch per Teacher | Hard | Checked across `Teacher 1` & `Teacher 2` in validator & verifier | `app/db_loader.py#L1053-L1068` |
| **H9** | Conditional Group Sync & Paired `0.75`-cr Sync | Hard | `S_a == S_b` guarded on supply, disjoint teachers & group slot compatibility | `routine/scheduler.py#L285-L363` |
| **H10** | Per-Teacher Flagged Strict No-Consecutive | Hard (`Flag ON`) | Deduplicated `AddAtMostOne` cliques + implied block capacity cut | `routine/scheduler.py#L425-L498` |
| **H11** | Hierarchical Group/Sec/Course Slots & Rooms (Constraint 3) | Hard | Group $\to$ Sec $\to$ Course cascade + `(r, s)` filtering via `slot_room_rules` | `app/db_loader.py#L686-L785` |
| **H12** | Teacher Max `2` Labs/Day (`max_teacher_labs_per_day`) | Hard | Daily lab start sum `<= 2` (projects & students exempt) | `routine/scheduler.py#L534-L539` |
| **H13** | Teacher Max `3` Theory/Day (`max_teacher_theory_per_day`) | Hard | Daily theory start sum `<= 3` (permits `2` labs + `3` theory/day) | `routine/scheduler.py#L541-L546` |
| **Pin** | Incremental / Freeze Placement Lock | Hard | `cells[(r*, s*)] == 1` (`FREEZE_CONFLICT` guard) | `routine/scheduler.py#L365-L385` |
| **S1–S12** | Weighted Quality Objective | Soft | Lazy terms (`cohort_gap`, `teacher_gap`, `last_period`, overload, overrun, churn, slot rank, `block_gap`, `lab_room_priority`, Flag `OFF` `same_course_consecutive`, `teacher_extra_lab_day`, `homeroom_preference`) | `routine/scheduler.py#L571-L860` |
