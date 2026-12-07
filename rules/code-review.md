# Code Review Standards

## Purpose

Code review ensures quality, security, and maintainability before code is merged. This rule defines when and how to conduct code reviews.

## When to Review

**MANDATORY review triggers** (small fixes — single file, behaviour unchanged — are exempt per dispatch-round §0):

- After writing or modifying code
- Before any commit to shared branches
- When security-sensitive code is changed (auth, payments, user data)
- When architectural changes are made
- Before merging pull requests

**Pre-Review Requirements:**

Before requesting review, ensure:

- All automated checks (CI/CD) are passing
- Merge conflicts are resolved
- Branch is up to date with target branch

## Review Checklist

Before marking code complete:

- [ ] Code is readable and well-named
- [ ] Functions are focused (<50 lines)
- [ ] Files are cohesive (<800 lines)
- [ ] No deep nesting (>4 levels)
- [ ] Errors are handled explicitly
- [ ] No hardcoded secrets or credentials
- [ ] No console.log or debug statements
- [ ] Tests exist for new functionality
- [ ] Test depth matches the risk tier (see testing.md); bug fixes include a regression test

## Security Review Triggers

**STOP and dispatch a fresh security review when** (a new subagent briefed per dispatch-round §4-2 — repo, base/head SHA, intent, `REVIEW.md` — plus the OWASP Top 10 checklist in the brief; or `/security-review`):

- Authentication or authorization code
- User input handling
- Database queries
- File system operations
- External API calls
- Cryptographic operations
- Payment or financial code

## Review Severity Levels

| Level | Label | Meaning | Action |
|-------|-------|---------|--------|
| CRITICAL | 重要 | Security vulnerability or data loss risk | **BLOCK** - Must fix before merge |
| HIGH | 重要 | Bug or significant quality issue | **WARN** - Fix, or close with a written reason |
| MEDIUM / LOW | 小意見 | Maintainability, style | **NOTE** - Max 3 per round; never dispatch an agent just to fix these |
| — | 既有 | Problem in lines this diff did not touch | Log in the repo's `ai/backlog.md`; do not fix in this change |

