// 跑法：node --test board/explore/activity.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const { workflowActivity, parseActivity, layoutActivity, tourOf } = createRequire(import.meta.url)('./activity.js');

const info = Object.fromEntries([1, 2, 4, 10, 11, 12, 15, 16].map((n) => [n, { label: `第${n}步`, actor: n === 1 ? '導 演' : '副導', binding: n === 11 ? 'case/ledger.md' : '' }]));
const mid = () => workflowActivity({ name: '小修復', steps: [1, 2, 4, 10, 11, 15, 16], info, retakeFrom: [11, 12, 14], retakeTo: 10 });

const ORDER = `[ACTIVITY] 訂單流程
[ACTOR] buyer    -> {specs/actors/buyer.md}
[INITIAL]
[STEP:3] @buyer 選擇付款方式 {features/order/選擇付款方式並確認.feature}
[STEP:4] @platform {features/order/處理金流交易.feature}
[DECISION:4a] 付款成功？
  [BRANCH:4a:是]        @platform {features/order/建立訂單.feature}
  [BRANCH:4a:否 -> 3]   @buyer    {features/order/顯示付款失敗請重試.feature} # CiC(BDY): 重試次數有沒有上限？
[MERGE:4a]
[STEP:5] @platform {features/order/通知.feature}
[FORK:5a]
  [PARALLEL:5a] @buyer   {features/order/發送訂單確認通知.feature}
  [PARALLEL:5a] @seller  {features/order/接收出貨通知.feature}
    [STEP:5ab] @seller   {features/order/準備商品並出貨.feature}
[JOIN:5a]
[STEP:6] @buyer {features/order/確認收貨.feature}
[FINAL]
`;

test('產出的流程檔：重拍寫成回到第 10 步的分支', () => {
  const text = mid();
  assert.match(text, /\[STEP:11\] @副導 第11步 \{case\/ledger\.md\}/);
  assert.match(text, /\[BRANCH:11a:沒過 -> 10\]/);
  assert.match(text, /\[ACTOR\] 導演\n/, '角色名不能有空白');
});

test('路徑裡沒有第 10 步時不寫重拍分支', () => {
  const text = workflowActivity({ name: '行銷', steps: [1, 2, 15], info, retakeFrom: [11], retakeTo: 10 });
  assert.doesNotMatch(text, /DECISION/);
});

test('產出的流程檔自己讀得回來，沒有警告', () => {
  const parsed = parseActivity(mid());
  assert.deepEqual(parsed.warnings, []);
  assert.deepEqual(parsed.items.filter((i) => i.kind === 'step').map((i) => i.id), ['1', '2', '4', '10', '11', '15', '16']);
  const decision = parsed.items.find((i) => i.kind === 'decision');
  assert.deepEqual(decision.branches.map((b) => [b.guard, b.loopTo]), [['過', ''], ['沒過', '10']]);
});

test('讀產品流程：分支、回圈、平行、便條紙', () => {
  const parsed = parseActivity(ORDER);
  assert.deepEqual(parsed.warnings, []);
  assert.equal(parsed.name, '訂單流程');
  const [, , decision, , fork] = parsed.items;
  assert.equal(decision.branches[1].loopTo, '3');
  assert.deepEqual(decision.branches[1].note, { category: 'BDY', text: '重試次數有沒有上限？' });
  assert.equal(fork.paths.length, 2);
  assert.equal(fork.paths[1].items[0].id, '5ab');
  assert.equal(parsed.items[5].id, '6', 'JOIN 之後回到主線');
});

test('讀不懂的行與沒收尾的分支變成警告，不丟例外', () => {
  const parsed = parseActivity('[STEP:1] a\n亂寫一行\n[BRANCH:9a:是]\n[DECISION:2a] q\n');
  assert.equal(parsed.warnings.length, 3);
});

test('排版：回頭的線接到目標步驟，主線在同一條直線上', () => {
  const layout = layoutActivity(parseActivity(mid()));
  const back = layout.edges.filter((e) => e.back);
  assert.equal(back.length, 1);
  assert.equal(layout.nodes.find((n) => n.key === back[0].to).id, '10');
  const steps = layout.nodes.filter((n) => n.kind === 'step');
  assert.ok(steps.every((n) => n.cx === 0));
  assert.ok(steps.every((n, i) => i === 0 || n.y > steps[i - 1].y));
});

test('排版：並排的分支不重疊，回頭目標不存在時給警告', () => {
  const layout = layoutActivity(parseActivity(ORDER));
  const cards = layout.nodes.filter((n) => n.kind === 'branch');
  const sameRow = cards.filter((n) => n.y === cards[0].y);
  assert.equal(new Set(sameRow.map((n) => n.cx)).size, sameRow.length);
  assert.equal(tourOf(layout).length, layout.nodes.filter((n) => n.kind === 'step' || n.kind === 'branch').length);
  const broken = layoutActivity(parseActivity('[STEP:1] a\n[DECISION:1a] q\n[BRANCH:1a:否 -> 9]\n[MERGE:1a]\n'));
  assert.equal(broken.warnings.length, 1);
});
