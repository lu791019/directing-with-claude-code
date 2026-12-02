# Testing Requirements

Rules marked *(practice)* have no external source; they are the author's own calibrated defaults.

## Risk Tiers (decide BEFORE writing code)

A green run only proves the cases someone thought of passed. Test depth follows risk, not a coverage number.
Record the tier in `implementation_plan.md` (see `~/.claude/templates/dev-workflow.md`).

| Tier | Typical scope | Required |
|------|---------------|----------|
| **High** | Money/payments, data loss or migration, outbound sends (email/post/webhook), auth/permissions, prod deploy | Acceptance criteria written first + tests written by a separate agent or the main session (not the implementer) + adversarial review + mutation sampling + Dex verifies by hand before release (one item at a time, "do X → expect Y"; recorded in walkthrough「親驗紀錄」, `templates/dev-workflow.md` §4) |
| **Medium** | Core feature logic, integrations, scheduled jobs | Acceptance criteria + tests + every new test proven once (break the code → RED → restore → GREEN) + main-session re-verification (do not trust agent self-report) |
| **Low** | Copy, styling, internal docs, one-off scripts | Feedback loop (run → test → lint) is enough |

Coverage is a diagnostic for finding branches nothing executes — never a gate or a target. Coverage only weakly predicts test effectiveness, and a numeric target invites assertion-free tests.

**The change sets the tier, not the author.** If the repo has a `REVIEW.md` with a `risk-paths` block, check it with `~/bin/risk-paths`: when planning (no diff yet) pass the files the plan will touch, `risk-paths --files <paths>`; when re-verifying, `risk-paths --base <branch>`. Exit 3 = High, and the plan may not lower it. Exit 0 = no hit, tier from the plan's judgment. **Exit 2 is an error** (missing block, git failure) — fix and rerun; never read it as "no hit". Repos without `REVIEW.md` → judge by the table above and mention that the repo has no path list.

## Test-Driven Development (Canon TDD)

MANDATORY loop:
0. **Test list** — list behaviour scenarios (including "existing behaviour X must not break"). List behaviours, not classes/methods. Do not design internals yet. In dispatched work the main session approves the list; an agent may propose additions, the main session decides.
1. **Exactly one** item → one runnable test, through the module's public interface, asserting *what* happens, not *how* (no assertions on internal call order).
2. **Run it and watch it fail for the right reason** — the behaviour is missing, not an import/compile error. A test that passes before the code exists proves nothing.
   - If the unit under test does not exist yet, a valid RED is an assertion failure whose message was written in advance ("not implemented: X not found"), plus another test in the same file that runs normally, proving the file is collected and the environment works. A load/import/compile crash is not RED.
3. **Smallest change** that makes it and all earlier tests pass. No refactoring in this step; never paste a computed value back in as the expected value; never delete or loosen an assertion.
4. **Refactor** (optional), only on green, only what this round needs. Do not add unit tests for internal structure extracted while refactoring.
5. New scenarios discovered → add to the list → back to 1. Done when the list is empty.

Forbidden: turning the whole list into tests first, then making them pass one by one. Exception: when the red round and the implement round go to two different agents (dispatch-round §0), the test agent writes the whole approved list in one round — each test still has to be seen failing for the right reason before it is committed.

Characterization tests (green before the code exists: invariants, "X still does not happen") are not RED evidence. List them separately in the test record, each with mutation proof (break the guarded behaviour → RED → restore → GREEN). A green-from-the-start test without that proof is rewritten or deleted.

How many tests per behaviour: one per equivalence class; add a boundary case only when it maps to a different branch. Check: "if I break this line, does some test fail?" — if another test already fails for it, a new one adds nothing.

## Test Layers & Budgets

Suite time grows with the number of slow tests, not the number of features. Write each test at the cheapest layer that can prove the behaviour.

| Layer | What goes here | Cost | Budget |
|-------|----------------|------|--------|
| **1. Pure function** | Rules, calculations, permission decisions, state transitions, formatting. Extract the logic into a function with no DB/network (functional core, imperative shell), then cover **every** combination and boundary here. | ms | Unlimited |
| **2. Integration (DB/HTTP)** | Proof that the wiring works. Per endpoint/service method: **one main path + only the boundaries that need the real DB** (uniqueness, locks, tenant/org filter, transactions). **Never re-verify combinations already covered in layer 1.** | ~0.1–2 s each | Rule above; ≤ 20 per round as a ceiling *(practice)*, exceeding it needs a written reason |
| **3. E2E (browser)** | Main path + one or two key journeys per feature. More is extra only for regressions only a browser can catch (layout, real navigation). | 5–60 s each | 1–3 per feature; hard ceiling 5 |
| **4. Infrastructure** | Fixtures, DB reset, connection reuse, test-only cheap hashing, parallelism. Makes every layer-2 test faster; changed only as its own reviewed change, never while implementing a feature. | — | — |

