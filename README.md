# directing-with-claude-code: write software the way you direct a film

**English** | [繁體中文](README.zh-TW.md)

This is the complete way Dex (DayDreamDex) works with Claude Code every day. A "chief of staff" hands out work, four roles build in relay, the main session dispatches work in rounds and re-verifies it, AI testers try the screens, and the result is reported back on the work item. If you have to step away, you keep the cache warm. If you have to hand over, you write a handoff file.

The instructions given to the AI stay in plain engineering language (PM, SA, SDD, BDD, Given/When/Then), because that is what the AI understands and executes best. We only add one layer beside it: "which step of making a film is this?" That lets people without a coding background follow along.

The skills, rules and documents in this repo are written in Traditional Chinese. This README and the film mapping are available in English.

The repo holds two kinds of content. One kind is Dex's own work (AGPL-3.0). The other is adapted and rewritten from the practice of his team at work, included to explain the whole workflow, and is not covered by the AGPL-3.0 license. See [License](#license) and `NOTICE.md` for which is which.

> Write the script → draw the storyboard → shoot → watch the dailies → reshoot → edit and release

## Engineering steps ↔ making a film

| Engineering workflow | Film equivalent |
|---|---|
| Brainstorm when the requirement is still unclear | Story meeting |
| Decide whether to build it (product gate) | Greenlight meeting |
| Size the work | Set the production scale (short, episode, feature) |
| Define requirements and specs (SDD) | Treatment |
| Write acceptance scenarios (BDD) | Storyboard |
| Plan the project architecture | Set construction and art direction |
| Cut small tasks and build step by step | Shoot scene by scene |
| Make pre-written tests read-only (test-lock) | Locked script: once shooting starts, actors cannot change their lines |
| Test and accept | Screening |
| Check for "AI feel" in screens and text | Color and subtitle pass |
| Debug and fix | Reshoot |
| Refactor and tidy | Editing |
| Release and docs | Premiere and press kit |

## Where each part sits on the crew

