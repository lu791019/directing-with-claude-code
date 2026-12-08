# directing-with-claude-code：用導電影的方式寫程式

[English](README.md) | **繁體中文**

這是 Dex（DayDreamDex）日常用 Claude Code 工作的一整套做法：一位「幕僚長」負責派工，四個角色接力開發，主線負責分輪派工與複驗，找 AI 測試員試用畫面，確認後回報工單交件；中途要離開就保溫，要換手就寫交接檔。

給 AI 的指令維持原本的工程語言（PM、SA、SDD、BDD、Given/When/Then），因為那是 AI 聽得懂、執行力最好的說法。我們只在旁邊加一層「這一步在拍電影是哪個步驟」，讓沒有程式背景的人也跟得上。

這個 repo 有兩類內容：一類是 Dex 自己做的（AGPL-3.0 授權）；另一類由公司團隊的做法調整、重寫而成，用來說明整套工作流程，不在 AGPL-3.0 授權範圍內。哪些屬於哪一類，見文末〈授權〉與 `NOTICE.md`。

> 先寫劇本 → 再畫分鏡 → 開拍 → 每天看樣片 → 重拍修正 → 剪輯上映

## 工程步驟 ↔ 拍電影

| 工程流程 | 拍電影對照 |
|---|---|
| 需求還不清楚時先發想（brainstorming） | 故事發想會議（Story Meeting） |
| 決定要不要做（產品關卡） | 綠燈會議（Greenlight） |
| 分大小 | 定製作規模（短片、單集、長片） |
| 定義需求／規格（SDD） | 劇本大綱（Treatment） |
| 寫情境驗收（BDD） | 分鏡腳本（Storyboard） |
| 規劃專案架構 | 場景搭建＋美術設計 |
| 切小任務、逐步實作 | 一幕一幕拍（Scene by Scene） |
| 先寫好的測試設成唯讀（測試鎖 test-lock） | 鎖定劇本（Locked Script）：開拍後演員不能自己改台詞 |
| 測試／驗收 | 試片（Screening） |
| AI 感檢查（畫面與文字） | 調光與字幕校對（Color & Subtitle Pass） |
| Debug／修正 | 重拍（Reshoot） |
| 重構／整理 | 剪輯（Editing） |
| Release／文件 | 上映＋觀眾指南（Press Kit） |

## 每一塊在劇組裡是哪個位置

