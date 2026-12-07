// 內容出處：motion/對照表-v2.md（技術欄取自 2026-12-02 技術版流程報告）。
const STEPS = [
  { n: 1, eng: '提需求', film: '提案', who: 'Dex', crew: '導演',
    how: '一句話交辦', out: '需求', gate: '—', cmd: '講需求', method: '', ext: '' },
  { n: 2, eng: '幕僚長分派', film: '製片統籌排通告', who: 'CoS 幕僚長', crew: '製片統籌',
    how: '對調度表判意圖。內容、產品、定價派 cxo-executor（首行 CXO=cmo 等）；開發走主線。跨兩個領域開 Agent Team，一次只跑一位。',
    out: '{cxo}-latest.md；回報三段，各標［已驗證］［完成未驗證］［卡住］', gate: 'cxo-write-guard hook 記每筆寫入；休眠角色先問導演',
    cmd: '幕僚長判斷並派遣', method: '', ext: '' },
  { n: 3, eng: '發想', film: '故事發想會議', who: '主線＋Dex', crew: '副導＋導演',
    how: 'superpowers:brainstorming：先讀現況，一次問一題，列兩三個做法。', out: 'design.md', gate: 'Dex 核准才往下',
    cmd: '跑 brainstorming，核准 design.md', method: '', ext: 'opsx:explore、paul:discuss' },
  { n: 4, eng: '分大小', film: '定製作規模', who: '主線', crew: '副導',
    how: '分輪派工：六種大小；risk-paths --files <要動的檔> 判風險。', out: '大小與風險等級，寫進計畫', gate: 'exit 3＝高風險，計畫不得調低',
    cmd: '定大小、跑 risk-paths', method: '', ext: '' },
  { n: 5, eng: '產品關卡', film: '綠燈會議', who: '主線；要重想回產品長', crew: '片廠',
    how: 'product-design-harness：用戶、證據、商業三條線各審，取最差那條。', out: 'product-gate.json（continue／verify／stop_reframe）', gate: 'check_review.py 驗格式；不是 continue 不能往下',
    cmd: '跑產品關卡，取得 continue', method: '', ext: '' },
  { n: 6, eng: '質詢拍板', film: '讀本', who: 'PM（pm-flow、pm-expert）', crew: '編劇',
    how: 'pm-flow：事件風暴 → grill-me 決策樹八分支（查得到的不問、每題附建議）→ 業務版 Gherkin。dev-workflow 管角色鏈交接。',
    out: 'pm/grill-{主題}.md', gate: '每個分支都要是已拍板／已查證／已轉單',
    cmd: '跑 grill-me，逐題拍板', method: 'SDD 規格先行；BDD 業務版 Gherkin', ext: 'paul:assumptions、gsd:discuss-phase' },
  { n: 7, eng: '計畫與規格', film: '劇本與分鏡', who: 'SA（sa-flow、sa-expert）＋對抗代理', crew: '美術與分鏡',
    how: 'sa-flow：技術對照表 → 技術版 Gherkin、測試骨架；驗收條件追溯表、檔案地圖附行號；另派代理推翻設計。',
    out: 'implementation_plan.md、task.md、sa/', gate: 'ac-trace exit 0；禁用字句 grep 0 命中',
    cmd: '寫計畫，過 ac-trace 與對抗輪', method: 'SDD 計畫文件；BDD 技術版 Gherkin', ext: 'gsd:map-codebase、paul:research、opsx:ff、gsd:plan-phase、paul:plan' },
  { n: 8, eng: '測試先寫紅燈', film: '先定試片規格', who: 'QA（qa-flow、qa-expert）', crew: '試片組',
    how: 'Canon TDD：照核准的測試清單寫，確認紅的原因是功能不存在。', out: '入庫的紅燈測試', gate: 'import 錯不算紅；不由實作者寫',
    cmd: '派測試代理寫紅燈', method: 'TDD 紅燈', ext: '' },
  { n: 9, eng: '鎖測試', film: '鎖定劇本', who: '主線', crew: '副導、場記',
    how: 'test-lock lock：測試檔唯讀並記雜湊，封條留在主線；test-edit-guard hook 擋 Write／Edit。', out: 'seal=…', gate: '檔案權限＋雜湊對帳＋hook',
    cmd: 'test-lock lock', method: 'TDD 的防作弊', ext: '' },
  { n: 10, eng: '實作轉綠', film: '一幕一幕拍', who: 'PG（pg-expert、impl-backend／frontend）', crew: '拍攝組',
    how: '派工單首行 TESTS=locked，附檔案集與行號錨點；同一指令連紅 3 次或工具呼叫 100 次就停。', out: '產品碼；回報首行 DONE／DONE_WITH_CONCERNS／NEEDS_CONTEXT／BLOCKED', gate: '子代理不 commit',
    cmd: '派實作代理轉綠', method: 'TDD 轉綠', ext: '' },
  { n: 11, eng: '主線複驗', film: '看樣片', who: '主線', crew: '導演親自看',
    how: '18 項：自己跑建置與測試（test-timing）、test-lock unlock <seal> 對帳、突變抽驗、stub-scan 接線檢查。', out: 'ledger.md、commit', gate: 'unlock exit 3 退回；不採信代理自報的數字',
    cmd: 'test-lock unlock、跑複驗 18 項', method: '', ext: 'opsx:verify' },
  { n: 12, eng: '獨立審查', film: '專挑穿幫鏡頭的人', who: '審查代理（全新 context）', crew: '挑穿幫的人',
    how: '只給 repo、base／head SHA、意圖、REVIEW.md；首行「發現 N 則：重要／小意見／既有」；重要的先重現再派修。', out: '審查報告、ai/backlog.md', gate: '最多 3 輪，還有重要就停下重想',
    cmd: '派獨立審查，重要＝0', method: '', ext: '' },
  { n: 13, eng: 'AI 感檢查', film: '調光與字幕校對', who: '主線', crew: '調光師、字幕',
    how: 'impeccable 找模板感、unslop 修畫面、ui-copy-corpus 改短文案、zh-tw-humanizer 改長文。', out: '修正後的畫面與文字', gate: '純後端不跑，要記理由',
    cmd: '跑 AI 感檢查', method: '', ext: '' },
  { n: 14, eng: 'UX 黑白箱', film: '試映', who: '黑箱測試員、白箱檢查員、協調窗', crew: '試映觀眾',
    how: 'UX 黑白箱試跑：trial.json 定任務；情境只准權限、寬度、入口、任務起訖、資料量五項。', out: '試跑報告', gate: '高、中級發現處理完才交件',
    cmd: '跑黑白箱試用', method: '', ext: '' },
  { n: 15, eng: '交件與回報', film: '殺青回報', who: '主線、QA', crew: '副導、試片組',
    how: '一輪一個 commit；ac-trace --walkthrough 逐條附證據；qa-flow 端對端、uat-report；高風險 Dex 親驗。', out: 'walkthrough.md', gate: '驗收條件沒對上就 exit 3',
    cmd: 'commit、寫 walkthrough', method: '', ext: 'paul:verify、paul:unify、gsd:audit-milestone' },
  { n: 16, eng: '部署上線', film: '上映', who: 'Dex', crew: '導演',
    how: 'PR 合併後部署；合併後再跑一次全量測試。', out: '上線版本', gate: 'bash-guard 擋直接推 main',
    cmd: '', method: '', ext: '' },
];