| Folder | What it does | Position on the crew |
|---|---|---|
| [`chief-of-staff/`](chief-of-staff/) | The chief of staff (CoS) reads the intent and dispatches to the matching CXO (marketing, product, teaching, technology and others). Each CXO writes its current state back to a fixed-format context file, and those are compiled into one overview board | Production coordinator: schedules call sheets and assigns the units. `/board` is the production meeting |
| [`four-agent-flow/`](four-agent-flow/) | Four agents in relay, PM → SA → PG → QA, from a requirements document to a test report | PM = treatment and storyboard; SA = set construction and art direction; PG = shooting scene by scene; QA = screening |
| [`dispatch-round/`](dispatch-round/) | Brainstorm first when the requirement is unclear. The main session sizes the work, sends large features through the product gate, then writes a dispatch brief so that a subagent does one thing per round. Tests are locked before implementation, the main session runs build and tests itself to re-verify, and a separate agent is sent to overturn the conclusions | Brainstorm = story meeting; sizing = production scale; product gate = greenlight meeting; dispatch brief = call sheet; test lock = locked script; re-verification = watching dailies; fix round = reshoot; adversarial round = the person who hunts for continuity errors |
| [`ux-blackbox-trial/`](ux-blackbox-trial/) | Several AI testers operate the screens by task, a whitebox inspector checks against the guidelines, and a coordinator verifies each finding before the report | Screening: show it first to people who have not read the script. The prototype gate = rough-cut screening |
| [`work-item-ops/`](work-item-ops/) | When a case is done: comment on the work item, assign it back to its owner, set it to awaiting acceptance. Preview first, then write | Wrap report: tell the producer this scene is done and return the call sheet |
| [`handoff/`](handoff/) | The HANDOFF file: one-line status, decisions waiting on you, next step, pitfalls. Archive it and start a new file when it grows too long or the phase changes. A new session loads it with `@HANDOFF.md` | Script supervisor's shift change: the continuity sheet records where the scene stopped and which takes were good, so shooting continues the next day |
| [`keepwarm/`](keepwarm/) | While background agents run, or when you leave for 1–8 hours, wake the main session on a timer so the prompt cache does not expire | Lights stay on standby: keep lights and cameras warm before leaving the set |
| [`board/`](board/) | The set progress board: one card per case, with its position in the sixteen steps computed from the case folder. Each card can open a terminal. A flow-chart view draws the path for each size of work and the reshoot loops | Call board: see at a glance where each scene stands and which one needs a reshoot |
| [`rules/`](rules/) | Risk tiers, testing, code review, git conventions, development document templates, and a hook that blocks "change the test to get green". `rules/bin/` has five small tools: `test-timing`, `test-lock`, `ac-trace` (acceptance-criteria tracing), `stub-scan` (wiring check) and `find-polluter` (find the test that leaves dirty state) | Shooting rules. Test lock = locked script; AC tracing = roll call against every storyboard frame; wiring check = confirm the props are not made of paper |
| [web-style-recipes](https://github.com/lu791019/web-style-recipes) (another public repo) | Style recipes for experimental interactive homepages | The art department's reference book |

## How one dispatch runs

```mermaid
flowchart LR
  A[Dex states a need] --> B[Chief of staff reads the intent<br/>production coordinator]
  B -->|single domain| C[cxo-executor<br/>CXO=code]
  B -->|development, need is clear| S[Size the work<br/>production scale]
  B -->|development, need still unclear| IDEA[Brainstorm design.md<br/>story meeting]
  IDEA --> S
  S -->|large feature, new direction| GL{Greenlight meeting<br/>product gate}
  GL -->|go| D[PM → SA<br/>script and storyboard]
  GL -.->|shoot one test scene| T[Test scene<br/>prototype + blackbox prototype gate]
  T -.->|back to the gate| GL
  GL -.->|stop and rethink| IDEA
  S -->|other sizes| D
  D --> E[Dispatch in rounds<br/>QA red → test-lock → PG turns it green<br/>locked script, scene by scene]
  E --> F[Main session re-verifies and unlocks<br/>watch dailies]
  F -->|red| E
  F --> AIC[AI-feel check<br/>color and subtitle pass]
  AIC -->|template feel, AI tone| E
  AIC --> G[Blackbox and whitebox trial<br/>screening]
  G -->|high and medium findings| E
  G --> H[Commit, report on the work item<br/>wrap report]
  H --> J[Premiere]
  C --> I[CoS updates latest<br/>rebuilds situation-board]
  H --> I
  E -.->|leaving or waiting on background agents| K[keepwarm<br/>lights on standby]
  E -.->|new window or new person| L[handoff<br/>shift change]
  L -.-> E
```

In words:

1. Dex says what he wants. The chief of staff reads the intent. Output for a single domain goes to `cxo-executor` (first line of the prompt is a code such as `CXO=cmo`). A discussion loads the matching CXO skill. Cross-domain questions open `/board`.
2. If "what" and "why" are still unclear for a development task, hold a story meeting first: the `brainstorming` skill from [`superpowers`](https://github.com/obra/superpowers) (third-party) reads the current state, asks one question at a time, lists two or three approaches, and writes `design.md` for Dex to approve. A clear requirement goes straight to the next step.
3. Then size the work (small fix, small bug, medium feature, medium single-file, large feature, urgent fix). Large features and new directions go to a greenlight meeting first: [`product-design-harness`](https://github.com/cis2042/ux3-product-design-harness) (third-party, MIT) reviews it along three lines, user, evidence and business, and the weakest line decides the outcome: go, shoot one test scene (one prototype or one check only), or stop and rethink (back to brainstorming). Other sizes skip the meeting.
4. Development tasks go through PM → SA: requirements document → event storming → grilling round → Gherkin → a technical spec mapped onto the real project structure. The role-chain table in section 0 of `dispatch-round` shows where PM, SA, PG and QA sit in the main flow. Before the plan is final, run `ac-trace` to confirm every acceptance criterion maps to a task and a test. The brainstorm, grilling, planning and wrap-up stages can also use commands from gsd, paul and opsx (third-party; the mapping is in `rules/CLAUDE-global-excerpt.md`). Their output always comes back to the case folder, and the main session still does the commit.
5. The main session dispatches in rounds following `dispatch-round`. QA writes failing tests first. Before dispatching PG, the main session runs `test-lock lock` to make the test files read-only (locked script). PG only has to turn them green (first line of the brief is `TESTS=locked`, and a hook blocks test edits). On delivery, `test-lock unlock <seal>` reconciles: if a test file was touched, the work is sent back.
6. Every round, the main session runs build and tests itself rather than trusting the agent's own report, and runs `stub-scan` as a wiring check (empty shells, new files nothing references, files the plan listed that do not exist). A conclusion that later work depends on gets a separate agent whose job is to overturn it. For "important" findings from an independent review, the main session reproduces each one and rules on it before dispatching a fix. A medium feature gets one review round, then a fix that the main session re-verifies. Only high-risk work gets more rounds, capped at three. Every ruling goes into `ledger.md`, and deferred items go into `ai/backlog.md`.
7. New screens, or text meant for people, get an AI-feel check first (color and subtitle pass): `impeccable` finds template feel in screens and `unslop` fixes it; long text goes through `zh-tw-humanizer`.
8. New screens or changed flows run `ux-blackbox-trial` before delivery. High and medium findings are handled before the work is delivered.
9. On delivery, `work-item-ops` comments on the work item, assigns it back to its owner and sets it to awaiting acceptance (preview first; it writes only after approval).
10. After an agent reports, the chief of staff updates that CXO's `*-latest.md` and runs `scripts/build-situation-board.py` to rebuild the overview board.

Along the way: if you leave for a while or are waiting on background agents, turn on `keepwarm`. If you change window, person or phase, write a `handoff` file, and the next session loads it with `@HANDOFF.md` and carries on.

## Seven instructions for the AI (with the film equivalent beside each)

| # | Engineering instruction | Film equivalent | In plain words |
|---|---|---|---|
| 1 | You are my senior engineer and architect. You must read the specs and scenario documents in docs before you start building. Ask about anything uncertain. Do not fill gaps with guesses. | Table read (the whole cast reads the script together before shooting) and shooting rules | No improvising. Finish reading the script before you enter the set. |
| 2 | First set up the project structure, the basic pages and routes, and the skeleton of the main modules. Produce a first version that runs. It does not need every detail yet. | Build the set and shoot a test | Get the studio built and see something move, then add detail. |
| 3 | We are doing only this task. Complete only what is in scope, make sure it can be accepted, and do not change anything else on the side. | Today we shoot scene 3 only. No side plots | The call sheet lists this one scene. Shoot it and wrap. No extra scenes. |
| 4 | Using the BDD Given/When/Then scenarios, add the matching tests or acceptance method for this feature, and make sure the scenarios pass. | Screening spec: what the audience must see in this scene | Not "close enough". It must match the storyboard frame. |
| 5 | Here is the error or behaviour I am seeing (pasted). Analyse the cause and propose the smallest change that fixes it. Do not rewrite the whole system. | Director's note: reshoot one shot | Reshoot that shot only. Do not tear down the whole scene. |
| 6 | Refactor this code for readability and maintainability, without changing any external behaviour or result. | Editing: better rhythm, same story | Cut it more cleanly. Do not change the plot. |
| 7 | Add a README for this project: how to start it, how to use it, main features, limitations, and how to accept it. | Audience guide and press kit | Someone seeing it for the first time knows how to use it and how to accept it. |

## Directory

```
.
├── chief-of-staff/
│   ├── CLAUDE.cos-example.md      chief-of-staff rules (paste into your CLAUDE.md)
│   ├── agents/cxo-executor.md     CXO executor (goes in ~/.claude/agents/)
│   ├── cxo-skills/                each CXO's SKILL.md and persona (goes in ~/.claude/skills/)
│   ├── knowledge/cos-playbook.md  dispatch and context-management playbook
│   ├── state/                     role roster, each CXO's latest (template), situation-board (template)
│   ├── scripts/build-situation-board.py
│   └── tests/
├── four-agent-flow/               the PM, SA, PG and QA agents and three flow skills
├── dispatch-round/                dispatch-round skill (with risk_paths, check_ownership and cost-scan scripts and tests; eval/ holds the skill's own eval questions)
├── board/                         set progress board: sixteen-step kanban, flow chart, replay (a local service, see board/README.md)
├── ux-blackbox-trial/             blackbox and whitebox trial skill (with scaffold and audit scripts)
├── work-item-ops/                 work-item wrap-up skill (with work_item.py and tests)
├── handoff/                       HANDOFF file rules and template
├── keepwarm/                      cache keep-warm skill
├── LICENSE                        AGPL-3.0 (scope stated in the file header)
├── NOTICE.md                      the two kinds of content and their license scope
└── rules/                         testing, code-review, git-workflow and agents rules; development document templates; test-edit-guard hook; bin/ (test-timing, test-lock, ac-trace, stub-scan, find-polluter, with tests)
```

## Installing into your own Claude Code

> `four-agent-flow/`, `dispatch-round/`, `ux-blackbox-trial/` and `keepwarm/`, mentioned in steps 2 and 3 below, are not covered by the AGPL-3.0 license and are for reading only. Ask the original team before reusing them (see [License](#license)).

1. **Chief of staff**: copy `chief-of-staff/` to `~/daydreamdex/` (paths inside the files are written as `~/daydreamdex/`; to put it elsewhere, replace them all).
   - Put `cxo-skills/daydreamdex-*` in `~/.claude/skills/` and `agents/cxo-executor.md` in `~/.claude/agents/`.
   - Paste the content of `CLAUDE.cos-example.md` into `~/CLAUDE.md`.
   - Write your own `knowledge/direction.md` (business direction) and each `knowledge/{cxo}/` knowledge base. These are not included.
   - Try the board: `cd ~/daydreamdex && python3 scripts/build-situation-board.py --dry-run`. Tests: `python3 -m unittest tests/test_build_situation_board.py`.
2. **Four agents**: put `four-agent-flow/agents/*.md` in `~/.claude/agents/` and `four-agent-flow/skills/*` in `~/.claude/skills/`. Write a `PROJECT_PROFILE.md` in the project root (tech stack, test commands, where output goes, glossary).
3. **Dispatch rounds, blackbox trial, work-item wrap-up, handoff, keep-warm**: put each folder whole into `~/.claude/skills/`. Work-item wrap-up needs the `gh` CLI, logged in. `dispatch-round/scripts/risk_paths.py` can be linked as `~/bin/risk-paths` to use as a command.
4. **Rules**: put `rules/*.md` in `~/.claude/rules/common/`, `rules/templates/` in `~/.claude/templates/`, and `rules/hooks/test-edit-guard.sh` in `~/.claude/hooks/`, registered in `settings.json` as a PreToolUse hook (matcher `Write|Edit|NotebookEdit`). Needs `jq`.
   - Tools: `mkdir -p ~/bin && cp rules/bin/{test-timing,test-lock,ac-trace,stub-scan,find-polluter} ~/bin/ && chmod +x ~/bin/{test-timing,test-lock,ac-trace,stub-scan,find-polluter}` (`~/bin` must be on PATH; needs Python 3). `stub-scan` loads `test-lock` from the same folder, so keep the two together. The hook calls `~/bin/test-lock classify` to decide which files are tests. Without it, the hook falls back to its built-in rule and says so.
   - Tests: `cd rules/bin && uvx pytest -q tests/` tests the copies in the repo by default. To test installed versions, set `TEST_LOCK=~/bin/test-lock` and `STUB_SCAN=~/bin/stub-scan` (the `ac-trace` and `find-polluter` tests always use the repo copies). Hook test: `bash rules/hooks/tests/test-edit-guard.test.sh` (it points HOME at a temporary folder and calls the repo's `test-lock`).
   - Behaviour worth knowing: `test-lock` decides what is a test file from the path relative to the repo root only, and directory names are case-insensitive. Code and fixtures under `spec/` or `specs/` count as tests, but spec files such as OpenAPI or Swagger and documentation do not (the hook's fallback follows the same rule). `ac-trace` checks the trace table row by row; a range such as "AC1–AC8" does not count as a match. `find-polluter --error-exit 4,5` treats the test framework's "did not actually run" exit codes as errors, so they are not mistaken for clean.

## Which files are templates

- `chief-of-staff/state/cxo-context/*-latest.md` and `state/situation-board.md`: **the content is a fictional template**. The fields match the files in real use, and the entries use three public products as examples. The part of situation-board between BEGIN and END is generated by the script from the template data.
- `ux-blackbox-trial/assets/*.json`: example configuration.
- `rules/templates/`: development document and REVIEW.md templates.

## What is not included

Each CXO's knowledge base and the business direction document, decision history (archive), board meeting records, the file-write logging hook, the roster consistency script (`cxo-lint.py`), and several skills the workflow refers to: `grill-me`, `no-hallucination`, `spec-html`, `uat-report`, `challenge-round`, `writing-round`, `code-reviewer`, `test-runtime-review`, `ux-santoryu` (a UX methods knowledge base), plus the AI-feel tools `impeccable`, `unslop` and `zh-tw-humanizer`. Where the files mention them, follow the principle described in the text by hand. `product-design-harness`, used at the product gate, is a third-party skill (MIT). Its files are not included here; install it from the [original repo](https://github.com/cis2042/ux3-product-design-harness).

## Sources

**Dex's own work**
- The film mapping and the teaching content of this README, the chief of staff (`chief-of-staff/`), the progress board (`board/`), and the rules (`rules/`).
- Handoff (`handoff/`): the way of writing the handoff file is compiled by Dex from the handoff files of his own projects. The practice of "use a handoff file instead of resuming a conversation" draws on his team's experience at work.
- Work-item wrap-up (`work-item-ops/`): the concept comes from the team's work-item process. This is a general version written from scratch.

**Compiled from the team's toolkits at work**
- Four-agent flow (`four-agent-flow/`): the flow was designed by colleagues at work. This is the version Dex ported to a Python project and rewrote in his own words.
- Dispatch rounds (`dispatch-round/`), blackbox trial (`ux-blackbox-trial/`), keep-warm (`keepwarm/`): the methods are compiled from the team's toolkits at work. These are introductory versions Dex rewrote to explain his own workflow.

**Public material referenced**
- The hill-climb approach in `dispatch-round/references/hill-climb.md` draws on Felix Rieseberg's "Made by mechanical means". `rules/code-review.md` draws on Anthropic's "Solving code review at Anthropic". The walkthrough checklist in `ux-blackbox-trial` comes from Nielsen's ten heuristics.
- The product gate (greenlight meeting) uses [`product-design-harness`](https://github.com/cis2042/ux3-product-design-harness) (MIT). It is referenced and linked only; no files are copied.
- Brainstorming (story meeting) uses `brainstorming` from [`superpowers`](https://github.com/obra/superpowers). It is referenced and linked only; no files are copied.

## License

- **AGPL-3.0 (`LICENSE`, Copyright (C) 2026 DayDreamDex)**: applies only to Dex's own work: the mapping and teaching content of this README, `chief-of-staff/`, `handoff/`, `work-item-ops/`, `board/` (except `board/vendor/`), and `rules/` (except `rules/agents.md`).
- **Not covered by AGPL-3.0**: `four-agent-flow/`, `dispatch-round/`, `ux-blackbox-trial/`, `keepwarm/`. The content of these folders was adapted and rewritten by the author from his team's practice at work and is for reading only. Ask the original team before reusing it. Each folder has a `LICENSE-NOTICE.md`.
- Full details are in `NOTICE.md`.

Author: Dex (DayDreamDex)
