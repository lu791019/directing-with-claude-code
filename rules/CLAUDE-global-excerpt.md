<!-- 節錄：作者全域 ~/.claude/CLAUDE.md 的「開發流程文件」「superpowers 與主線的協調」「gsd、paul、opsx 與主線的協調」「反饋循環」四節。個人偏好、累積學習、私人工具路徑已移除。 -->

## 開發流程文件

接到開發任務時（小修復、小 bug、緊急修正除外，見第 7 點），依序產出三份文件（template 見 `templates/dev-workflow.md`）：
1. **實作前**：案子資料夾 `ai/spec/<案名>/` 產出 `implementation_plan.md` + `task.md`，等使用者確認
2. **實作中**：按 task.md 逐項執行，遵循反饋循環，逐步勾選完成
3. **收尾**：產出 `walkthrough.md`，並依 template §3 同步更新 PLAN.md + GUIDE.md
4. **持續**：需求/架構變更時也須同步更新（觸發條件見 template §3）
5. **交接**：寫或改 HANDOFF 前先讀 `handoff/SKILL.md`（讀者是決策者；寫什麼／不寫什麼；150 行或 25KB 或換階段就封存／開新檔；憑證只寫位置不寫值）
6. **讀交接**：新 session 開場用 `@HANDOFF.md` 帶入；使用者只用文字說「讀 HANDOFF」時，回覆前必須先打開全文，不可只憑檔名或記憶作答
7. **分輪派工與黑箱試跑**（所有開發的預設）：小修復（單檔、行為不變）照反饋循環直接做；其他開發先照 `dispatch-round` 零節分大小（要什麼還沒講清楚的先發想；大功能與新方向再過 [`product-design-harness`](https://github.com/cis2042/ux3-product-design-harness) 產品關卡；單檔新增、無外部副作用的中等功能走「中等・單檔」），小 bug 與緊急修正走輕案（案子資料夾一份檔取代上面三份文件），中等以上照該 skill 編排（主線編排與複驗、子代理實作、高風險的測試由另一個代理寫）；有新畫面或流程改動的，交件之前先跑 `ux-blackbox-trial`（值不值得跑照該 skill 的判準；純後端、小異動不跑，要記下理由），高、中級的檢查發現處理完才交件

## superpowers 與主線的協調（Dex 2026-12-02 定）

[superpowers](https://github.com/obra/superpowers)（第三方 skill 集，需自行安裝）每個視窗開場會注入「有 1% 可能適用就必須先叫 skill」。注入保留，照下表執行（它自己寫明使用者指示優先）。先分大小再對表：小修復（單檔、行為不變）直接做，不為它叫任何 skill。

| superpowers skill | 怎麼用 |
|---|---|
| brainstorming | 用。要什麼、為什麼還沒講清楚的新東西先跑；設計稿放案子資料夾 `design.md`，核准後接 `dispatch-round` 零節，不接 writing-plans |
| systematic-debugging | 用它的方法（先重現、找根因、一次驗一個假設）。紀錄寫 `sa/bug-analysis.md` 的固定小節；流程照輕案，重現測試由測試代理寫 |
| using-git-worktrees | 用。開新功能分支與平行輪 |
| writing-skills | 用。寫或改 skill 時；改完把 skill 同步進自己的設定 repo |
| dispatching-parallel-agents | 用來判斷能不能平行；怎麼派照 `dispatch-round` 三之一 |
| test-driven-development | 不另外叫，`testing.md` 的 Canon TDD 為準 |
| writing-plans、executing-plans、subagent-driven-development | 不另外叫，規劃輪、派工單、主線編排照 `dispatch-round` |
| requesting／receiving-code-review | 不另外叫，`code-review.md` 與 `dispatch-round` 四之二為準 |
| verification-before-completion | 不另外叫，下方反饋循環與 `dispatch-round` 四為準 |
| finishing-a-development-branch | 不另外叫，`dispatch-round` 五「分支收尾」為準 |

「不另外叫」的 skill，使用者點名時照用。

## gsd、paul、opsx 與主線的協調（Dex 2026-12-02 定）

gsd、paul、opsx 是三套公開的第三方指令集（需自行安裝）。三套指令都能直接叫（`/gsd:*`、`/paul:*`、`/opsx:*`）。使用者打了哪個就跑哪個；主線自己不主動選它們來取代 `dispatch-round` 的階段。每個指令的完整分類表沒有收錄。

| 主線階段 | 可以搭配的指令 |
|---|---|
| 發想 | `opsx:explore`、`paul:discuss` |
| 質詢 | `paul:assumptions`、`gsd:discuss-phase`、`gsd:list-phase-assumptions` |
| 計畫 | 盤點程式碼庫 `gsd:map-codebase`、研究 `paul:research`／`paul:discover`（這三個主線可主動用）；計畫文件 `opsx:ff`（或 `opsx:new`／`continue`）、`gsd:plan-phase`、`paul:plan`、`paul:audit` |
| 主線複驗 | `opsx:verify`（對單一 change 看情境有沒有測試） |
| 收尾 | 使用者親驗 `paul:verify`（或 `gsd:verify-work`）、對帳 `paul:unify`、大功能跨輪 `gsd:audit-milestone`、補修計畫 `paul:plan-fix` |
| 跨階段 | 除錯 `gsd:debug`（停在找出根因）、交接 `paul:handoff`、暫停續接 `gsd:pause-work`／`resume-work`、`paul:pause`／`resume` |

跑這些指令時照主線收口：
- **產物**：它們各自寫 `.planning/`、`.paul/`、`openspec/changes/`；定案的計畫、驗收條件、驗證結果要同步進案子資料夾 `ai/spec/<案名>/`，主線以案子資料夾為準。
- **延後項目**：它們的 todo、ISSUES 一律轉記到 `ai/backlog.md`，不留第二份清單。
- **commit**：gsd 的子代理和 `paul:pause`／`unify` 會自己 commit。主線編排的案子裡，改成主線複驗後才 commit；`paul:unify` 問要不要合併進 main 時一律不合併。
- **執行類**（`gsd:execute-phase`、`gsd:quick`、`paul:apply`、`opsx:apply`）：同一方寫測試又寫實作、沒有測試鎖。使用者點名時照跑，跑之前講一句它和主線差在哪；中等以上的案子建議改走 `dispatch-round` 的紅燈→實作。
- **路線圖、milestone、phase 這一層**（gsd、paul 各一組）：主線沒有這一層。要用就整個 repo 只選一套，預設 paul。
- opsx 要先在該 repo 跑過 `openspec init`。

## aixbdd、skillevol 與主線的協調

兩套都是第三方 skill 集（需自行安裝，本 repo 沒有收錄它們的檔案），只在使用者打指令時啟動；主線不主動選它們取代 `dispatch-round`、`pm-flow`／`sa-flow`／`qa-flow`。

| 套件 | 指令 | 怎麼用 |
|---|---|---|
| [aixbdd](https://github.com/Waterball-Software-Academy/aixbdd)（Apache-2.0） | `/specify`→`/clarify-over-specs`→`/spec-by-example`→`/ui-plan`｜`/technical-research`→`/system-analysis`→`/dsl-refine`→`/tasks`→`/implement` | 整條自成一套，產物寫 `specs/plans/`、`specs/truth/`。整個 repo 只選一套需求鏈：用了它就不再跑 pm／sa-flow。`/implement` 做完會問要不要 commit，主線編排的案子改成主線複驗後才 commit；定案的驗收條件同步進 `ai/spec/<案名>/` |
| [skillevol](https://github.com/Waterball-Software-Academy/skillevol) | `/skillevol-loop`（入口）、`/skillevol-define-evals`、`/skillevol-run-eval`、`/skillevol-run-benchmark` | 替 skill 寫測驗題（`eval/dev`、`eval/holdout`），先看到答錯再改 skill。本 repo 的 `dispatch-round/eval/` 是照它的格式寫的第一題 |

## 反饋循環（Feedback Loop）— 每次開發任務必須遵守

每次撰寫或修改程式碼後，必須完成以下驗證循環，直到所有檢查通過為止：

1. **執行**：執行你寫的程式碼，確認它能正常運作
2. **測試**：運行專案的測試套件（偵測並使用專案的測試框架）；用 `test-timing run` 包起來跑（受影響測試用 `--layer L1`，全量用 `--layer L2`），印出 SLOW 就先跑 `test-runtime-review`（兩個工具本 repo 未收錄，見 `testing.md`）
3. **檢查**：執行 linter / type checker，確認無錯誤
4. **修復**：如果上述任一步驟失敗，修復問題後回到步驟 1
5. **完成**：所有步驟通過後才能視為任務完成

### 規則
- 不要跳過驗證步驟，即使你「確定」程式碼是正確的
- 測試失敗時，閱讀錯誤訊息、理解根因、修復後重跑
- 如果專案沒有現成測試，先為你修改的功能寫測試再驗證
- commit 前必須確保所有測試通過
- 動手前定風險等級與驗收條件（Given/When/Then，至少一條邊界情境），測試深度依等級走，細則見 `testing.md`
- 修 bug 先寫能重現它的測試再修，測試永久留下；寫程式的 agent 不改測試（派工標 `TESTS=locked`，派出前主線 `test-lock lock`、複驗時 `test-lock unlock` 對帳）
- 回報不只給通過率：失敗項要標風險等級，驗收條件逐條附證據
