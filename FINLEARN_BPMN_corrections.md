# FINLEARN — Corrected BPMN (Workshop 2, Part 2)

This folder adds a standalone, importable BPMN model that **corrects the six
process diagrams** shown in `Workshop_2_Part_2.pdf`, using strict BPMN 2.0
conventions and keeping the full behaviour described in `Workshop_2_Part_1 (1).pdf`
(system domain, actors and the 42 business rules BR-01…BR-42).

## Deliverables

Two equivalent presentations are provided — pick whichever imports best for you:

1. **Six standalone files** (recommended for Bizagi): each process in its own
   `.bpmn`, so every diagram opens clean and isolated with no risk of the
   diagrams piling on top of each other.
   - `FINLEARN_01_account_access.bpmn`
   - `FINLEARN_02_password_recovery.bpmn`
   - `FINLEARN_03_learning_gamification.bpmn`
   - `FINLEARN_04_budget_ai.bpmn`
   - `FINLEARN_05_simulation.bpmn`
   - `FINLEARN_06_administration.bpmn`
2. **`FINLEARN_corrected.bpmn`** — a single file with a **collaboration of six
   pools stacked vertically** (one pool per process). Everything in one diagram,
   with the pools separated so nothing overlaps.

> Earlier the single file placed all six `<process>` elements in the same
> coordinate space, so Bizagi drew them overlapping. The collaboration version
> fixes that by giving each process its own pool at a distinct vertical offset.