const ENT = {
  2: { name: '工單', film: '場次表', cmd: '開工單', why: '每個案子對一張工單' },
  6: { name: '質詢閘', film: '沒讀本不開拍', cmd: '留質詢紀錄', why: '沒有質詢紀錄，或沒寫「質詢：不需要，理由：…」，不能往下' },
  7: { name: '改檔守衛', film: '沒有通告單不能進片場', cmd: '計畫首行寫「路線：分輪｜高風險」', why: '守衛靠這行認案子；沒有核准的計畫，改檔被擋' },
  15: { name: '工單回寫', film: '場次表簽收', cmd: '工單留言、改成待驗收', why: '交件要回寫工單，看板才會更新' },
};

const SIZES = {
  cxo: { name: '非開發・行銷長', film: '宣傳發行的活', steps: [1, 2, 13, 15] },
  fix: { name: '小修復', film: '補一個鏡頭', steps: [1, 2, 4, 10, 11, 15, 16] },
  bug: { name: '小 bug', film: '重拍一場', steps: [1, 2, 4, 7, 8, 9, 10, 11, 12, 15, 16] },
  mid: { name: '中等功能', film: '拍一集', steps: [1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16] },
  big: { name: '大功能', film: '拍長片', steps: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16] },
};

const CREW = [
  ['Dex', '導演'], ['主線 session', '副導'], ['CoS 幕僚長', '製片統籌'], ['CXO 七位', '各部門主管'],
  ['PM', '編劇'], ['SA', '美術與分鏡'], ['PG', '拍攝組'], ['QA', '試片組'], ['審查代理', '挑穿幫的人'],
  ['gsd・paul・opsx', '特約人員，點名才進組'],
];

const ACTS = [
  { name: '企劃', steps: [1, 5], line: '想清楚拍什麼、值不值得拍' },
  { name: '前製', steps: [6, 9], line: '先寫好考題，鎖起來' },
  { name: '拍攝', steps: [10, 10], line: 'AI 照劇本拍' },
  { name: '後製', steps: [11, 14], line: '輪流看片挑錯，沒過 ↩ 重拍' },
  { name: '上映', steps: [15, 16], line: '交件、上線' },
];
const actOf = (n) => ACTS.find((a) => n >= a.steps[0] && n <= a.steps[1]);
const DIRECTOR = [1, 3, 6, 14, 16];

const RETAKE_FROM = [11, 12, 14];
const RETAKE_TO = 10;

const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);
// 案名取自各專案的案子資料夾與交接檔；所在步驟除 Demo Match 外是展示用的大約位置。
const seed = (id, prod, title, size, at, extraDone = []) => ({
  id, prod, title, size, at,
  done: SIZES[size].steps.filter((s) => s < at).concat(extraDone),
  entDone: range(1, at - 1),
});

const CARDS = [
  seed('c1', '練功房', 'AI 對練', 'big', 8, [8]),
  seed('c2', '練功房', '提問送出空白內容', 'bug', 10, [10]),
  seed('c3', '散場誌', '資安修補', 'bug', 12),
  seed('c4', '散場誌', '使用者回報表單', 'mid', 3),
  seed('c5', 'Demo Match', '作品頁最小可用版', 'big', 5),
  seed('c6', '白日夢人生導演', '滑卡改版', 'mid', 16),
  seed('c7', '練功房', '上線公告', 'cxo', 2),
];