| 資料夾 | 做什麼 | 劇組裡的位置 |
|---|---|---|
| [`chief-of-staff/`](chief-of-staff/) | 幕僚長（CoS）判斷意圖，派給對應的 CXO（行銷、產品、教學、技術…）；各 CXO 的現況寫回固定格式的 context 檔，再自動彙整成一張全局看板 | 製片統籌：排通告、分派各組；/board 是製作會議 |
| [`four-agent-flow/`](four-agent-flow/) | PM → SA → PG → QA 四個代理接力，從需求文件走到測試報告 | PM＝劇本大綱與分鏡腳本；SA＝場景搭建＋美術設計；PG＝一幕一幕拍；QA＝試片 |
| [`dispatch-round/`](dispatch-round/) | 需求不清先發想；主線分大小、大功能先過產品關卡，再寫派工單、子代理一輪做一件事；實作前鎖住測試，主線自己跑建置與測試複驗，結論另派代理專門推翻 | 發想＝故事發想會議；分大小＝定製作規模；產品關卡＝綠燈會議；派工單＝拍攝通告；測試鎖＝鎖定劇本；主線複驗＝看樣片；修正輪＝重拍；對抗輪＝專挑穿幫鏡頭的人 |
| [`ux-blackbox-trial/`](ux-blackbox-trial/) | 派多位 AI 測試員照任務操作畫面，白箱檢查員對照規範，協調窗逐條核對後出報告 | 試片：找沒讀過劇本的人先看；雛形關＝毛片試映 |
| [`work-item-ops/`](work-item-ops/) | 案子做完：工單留言說明、指派回負責人、改成待驗收；先預覽再寫入 | 殺青回報：這場拍完向製片回報、交回通告單 |
| [`handoff/`](handoff/) | HANDOFF 交接檔：一句話現況、等你拍板、下一步、坑；太長或換階段就封存、開新檔；新 session 用 `@HANDOFF.md` 帶入 | 場記交班：場記表記下這場拍到哪、哪顆鏡頭 OK，隔天接著拍 |
| [`keepwarm/`](keepwarm/) | 派背景代理或離開 1～8 小時時，定時喚醒主線，讓 prompt cache 不過期 | 待機不熄燈：收工前燈光、攝影機保持熱機 |
| [`board/`](board/) | 片場進度板：每個案子一張卡片，走到十六步的第幾步由案子資料夾算出來；每張卡可開一個終端機；流程圖視角畫出各種大小要走的路與重拍回頭線 | 通告板：每場戲拍到哪、哪場要重拍，一眼看到 |
| [`rules/`](rules/) | 風險分級、測試、code review、git 慣例、開發文件範本、擋住「改測試換綠燈」的 hook；`rules/bin/` 五個小工具：測試計時 `test-timing`、測試鎖 `test-lock`、AC 追溯 `ac-trace`、接線檢查 `stub-scan`、找出留下髒狀態的測試 `find-polluter` | 拍攝規範；測試鎖＝鎖定劇本；AC 追溯＝對分鏡表逐格點名；接線檢查＝確認道具不是紙糊的 |
| [web-style-recipes](https://github.com/lu791019/web-style-recipes)（另一個公開 repo） | 實驗型互動首頁的風格配方 | 美術設計的參考本 |

## 一次派工怎麼走

```mermaid
flowchart LR
  A[Dex 提需求] --> B[幕僚長判斷意圖<br/>製片統籌]
  B -->|單一領域| C[cxo-executor<br/>CXO=代號]
  B -->|開發任務、需求清楚| S[分大小<br/>定製作規模]
  B -->|開發任務、要什麼還沒講清楚| IDEA[發想 design.md<br/>故事發想會議]
  IDEA --> S
  S -->|大功能、新方向| GL{綠燈會議<br/>產品關卡}
  GL -->|繼續| D[PM → SA<br/>劇本與分鏡]
  GL -.->|先試拍一場| T[試拍一場<br/>雛形＋黑箱雛形關]
  T -.->|再回關卡| GL
  GL -.->|停下重想| IDEA
  S -->|其他| D
  D --> E[分輪派工<br/>QA 紅燈 → test-lock 鎖測試 → PG 轉綠<br/>鎖定劇本、一幕一幕拍]
  E --> F[主線複驗＋解鎖對帳<br/>看樣片]
  F -->|紅| E
  F --> AIC[AI 感檢查<br/>調光與字幕校對]
  AIC -->|模板感、AI 腔| E
  AIC --> G[黑白箱試用<br/>試片]
  G -->|高、中級發現| E
  G --> H[commit 交件、工單回報<br/>殺青回報]
  H --> J[上映]
  C --> I[CoS 更新 latest<br/>重產 situation-board]
  H --> I
  E -.->|要離開或等背景代理| K[keepwarm<br/>待機不熄燈]
  E -.->|換視窗或換人| L[handoff<br/>場記交班]
  L -.-> E
```

文字版：

1. Dex 說要做什麼。幕僚長看意圖：單一領域的產出派 `cxo-executor`（prompt 第一行 `CXO=cmo` 這類代號）；只是討論就載入對應的 CXO skill；跨領域開 `/board`。
2. 開發任務如果「要什麼、為什麼」還沒講清楚，先開故事發想會議：用 [`superpowers`](https://github.com/obra/superpowers) 的 `brainstorming`（第三方 skill）讀現況、一次問一題、列兩三個做法，寫成 `design.md` 給 Dex 核准。需求已經清楚的直接下一步。
3. 再分大小（小修復、小 bug、中等功能、中等・單檔、大功能、緊急修正）。大功能、新方向先開綠燈會議：用 [`product-design-harness`](https://github.com/cis2042/ux3-product-design-harness)（第三方 skill，MIT）從用戶、證據、商業三條線各審，最弱那條決定結果——繼續／先試拍一場（只做一個雛形或一次查證）／停下重想（回到發想）。其他大小不開。
4. 開發任務走 PM → SA：需求文件 → 事件風暴 → 質詢輪 → Gherkin → 對到真實專案結構的技術規格。PM／SA／PG／QA 各在主線哪個階段，見 `dispatch-round` 零節的角色鏈表。計畫定稿前跑 `ac-trace`，確認每條驗收條件都對到任務與測試。發想、質詢、計畫、收尾這幾段也可以搭配 gsd、paul、opsx 的指令（第三方，對照表在 `rules/CLAUDE-global-excerpt.md`），產物一律收回案子資料夾、commit 仍由主線做。
5. 主線照 `dispatch-round` 分輪派工：QA 先寫會紅的測試，派 PG 之前主線跑 `test-lock lock` 把測試檔設成唯讀（鎖定劇本），PG 只負責讓它轉綠（派工單第一行 `TESTS=locked`，hook 擋住改測試）；交件後 `test-lock unlock <封條>` 對帳，測試檔被動過就退回。
6. 每輪主線自己跑建置與測試，不採信代理自報，並跑 `stub-scan` 做接線檢查（空殼、沒人引用的新檔、計畫列了卻不存在的檔）。會被後面依賴的結論，另派一個代理專門推翻。獨立審查的「重要」發現，主線先重現、判真假再派修；中等功能審查 1 輪、修正後主線複驗，高風險才多輪、上限 3 輪；每筆裁決記進 `ledger.md`，暫緩的項目記進 `ai/backlog.md`。
7. 有新畫面或給人看的文字，先做 AI 感檢查（調光與字幕校對）：畫面用 `impeccable` 找模板感、`unslop` 修，長文用 `zh-tw-humanizer`。
8. 有新畫面或流程改動，交件前跑 `ux-blackbox-trial`；高、中級發現處理完才交。
9. 交件時用 `work-item-ops` 在工單留言、指派回負責人、改成待驗收（先預覽，同意才寫入）。
10. 代理回報後，幕僚長更新該 CXO 的 `*-latest.md`，跑 `scripts/build-situation-board.py` 重產全局看板。

過程中：要離開一段時間或在等背景代理，開 `keepwarm`；要換視窗、換人或換階段，寫 `handoff` 交接檔，下一個 session 用 `@HANDOFF.md` 帶入接著做。

## 給 AI 的七條指令（原文不改，旁邊是拍電影對照）

| # | 工程指令 | 拍電影對照 | 白話 |
|---|---|---|---|
| 1 | 你是我的資深工程師／架構師。你必須先讀完 docs 裡的規格和情境文件，才能開始開發。任何不確定都要先問，不准腦補。 | 讀本（table read，開拍前全體演員圍著把劇本讀過一遍）＋拍攝規範 | 不要 AI 即興演出，先把劇本讀完才准進片場。 |
| 2 | 先建立專案結構、基本頁面／路由、主要模組骨架。先產出可跑的第一版，不用一次做到所有細節。 | 搭景＋試拍 | 先把攝影棚搭好，看到能動的雛形，再補細節。 |
| 3 | 我們只做這個任務。請你只完成範圍內的內容，並確保可驗收，不要順便改其它地方。 | 今天只拍第 3 幕，不准加拍支線 | 通告只寫這一幕，拍完就收工，不擅自加戲。 |
| 4 | 請根據 BDD 的 Given/When/Then 情境，為這個功能補上對應的測試或驗收方式，確保情境能通過。 | 試片規格：觀眾在這一幕要看到什麼 | 不是「差不多」，是要符合分鏡的畫面。 |
| 5 | 這是我目前遇到的錯誤／現象（貼上）。請分析原因並提出最小修改修復，不要重寫整個系統。 | 導演筆記：重拍局部鏡頭 | 只補拍那個鏡頭，不把整場戲推倒重來。 |
| 6 | 請重構這段程式碼，提高可讀性與可維護性，但不能改變任何外部行為與功能結果。 | 剪輯：節奏更順，故事不能變 | 剪得更漂亮，不是改劇情。 |
| 7 | 請為這個專案補上 README，包含：如何啟動、如何使用、主要功能、限制、驗收方式。 | 觀眾指南＋新聞資料包 | 第一次看到的人也知道怎麼用、怎麼驗收。 |

## 目錄

```
.
├── chief-of-staff/
│   ├── CLAUDE.cos-example.md      幕僚長規則（貼進你的 CLAUDE.md）
│   ├── agents/cxo-executor.md     CXO 執行者（放 ~/.claude/agents/）
│   ├── cxo-skills/                各 CXO 的 SKILL.md 與 persona（放 ~/.claude/skills/）
│   ├── knowledge/cos-playbook.md  派工與 context 管理手冊
│   ├── state/                     角色名冊、各 CXO 的 latest（範本）、situation-board（範本）
│   ├── scripts/build-situation-board.py
│   └── tests/
├── four-agent-flow/               PM／SA／PG／QA 四代理與三份流程 skill
├── dispatch-round/                分輪派工 skill（含 risk_paths、check_ownership、cost-scan 腳本與測試；eval/ 是 skill 自己的測驗題）
├── board/                         片場進度板：十六步流程看板、流程圖、回顧播放（本機服務，見 board/README.md）
├── ux-blackbox-trial/             黑白箱試用 skill（含 scaffold、audit 腳本）
├── work-item-ops/                 工單收尾 skill（含 work_item.py 與測試）
├── handoff/                       HANDOFF 交接檔規則與範本
├── keepwarm/                      快取保溫 skill
├── LICENSE                        AGPL-3.0（適用範圍見檔頭）
├── NOTICE.md                      兩類內容與授權範圍
└── rules/                         testing、code-review、git-workflow、agents 規則；開發文件範本；test-edit-guard hook；bin/（test-timing、test-lock、ac-trace、stub-scan、find-polluter，含測試）
```

## 怎麼裝到自己的 Claude Code

> 下面第 2、3 步提到的 `four-agent-flow/`、`dispatch-round/`、`ux-blackbox-trial/`、`keepwarm/` 不在 AGPL-3.0 授權範圍內，僅供閱讀參考；要再利用請先取得原團隊同意（見〈授權〉）。

1. **幕僚長**：把 `chief-of-staff/` 複製成 `~/daydreamdex/`（檔案裡的路徑都寫 `~/daydreamdex/`，要放別處就整批取代）。
   - `cxo-skills/daydreamdex-*` 放進 `~/.claude/skills/`，`agents/cxo-executor.md` 放進 `~/.claude/agents/`。
   - `CLAUDE.cos-example.md` 的內容貼進 `~/CLAUDE.md`。
   - 自己補 `knowledge/direction.md`（事業方向）與各 `knowledge/{cxo}/` 知識庫，這些沒有收錄。
   - 試跑看板：`cd ~/daydreamdex && python3 scripts/build-situation-board.py --dry-run`；測試：`python3 -m unittest tests/test_build_situation_board.py`。
2. **四代理**：`four-agent-flow/agents/*.md` 放 `~/.claude/agents/`，`four-agent-flow/skills/*` 放 `~/.claude/skills/`。專案根目錄寫一份 `PROJECT_PROFILE.md`（技術棧、測試指令、產物放哪、名詞表）。
3. **分輪派工、黑白箱試用、工單收尾、交接、保溫**：各自整個資料夾放 `~/.claude/skills/`。工單收尾需要 `gh` CLI 並已登入。`dispatch-round/scripts/risk_paths.py` 可以連到 `~/bin/risk-paths` 當指令用。
4. **規則**：`rules/*.md` 放 `~/.claude/rules/common/`；`rules/templates/` 放 `~/.claude/templates/`；`rules/hooks/test-edit-guard.sh` 放 `~/.claude/hooks/`，並在 `settings.json` 掛成 PreToolUse（matcher `Write|Edit|NotebookEdit`）。需要 `jq`。
   - 小工具：`mkdir -p ~/bin && cp rules/bin/{test-timing,test-lock,ac-trace,stub-scan,find-polluter} ~/bin/ && chmod +x ~/bin/{test-timing,test-lock,ac-trace,stub-scan,find-polluter}`（`~/bin` 要在 PATH 裡；需要 Python 3）。`stub-scan` 會載入同資料夾的 `test-lock`，兩個要放在一起。hook 會呼叫 `~/bin/test-lock classify` 判斷哪些是測試檔，沒裝時退回 hook 內建的判定並出聲。
   - 測試：`cd rules/bin && uvx pytest -q tests/`，預設測 repo 內的副本；要測已安裝的版本，設環境變數 `TEST_LOCK=~/bin/test-lock`、`STUB_SCAN=~/bin/stub-scan`（`ac-trace`、`find-polluter` 的測試固定測 repo 內副本）。hook 測試：`bash rules/hooks/tests/test-edit-guard.test.sh`（測試時把 HOME 指到暫存資料夾，呼叫的是 repo 內的 `test-lock`）。
   - 幾個行為重點：`test-lock` 判斷測試檔時只看 repo 根以下的相對路徑、目錄名不分大小寫；`spec/`、`specs/` 底下的程式與 fixture 算測試，但 OpenAPI／Swagger 這類規格檔與說明文件不算（hook 沒裝 test-lock 時的備援判定也照同一套）。`ac-trace` 會逐列檢查追溯表，範圍寫法（「AC1～AC8」）不算對到。`find-polluter --error-exit 4,5` 可把測試框架「沒真的跑」的結束碼當錯誤，不誤判成乾淨。

## 哪些是範本

- `chief-of-staff/state/cxo-context/*-latest.md` 與 `state/situation-board.md`：**內容是虛構的範本**，欄位與真實使用的檔一樣，條目用練功房、散場誌、部落格三個公開產品舉例。situation-board 的 BEGIN／END 之間是腳本用範本資料產生的。
- `ux-blackbox-trial/assets/*.json`：範例設定。
- `rules/templates/`：開發文件與 REVIEW.md 範本。

## 沒有收錄的

各 CXO 的知識庫與事業方向文件、決策歷史（archive）、董事會紀錄、檔案寫入紀錄 hook、名冊一致性檢查腳本（`cxo-lint.py`），以及流程裡引用的 `grill-me`、`no-hallucination`、`spec-html`、`uat-report`、`challenge-round`、`writing-round`、`code-reviewer`、`test-runtime-review`、`ux-santoryu`（UX 方法知識庫）等 skill、`test-timing` 計時工具，以及 AI 感檢查用的 `impeccable`、`unslop`、`zh-tw-humanizer`。檔案裡提到它們時，照文字描述的原則手動做即可。產品關卡用的 `product-design-harness` 是第三方 skill（MIT），這裡沒有收錄它的檔案，要用請到 [原 repo](https://github.com/cis2042/ux3-product-design-harness) 安裝。

## 出處

**Dex 自己做的**
- 拍電影對照與本 README 的教學內容、幕僚長（`chief-of-staff/`）、規則（`rules/`）。
- 交接（`handoff/`）：交接檔的寫法是 Dex 從自己多個專案的交接檔整理出來的；「用交接檔取代續接對話」的做法參考了工作上團隊的經驗。
- 工單收尾（`work-item-ops/`）：概念來自團隊的工單流程，這裡是重新寫的通用版。

**整理自工作上團隊的工具包**
- 四代理流程（`four-agent-flow/`）：流程構想來自工作上同事的設計，這裡是 Dex 移植到 Python 專案後、用自己的說法重寫的版本。
- 分輪派工（`dispatch-round/`）、黑白箱試用（`ux-blackbox-trial/`）、保溫（`keepwarm/`）：方法整理自工作上團隊的工具包，這裡是 Dex 為了說明自己的工作流程而重寫的介紹版。

**引用的公開資料**
- `dispatch-round/references/hill-climb.md` 的爬分做法參考 Felix Rieseberg〈Made by mechanical means〉；`rules/code-review.md` 參考 Anthropic〈Solving code review at Anthropic〉；`ux-blackbox-trial` 的走查清單來自 Nielsen 十項啟發式。
- 產品關卡（綠燈會議）用的是 [`product-design-harness`](https://github.com/cis2042/ux3-product-design-harness)（MIT），只引用與連結，未複製檔案。
- 發想（故事發想會議）用的是 [`superpowers`](https://github.com/obra/superpowers) 的 `brainstorming`，只引用與連結，未複製檔案。

## 授權

- **AGPL-3.0（`LICENSE`，Copyright (C) 2026 DayDreamDex）**：只適用於 Dex 自己做的部分——本 README 的對照與教學、`chief-of-staff/`、`handoff/`、`work-item-ops/`、`rules/`（`rules/agents.md` 除外）。
- **不在 AGPL-3.0 範圍內**：`four-agent-flow/`、`dispatch-round/`、`ux-blackbox-trial/`、`keepwarm/`。這些資料夾的內容由作者參考公司團隊的做法調整、重寫而成，僅供閱讀參考；要再利用請先取得原團隊同意。各資料夾附 `LICENSE-NOTICE.md`。
- 完整說明見 `NOTICE.md`。

作者：Dex（DayDreamDex）
