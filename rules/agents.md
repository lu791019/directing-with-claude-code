# Agent Orchestration

When to dispatch, briefs, model tiers and parallel rules live in the `dispatch-round` skill (§0 sizing, §1 what to dispatch, §2 brief template, §3 models, §3-1 parallel). This file only lists the agents that exist.

| Agent (`subagent_type`) | Use for |
|---|---|
| `pm-expert`／`sa-expert`／`pg-expert`／`qa-expert` | Role chain: requirements → technical Gherkin → implementation → tests (pm／sa／qa-flow; `four-agent-flow/`) |
| `cxo-executor` | Chief-of-staff CXO output (first line `CXO=<code>`; `chief-of-staff/`) |
| `Explore` | Read-only fan-out search |
| `Plan` | Implementation plans and trade-offs |
| `general-purpose` | Implementation, test, review and adversarial rounds briefed per dispatch-round; reviewers always get a fresh context (§4-2) |

Add your own domain agents to this table.

Complex problems may use split-role subagents for several perspectives (facts, senior engineer, security, consistency, redundancy); how many run at once is capped by your quota and dispatch-round §3-1.
