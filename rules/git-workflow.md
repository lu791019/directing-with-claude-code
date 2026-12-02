# Git Workflow

## Commit Message Format
```
<type>: <description>

<optional body>
```

Types: feat, fix, refactor, docs, test, chore, perf, ci. Scope is optional: `fix(api): …`. Footer links the issue when there is one: `Closes #123`.

## Branch Naming
`<type>/<short-description>` (`feat/invoice-export`, `fix/null-refund`); put the ticket id first when one exists (`fix/BUG-456-null-refund`).

## Pull Request Workflow

When creating PRs:
1. Analyze full commit history (not just latest commit)
2. Use `git diff [base-branch]...HEAD` to see all changes
3. PR title follows the commit format; body has `## Summary`, `## Changes`, `## Testing` (what was run, with results)
4. Include test plan with TODOs
5. Push with `-u` flag if new branch

> The author's step-by-step `git-workflow` skill (with a message validator) is not included in this repo.
> For the full development process (sizing, TDD, review) before git operations, see `dispatch-round/SKILL.md`.
