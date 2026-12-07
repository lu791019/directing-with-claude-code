# NOTICE

這個 repo 有兩類內容，授權不同。

## 一、作者自己做的（AGPL-3.0，見 `LICENSE`）

- `README.md` 的拍電影對照與教學內容
- `chief-of-staff/`：幕僚長與 CXO 組織
- `handoff/`：交接檔的寫法由作者從自己多個專案的交接檔整理；「用交接檔取代續接對話」的做法參考了工作上團隊的經驗
- `work-item-ops/`：概念來自團隊的工單流程，程式與文字是重新寫的通用版
- `board/`：片場進度板（`board/vendor/` 除外）
- `rules/`：風險分級、測試、code review、git 慣例規則、開發文件範本、test-edit-guard hook、`rules/bin/` 的五個工具 `test-timing`（測試計時）、`test-lock`（測試鎖）、`ac-trace`（AC 追溯）、`stub-scan`（接線檢查）、`find-polluter`（找汙染狀態的測試）（含測試）（`rules/agents.md` 除外）

## 二、由公司團隊的做法調整而來（不在 AGPL-3.0 授權範圍內）

- `four-agent-flow/`
- `dispatch-round/`
- `ux-blackbox-trial/`
- `keepwarm/`

這些資料夾的內容由作者參考公司團隊的做法調整、重寫而成，用來說明作者自己的工作流程，僅供閱讀參考，不在本 repo 的 AGPL-3.0 授權範圍內；要再利用請先取得原團隊同意。各資料夾另附 `LICENSE-NOTICE.md`。

## 其他

- `rules/agents.md`、`rules/testing.md`、`rules/code-review.md`、`rules/git-workflow.md`：底稿來自開源專案 everything-claude-code（MIT License，Copyright (c) 2026 Affaan Mustafa）的 `rules/common/`。`agents.md` 由作者改寫成代理清單並改指向 `dispatch-round`；`testing.md`、`code-review.md` 由作者大幅改寫（風險分級、測試鎖定、回報格式、收斂上限、接線檢查、backlog）；`git-workflow.md` 小幅改寫（分支命名、PR 內文）。原專案的 MIT 授權聲明適用於這些檔案中沿用的部分。
- 引用的第三方 skill：`product-design-harness`（MIT License，https://github.com/cis2042/ux3-product-design-harness）。本 repo 只在 `README.md`、`dispatch-round/SKILL.md`、`rules/CLAUDE-global-excerpt.md` 與 CPO persona 裡提到並連結它，沒有複製它的任何檔案；要用請到原 repo 安裝。
- 引用的第三方 skill 集：`superpowers`（MIT License，https://github.com/obra/superpowers）。本 repo 只在 `README.md`、`dispatch-round/SKILL.md`、`rules/CLAUDE-global-excerpt.md` 裡提到並連結它（發想用的 `brainstorming` 與對照表），沒有複製它的任何檔案；要用請到原 repo 安裝。
- 引用的第三方指令集：`gsd`、`paul`、`opsx`（OpenSpec）。本 repo 只在 `rules/CLAUDE-global-excerpt.md` 與 `dispatch-round/SKILL.md` 提到它們的名稱與指令名，說明可以搭配主線的哪個階段，沒有複製它們的任何檔案；要用請到各自的原專案安裝。
- 改寫自第三方的提示：`dispatch-round/references/review-lenses.md` 的兩份審查派工單，改寫自 BMAD-METHOD（MIT License，Copyright (c) 2025 BMad Code, LLC，https://github.com/bmad-code-org/BMAD-METHOD）的 Intent Alignment Auditor 與 verification-gap 審查提示，中文濃縮並加了兩條。`dispatch-round/SKILL.md` 三之三（無人值守時等代理回來）、六（先查再問）的想法也來自同一專案，條文是重新寫的。原專案的 MIT 授權聲明適用於沿用的部分。
- `board/vendor/`：xterm.js（MIT License，授權全文在 `board/vendor/LICENSE`），原樣收錄。
- `board/explore/activity.js` 讀寫的 `.activity` 語法來自 AIBDD 的活動流程 DSL（zenbuapps/zenbu-powers 的 `aibdd-form-activity`）；這裡只照語法規格自己寫了解析與排版，沒有複製它的任何檔案。
- 引用的第三方 skill 集：`aixbdd`（Apache-2.0，https://github.com/Waterball-Software-Academy/aixbdd）與 `skillevol`（https://github.com/Waterball-Software-Academy/skillevol）。本 repo 只在 `rules/CLAUDE-global-excerpt.md` 提到名稱與指令名；`dispatch-round/SKILL.md` 測試清單的「一條測試一個動作」參考了 aixbdd 的寫法，`dispatch-round/eval/` 照 skillevol 的測驗題格式自己寫，都沒有複製它們的檔案。
- 引用的第三方服務：CodeRabbit CLI（`dispatch-round/SKILL.md`、`rules/code-review.md` 提到怎麼加跑），需自行安裝與登入。
- 引用的公開文章：Felix Rieseberg〈Made by mechanical means〉、Anthropic〈Solving code review at Anthropic〉、Nielsen 十項啟發式。