Rules:
- A permission or rule matrix (N roles × M resources) is tested cell-by-cell at layer 1; layer 2 samples a handful of cells to prove the route uses the decision function. **Postgres/Supabase RLS** cannot be extracted: test its matrix cell-by-cell in pgTAP (`begin … rollback`, switch role + JWT claims, every cell has a denied case); the app layer only samples.
- High-tier paths (money, auth/permissions, migrations, outbound sends) keep layer-2 coverage of every distinct **code path**, not every input combination.
- **DB isolation:** layer 2 defaults to rollback isolation (SQLAlchemy `join_transaction_mode="create_savepoint"`; EF Core `BeginTransaction()` never committed). Under rollback a real COMMIT never happens — High paths that depend on real commits, locks or triggers use a per-worker template database (`CREATE DATABASE … TEMPLATE …`, terminate other connections to the template first).
- **Test doubles:** real implementation > fake (with a contract test against the real one) > stub > interaction verification. Only replace dependencies you do not control (payment, mail, LLM API, webhooks); your own DB stays real. Interaction checks only for state-changing calls (save/send).
- **Inner loop vs outer loop** (L0/L1/L2, see "Slow Suites"): while implementing, run all layer-1 tests + the layer-2 files touched by the change (seconds). Use affected-only selection when available (`pytest --testmon`, `vitest related <files> --run`, `jest --findRelatedTests`, `dotnet test --filter`). The full suite (L2) runs only at merge points — locally every 2–3 rounds, at case close and after merge (dispatch-round §4 item 5, §5), plus CI / before deploy — never on every edit.
- **Shared machine:** never several full suites at once on one machine. Every test command an agent runs states a worker cap — `pytest -n 2`, `--maxWorkers=2`, Playwright `--workers=2`, `PYTEST_XDIST_AUTO_NUM_WORKERS` — because "auto" sizes each process to the whole machine *(practice)*. Check `uptime` first; under high load, queue instead of running.
- Report tests by layer ("pure 70 / integration 12 / e2e 2"), not only a total. Review flags layer-2 tests that only vary the inputs of an already-covered pure rule.

## Slow Suites: Measure First

Run the `test-runtime-review` skill for any "tests are slow" question — it measures before proposing changes. Run tiers: **L0** every save = only the test being written (or `-k`/one class); **L1** each round / before commit = all layer-1 + affected tests; **L2** merge points / before deploy = everything, one session per machine. L1 may over-run, never under-run; L2 is the safety net and is never skipped.
Wrap every L1/L2 run (not L0) in `~/bin/test-timing run --layer L1|L2 [--suite <name>] -- <cmd>`; it prints `TEST-TIMING: SLOW` when L1 > 600 s or L2 ≥ 50% slower than the median of the last 3 green, non-SLOW L2 runs of the same suite (default suite = the command string) — then stop and run `test-runtime-review` (Dex 2026-12-01; `test-timing` is not included in this repo — any wrapper that records duration per layer and flags these thresholds will do). History: `test-timing show`. Where it is stored: inside git, `$(git rev-parse --git-common-dir)/test-timings.jsonl` (shared by every worktree, never in `git status`); outside git, `~/.claude/logs/test-timings/<percent-encoded absolute path>.jsonl`. End of round: `test-timing check --layer <L> --since <round start>` — exit 3 = some suite SLOW, exit 2 = no wrapped run in range (dispatch-round §4 item 18). `check` reads only the current worktree's runs; add `--all-worktrees` to see every worktree.

0. Fan-out first: if changing one ordinary business file selects > 30% of tests, there is a hub (router table, DI composition, barrel export, a fat shared fixture/`conftest` autouse) — cutting it usually beats every other lever.
1. Measure before changing anything: `pytest --durations=20 --durations-min=1.0`, `vitest --slowTestThreshold`, `dotnet test` TRX durations. Compare `time` real vs user (waiting vs CPU). Whole-number durations (3.00 s, 10.00 s) are usually timeouts or sleeps.
2. Fix the slowest ~10% first: move repeated-input cases down to layer 1, keep representative layer-2 cases.
3. Profile **one** slow test before tuning the suite (`python -m cProfile -m pytest <one test>`, `dotnet-trace`, `node --cpu-prof`). If fixed per-call costs dominate — opening a DB connection per query, app boot, password hashing, re-seeding — fix that first. **Test helpers reuse one DB connection per test; never open a connection per query**. Exceptions that keep their own connection: real transactions, "a second session sees the commit / lock" checks, and anything that changes connection state (row factory, session `SET`).
4. A test that takes 3 s alone but 45 s inside the suite is being amplified by contention (DB/VM CPU, other sessions), not by its own logic — check load and shared resources before touching the test.
5. Then layer-4 levers in this order: cheap password hashing in tests (keep one test on production parameters), rollback isolation, shared expensive setup (session/class fixtures, one `WebApplicationFactory`), parallelism with per-worker DBs, CI sharding by timing.
6. Never delete coverage of a High-tier code path to save time.