Import any of them into **Bizagi Modeler**, Camunda Modeler or
[demo.bpmn.io](https://demo.bpmn.io).

Processes included:

| ID | Process | Source page (Part 2) |
|----|---------|----------------------|
| `Proc_01` | Account access and registration | 2 |
| `Proc_02` | Password recovery | 3 |
| `Proc_03` | Learning and gamification | 4 |
| `Proc_04` | Budget planning and AI explanation | 5 |
| `Proc_05` | 30-day financial simulation | 6 |
| `Proc_06` | Platform administration | 7 |

## Why the originals needed correcting

The Part 2 diagrams are drawn as **flowcharts**, not valid BPMN. The recurring
problems were the same across the six pages:

1. **Loops drawn as loose dashed arrows.** Labels such as `RECHECK`, `RETRY`,
   `RE-ENTER VALUES`, `REVALIDATE`, `RECHECK RULE`, `NEXT DAY` and
   `RESTART AT DAY 1` were dashed connectors that re-entered an activity from
   nowhere. In BPMN a loop must return to an **exclusive gateway (merge)** that
   joins the normal inbound flow with the loop-back flow.
2. **Diverging gateways with no matching merge.** Decisions split the flow but
   the branches converged straight onto an activity. Each split (data-based XOR)
   now has an explicit **merge gateway** so the token semantics are well-formed.
3. **Diamonds used as tasks.** `Resolve user role` (01) and
   `Select management area` (06) were diamonds behaving like tasks. They are now
   **exclusive gateways** whose outgoing flows carry the routing conditions
   (`Learner` / `Administrator`; `Accounts` / `Content` / `Budget rules` /
   `Scenarios`).
4. **Untyped activities.** Every activity is now typed by its real nature:
   - **User task** — human interaction (enter data, choose, answer, review).
   - **Service task** — automated back-end work (validate, hash, calculate,
     persist, verify server-side).
   - **Send task** — `Send reset link by email` (message to the Email service).
   - **Script task** — `Advance day counter` (internal counter increment).
5. **Unlabeled gateway branches.** Every gateway branch now has a condition
   label (`Yes` / `No`, or the explicit routing value).

## Fixes per diagram, mapped to business rules

### 01 — Account access and registration
- `Registration selected?` is an XOR split; registration and sign-in run as two
  branches, each with its own merge gateway for the loop-back.
- **`Correct registration details` → merge → `Validate fields + unique email`**
  replaces the loose `RECHECK` arrow. Supports **BR-01** (unique email).
- **`Retry sign-in` → merge → `Verify credentials + active status`** replaces the
  loose `RETRY` arrow. Supports **BR-02** (only active, authenticated users).
- `Resolve user role` is now a gateway with `Learner` / `Administrator`
  conditions → **BR-03** (role-based routing). `Hash password + create account`
  is a service task → **BR-05** (passwords stored as hashes).

### 02 — Password recovery
- Both outcomes of `Matching account exists?` (`Yes`/`No`) converge on a **merge
  gateway** before `Show neutral confirmation`, so the UI response is identical
  whether or not the account exists → **BR-04** (neutral, no account enumeration).
- `Send reset link by email` is a **send task** (Email service). Token lifecycle
  `Validate token, expiry + usage` + `Valid and unused?` + `consume token`
  enforces the single-use, expiring link → **BR-04**.

### 03 — Learning and gamification
- `Check publication + prerequisites` / `Access allowed?` → **BR-09, BR-33**
  (prerequisites; only published content).
- The `Retry quiz` loop returns to a **merge gateway before `Answer quiz`**
  instead of a dashed arrow. `Grade + prepare feedback` and the feedback on
  failure → **BR-10**.
- `Update XP, badges + streak` sits after `Passed? = Yes` only, and the two tails
  (XP path, incomplete path) join at a **merge** before `View progress
  dashboard` → **BR-11, BR-12, BR-13**.

### 04 — Budget planning and AI explanation
- Three loops rebuilt as merge gateways: `Correct values` → `Re-enter values`
  merge; `Adjust budget inputs` → `Revalidate` merge; `Choose another rule` →
  `Recheck rule` merge.
- `Input data valid?` → **BR-14** (no negative values). `Select published
  allocation rule` + `Check rule status + total = 100%` + `Rule valid?` →
  **BR-15, BR-16**. `Check fixed expenses vs allocations` + `Budget feasible?` +
  `Flag deficit / infeasible category` → **BR-18, BR-19, BR-20**.
- `AI consent given?` gates the AI path; `Prepare aggregate numeric data only`
  (service task) → **BR-37, BR-38**. `Valid response within 10 sec?` with the
  `No` → `Use predefined explanation` fallback → **BR-40**; the AI answer is
  shown via `Show AI-labelled explanation` → **BR-39**. All three tails merge
  before `Review saved budget`.

### 05 — 30-day financial simulation
- `NEXT DAY` and `RESTART AT DAY 1` loops rebuilt as merge gateways before
  `Present daily event + options` and `Load scenario + initialize Day 1`.
- `Record decision + lock prior days` → **BR-26** (past steps immutable).
- `Critical threshold reached?` + `Display warning` (with a merge rejoining the
  `No` branch) → **BR-27**. `Disaster condition?` → `Stop + show Financial
  Disaster` → **BR-29**; `Restart simulation? = Yes` → `Reset values to Day 1`
  → **BR-30**. `Day 30 completed?` → `Generate + save 30-day report` → **BR-28**.

### 06 — Platform administration
- `Verify role server-side` (service task) + `Authorized admin?` gateway with a
  `No` → `Deny + log access attempt` branch → **BR-36** (server-side auth, not UI
  hiding).
- `Select management area` is now a gateway with four labelled branches; the four
  management user tasks converge on a **merge gateway** before `Validate changes +
  constraints` → **BR-31, BR-32, BR-34, BR-35**.

## Diagram layout

Positions are computed with an automatic layered (top-to-bottom) layout: nodes
are ranked by distance from the start event and spread across centered columns,
so there are **no overlapping shapes** and loop-back flows (the gateway merges)
route cleanly around the side. In the collaboration file each process is placed
inside its own pool at a distinct vertical offset, so the six pools never
overlap each other either (verified: 0 node overlaps, 0 pool overlaps).

## How to open

1. **Bizagi Modeler** → *File ▸ Import ▸ BPMN 2.0 (.bpmn)*.
   - For the cleanest result, import the six `FINLEARN_0X_*.bpmn` files (one at a
     time); each is a separate, self-contained diagram.
   - Or import `FINLEARN_corrected.bpmn` to get all six as stacked pools in one
     diagram.
2. Or drag any file onto <https://demo.bpmn.io> to view/edit in the browser.

## Regenerating

`python3 build_bpmn.py` rewrites all seven `.bpmn` files from the logical model.

> The `.bpmn` file is the correction; Bizagi reads this standard format directly.
> Bizagi's native `.bpm` is a proprietary/binary format that can only be written
> by the Bizagi application itself, so the portable BPMN 2.0 XML is the right
> interchange format here.