既有 = the line is not in `git diff $(git merge-base <base> HEAD)` (from the fork point, so changes made on base after branching don't count; includes uncommitted work; check with `git blame` when unsure). It is still reported — a pre-existing money bug matters — but it does not block this change and is not the author's to fix here.

## Fresh-Context Review (Medium/High tier)

Before reporting a Medium/High change as done, have it reviewed by something that did not write it and does not share the conversation: a subagent given only repo path, base/head SHA, stated intent, and `REVIEW.md` — or `/code-review`. The main session re-reading its own diff does not count; it shares the same blind spots. For personal repos this reviewer may be Codex (checks, fallback and before/after snapshot: dispatch-round §4-2); company repos need Dex's OK first.

Medium/High, first review round only: also dispatch two extra fresh reviewers in parallel — intent alignment (given only the verbatim requirement and the diff) and verification gap (behaviour changed that no test would catch; tests that exist but never run do not count as coverage). Briefs: `dispatch-round/references/review-lenses.md` (Dex 2026-12-03). Personal repos also add one CodeRabbit CLI run in the first round while the free hourly allowance lasts; it never replaces the fresh reviewer and never uses `--use-credits` (checks and fallback: dispatch-round §4-2, Dex 2026-12-07).

## Review Output Format

- First line is the count: `發現 N 則：重要 a／小意見 b／既有 c` — or `發現 0 則` when clean. Say so explicitly; silence is not a pass. The count must equal the findings listed.
- Second line is the read scope, mandatory: `讀檔範圍：整份讀了 <every touched file>；只看 diff：<files, with reason>（無則寫「無」）`. Every file in the diff must appear in one of the two lists. A file listed under 只看 diff means its 既有 problems were not checked — say so; do not claim 既有 0 for it.
- Read every touched file in full, not just the diff hunks — that is the only place 既有 problems surface.
- Every finding cites `file:line`, the input that triggers it, and a concrete fix. Do not infer behavior from a function name.
- Bug class: when one finding is an instance of a pattern (float money, missing null check), grep for every instance, list them all with the search command, and ask for the whole class to be fixed at once.
- Follow the repo's `REVIEW.md` (template: `~/.claude/templates/REVIEW.md`): its failure modes, skip paths, and nit limit override the defaults here.

## Review Convergence (review ⇄ fix loops)

An agent author fixes every nit it is given, so an unbounded loop never ends (Anthropic saw 50+ overnight rounds; most repeat flags were on code that existed before round 1).
- **Cap: 3 review→fix rounds.** If 重要 findings remain after round 3, stop and report to the main session/Dex to rethink the approach — do not run round 4.
- **Round 2+: review only `git diff <last-reviewed-sha>..HEAD`**, and pass the reviewer the list of findings already raised. Do not re-raise them; re-flag one only if the fix itself is wrong.
- **Verify before dispatching a fix** (Dex 2026-12-01): the main session reproduces every 重要 finding with a test or command and rules it 屬實 / 不成立 / 無法判定, written to the case `ledger.md`. 不成立 goes back to the reviewer with the counter-evidence and is not fixed; 無法判定 states what is missing.
- Fix rounds address 重要 only. 小意見 and 既有 go to `ai/backlog.md`.
- Multi-round review by default is for High tier only; Medium gets one round plus a fix check.

## Backlog (`ai/backlog.md`)

The one place for deferred items, one file per repo (Dex 2026-12-01). Each entry: source (review 既有／小意見, out-of-scope agent finding, blackbox finding), `file:line`, date. Planning rounds triage it first (dispatch-round §6).

## Wiring Check (接線檢查)

Green tests prove only what the tests touch; stubs hide in untested wiring. Main-session re-verification (dispatch-round §4 item 17) checks every new or changed file at three levels (Dex 2026-12-01). Run `~/bin/stub-scan` (source: `rules/bin/stub-scan`) as `stub-scan --base <base> [--plan implementation_plan.md] [-- <src dirs>]` first: it lists stub-shaped added lines (STUB), new product files nothing but tests mentions (ORPHAN) and files the plan's file map promised that do not exist (MISSING); exit 3 = hits to rule on, exit 2 = error, never a pass. The steps below are what it automates and what to do by hand where it does not reach (hard-coded return values, unused query results).
1. **Exists**: `git diff --name-status $(git merge-base <base> HEAD)` lists every file the plan promised.
2. **Real content**: grep the added lines of product code for stub shapes (add `-- <src dirs>` to the `git diff`; case documents, trial scripts and tests are not product code), then read each hit:
   `git diff $(git merge-base <base> HEAD) -U0 | grep -nE '^\+.*(return (null|\[\]|\{\});?\s*$|[Nn]ot [Ii]mplemented|NotImplementedError|TODO|FIXME|placeholder|lorem|=> \{\}|[[:space:]]pass[[:space:]]*$)'`
   Also look for empty handlers and hard-coded return values where a query or fetch result belongs.
3. **Used**: for each new export, function, route or component, `grep -rn '<name>' <src dirs> | grep -v '<defining file>'`; zero callers = orphan. A fetch or query whose result is never assigned, returned or rendered also counts as broken wiring.
Every hit gets a ruling (real stub → fix round; intentional → one-line reason). This supplements real-environment proof (dispatch-round §5); it does not replace it.

## Agent Usage

Before sending a change for review, the main session self-checks it with the `code-reviewer` skill; that is not a fresh-context review. Reviews run as `/code-review` or as a fresh Claude subagent (`general-purpose`) briefed per dispatch-round §4-2 — never one that shares this conversation. Personal repos may use Codex (same section). Language-specific concerns go into the brief and the repo's `REVIEW.md`, not into separate reviewer agents.

## Review Workflow

```
1. Run git diff to understand changes; read the repo's REVIEW.md if present
1b. Read every touched file IN FULL (not just hunks) — required to find 既有 problems; a review that only read the diff must say so as a limitation
2. Check security checklist first
3. Review code quality checklist
4. Run relevant tests
5. Verify test depth matches the risk tier (testing.md); check `git diff` on test files
6. For Medium/High, hand off to a fresh reviewer (`/code-review` or a new subagent briefed per dispatch-round §4-2)
```

## Common Issues to Catch

### Security

- Hardcoded credentials (API keys, passwords, tokens)
- SQL injection (string concatenation in queries)
- XSS vulnerabilities (unescaped user input)
- Path traversal (unsanitized file paths)
- CSRF protection missing
- Authentication bypasses

### Correctness

- Empty string treated as missing: `if (!value)` on input that may legitimately be `""` or `0`
- "Loaded" flag set before the operation succeeds, so one transient failure breaks the feature for good
- Lazy init called concurrently: each caller starts its own fetch instead of sharing one promise
- Partial cache refresh: one part of a cached entity updated, the related part left stale
- Registry or derived metadata built once at init and not rebuilt when items are added, removed or toggled
- Deep equality via `JSON.stringify(a) === JSON.stringify(b)` (key order is not guaranteed)
- `JSON.parse`／`new URL`／`atob`／`decodeURIComponent` on external input without a guard
- A generic parent permission on a composite command bypassing the per-item check

### Performance

- N+1 queries - use JOINs or batching
- Missing pagination - add LIMIT to queries
- Unbounded queries - add constraints
- Missing caching - cache expensive operations

## Approval Criteria

- **Approve**: No CRITICAL or HIGH issues
- **Warning**: Only HIGH issues — each fixed, or closed with a written reason, before merge
- **Block**: CRITICAL issues found