## Deleting Tests

Delete a test only when **all** hold: a lower layer already asserts the same behaviour; mutation sampling shows it has no unique kill; it has no communication value. Tests that assert internal calls/structure go first. Incident regression tests and High-path tests are never deleted.

## Flaky Tests

A flaky test is a bug: fix it or quarantine it with an owner — never hide it behind retries. A suite whose flaky rate nears 1% has lost its value as a signal.
- Fixed waits become condition waits: wait until the real condition holds, not for N seconds. Review greps new tests for `sleep`／`waitForTimeout`／`Thread.Sleep` (Dex 2026-12-01).
- Leftover files or polluted state after a run: `~/bin/find-polluter --check '<exits 0 when clean>' --run '<test cmd with {}>' -- <test files>` (source: `rules/bin/find-polluter`) runs the files one at a time and names the first one that leaves the check dirty (exit 3); `--mode bisect --reset '<cleanup>'` halves a long list.

## .NET

- No EF Core InMemory provider: test against the real engine (Testcontainers) with rollback isolation; Microsoft discourages InMemory and it is usually slower than the real DB.
- Runner before framework: `global.json` `{ "test": { "runner": "Microsoft.Testing.Platform" } }` (filters then use `--treenode-filter`).
- MSTest and NUnit run sequentially by default: enable assembly-level parallelism (`[assembly: Parallelize(Scope = ExecutionScope.MethodLevel)]`, `[Parallelizable]`), exclude only what shares state (`[DoNotParallelize]`, `[ResourceLock]`).
- Tag layers with `[Trait("Layer","Unit")]` / `Category` so the inner loop can `--filter` them.

## Every Fix Leaves a Permanent Test

- Bug fix or prod incident → first write a test that reproduces it (RED), then fix (GREEN). The test stays forever.
- No reproducing test = the fix is not done.

## Who May Change Tests

- The agent fixing or implementing code must not loosen tests to get green. Dispatch fix/implement-only rounds with `TESTS=locked` on the first line; before dispatching, the main session runs `~/bin/test-lock lock` (source: `rules/bin/test-lock`) (test files read-only, hashes recorded); at re-verification `test-lock unlock <seal>` (the seal printed by `lock`, kept by the main session) exits 3 and names every test file changed, added or deleted while locked — this also catches shell writes. Exit 4 = tests untouched and unlocked, but a watched test config (`pytest.ini`, `pyproject.toml`, `conftest.py`, jest/vitest/playwright config…, and the test-related keys of `package.json`; hashed at lock, not made read-only) was changed, added or deleted: the main session reads each listed diff and rules it needed-by-the-implementation or a way to skip tests (send back). `~/.claude/hooks/test-edit-guard.sh` additionally blocks their Write／Edit on test files and logs every subagent test edit to `~/.claude/logs/test-edits.jsonl`.
- Every implement brief also states: **"If a test contradicts the requirement, stop and explain — do not work around it."** (In reported experiments this one instruction sharply cut test-cheating.)
- If a test is wrong, the agent stops and reports which assertion and why; the main session decides.
- Reviews report correctness gaps and listed scenarios that lack a test — not tests for cases that cannot happen.
- Bash writes (sed, redirects) bypass the hook; `test-lock` is what catches them. Re-verification still reads `git diff` on test files and the command + output, not "all tests pass".

## Is the Test Suite Itself Trustworthy? (High tier)

- Mutation sampling: temporarily break the code a new test locks → confirm RED → restore → confirm GREEN (dispatch-round §4 item 6).
- For a module, run a mutation tool on changed code only: Python `mutmut`, JS/TS `Stryker`, .NET `Stryker.NET --since`. Surviving mutants = assertions that guard nothing.

## Reporting Results

Never report only a pass rate. List failures with their tier ("2 failed: both Low, copy") so Dex can decide on release.

Check the population before trusting a green run: a filter that matches nothing usually runs fewer tests silently. Compare the tests actually executed (result file: JUnit XML, TRX, reporter output) with the test files on disk; "list tests" output is not proof. Tests skipped by default (e2e behind a flag) count as not run.

## Troubleshooting Test Failures

1. Keep the debug record in `sa/bug-analysis.md` using the section names fixed in dispatch-round §0 (`症狀`, `重現指令`, `目前假設`, `已排除假設`, `證據`, …). A circuit-breaker A report (DR §2) attaches `已排除假設` (Dex 2026-12-01).
2. Multi-component systems: log what goes in and out at every boundary, run once, see which layer breaks; then compare item by item against a working example of the same kind.
3. Check test isolation (shared DB state, ordering, time zone, machine load)
4. Check whether a double is hiding the real behaviour — prefer the real dependency
5. Fix implementation, not tests (unless tests are wrong)
