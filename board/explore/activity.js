// .activity（AIBDD 活動流程 DSL，v7 嚴格語法）的產生、解析與排版。純函式，不碰 DOM。
// 語法依據：zenbuapps/zenbu-powers 的 aibdd-form-activity/references/syntax.bnf。

const BAD_LABEL = /[\[\]{}@#\n]/g;
const BAD_ID = /[\s\[\]@:{}>-]/g;

// 把看板的一條路徑（某個大小要走的步驟）寫成 .activity 文字。
const workflowActivity = ({ name, steps, info, retakeFrom = [], retakeTo = null, reframe = null }) => {
  const actorOf = (n) => String(info[n].actor ?? '').replace(BAD_ID, '');
  const actors = [...new Set(steps.map(actorOf).filter(Boolean))];
  const loop = (n, question, pass, fail, target) => [
    `  [DECISION:${n}a] ${question}`,
    `    [BRANCH:${n}a:${pass}]`,
    `    [BRANCH:${n}a:${fail} -> ${target}]`,
    `  [MERGE:${n}a]`,
  ];
  const stepLines = steps.flatMap((n) => {
    const { label, binding } = info[n];
    const head = [`[STEP:${n}]`, actorOf(n) && `@${actorOf(n)}`, String(label).replace(BAD_LABEL, ' ').trim(), binding && `{${binding}}`]
      .filter(Boolean).join(' ');
    if (retakeFrom.includes(n) && steps.includes(retakeTo)) return [head, ...loop(n, '過了嗎', '過', '沒過', retakeTo)];
    if (reframe && reframe.from === n && steps.includes(reframe.to)) return [head, ...loop(n, '值得拍嗎', '繼續', '重想', reframe.to)];
    return [head];
  });
  return [`[ACTIVITY] ${name}`, '', ...actors.map((a) => `[ACTOR] ${a}`), '', '[INITIAL]', '', ...stepLines, '', '[FINAL]', ''].join('\n');
};

const LINE = /^\[([A-Z]+)(?::([^\]]*))?\]\s*(.*)$/;
const NOTE = /\s+#\s*CiC\(([A-Z]+)\):\s*(.*)$/;

const tail = (rest) => {
  const actor = rest.match(/@([^\s\[\]@:{}]+)/)?.[1] ?? '';
  const binding = rest.match(/\{([^}]*)\}/)?.[1] ?? '';
  const label = rest.replace(/@[^\s\[\]@:{}]+/, '').replace(/\{[^}]*\}/, '').replace(/^\s*->\s*/, '').trim();
  return { actor, binding, label };
};

// 文字 → 語法樹。讀不懂的行變成 warnings，不丟例外。
const parseActivity = (source) => {
  const root = { items: [] };
  const out = { name: '', actors: [], items: root.items, warnings: [] };
  let stack = [{ kind: 'root', id: '', items: root.items }];
  const top = () => stack[stack.length - 1];
  const warn = (line, message) => { out.warnings = [...out.warnings, { line, message }]; };
  // 收到引用某個 DECISION／FORK 的行時，把它裡面還開著的分支收掉。
  const unwindTo = (kind, id) => {
    const at = stack.findLastIndex((f) => f.kind === kind && f.id === id);
    if (at < 0) return false;
    stack = stack.slice(0, at + 1);
    return true;
  };

  String(source).split(/\r?\n/).forEach((raw, i) => {
    const line = i + 1;
    const noteMatch = raw.match(NOTE);
    const note = noteMatch ? { category: noteMatch[1], text: noteMatch[2].trim() } : null;
    const text = (noteMatch ? raw.slice(0, noteMatch.index) : raw).trim();
    if (!text || text.startsWith('#')) return;
    const m = text.match(LINE);
    if (!m) return warn(line, `看不懂這一行：${text}`);
    const [, key, arg = '', rest] = m;
    const t = tail(rest);

    if (key === 'ACTIVITY') { out.name = rest.trim(); return; }
    if (key === 'ACTOR') {
      const [id, bind] = rest.split('->').map((s) => s.trim());
      out.actors = [...out.actors, { id, binding: bind?.replace(/[{}]/g, '') ?? '', note, line }];
      return;
    }
    if (key === 'INITIAL' || key === 'FINAL') return;
    if (key === 'STEP') { top().items.push({ kind: 'step', id: arg, ...t, note, line }); return; }
    if (key === 'DECISION') {
      const node = { kind: 'decision', id: arg, label: rest.trim(), note, line, branches: [] };
      top().items.push(node);
      stack = [...stack, { kind: 'decision', id: arg, node, items: null }];
      return;
    }
    if (key === 'BRANCH') {
      const [id, ...guardParts] = arg.split(':');
      const [guard, loopTo = ''] = guardParts.join(':').split('->').map((s) => s.trim());
      if (!unwindTo('decision', id)) return warn(line, `BRANCH:${id} 找不到對應的 DECISION`);
      const branch = { guard, loopTo, ...t, note, line, items: [] };
      top().node.branches.push(branch);
      stack = [...stack, { kind: 'branch', id, items: branch.items }];
      return;
    }
    if (key === 'MERGE') {
      if (!unwindTo('decision', arg)) return warn(line, `MERGE:${arg} 找不到對應的 DECISION`);
      stack = stack.slice(0, -1);
      return;
    }
    if (key === 'FORK') {
      const node = { kind: 'fork', id: arg, note, line, paths: [] };
      top().items.push(node);
      stack = [...stack, { kind: 'fork', id: arg, node, items: null }];
      return;
    }
    if (key === 'PARALLEL') {
      if (!unwindTo('fork', arg)) return warn(line, `PARALLEL:${arg} 找不到對應的 FORK`);
      const path = { ...t, note, line, items: [] };
      top().node.paths.push(path);
      stack = [...stack, { kind: 'path', id: arg, items: path.items }];
      return;
    }
    if (key === 'JOIN') {
      if (!unwindTo('fork', arg)) return warn(line, `JOIN:${arg} 找不到對應的 FORK`);
      stack = stack.slice(0, -1);
      return;
    }
    warn(line, `不認得的關鍵字 ${key}`);
  });

  stack.slice(1).filter((f) => f.kind === 'decision' || f.kind === 'fork')
    .forEach((f) => warn(f.node.line, `${f.kind === 'decision' ? 'DECISION' : 'FORK'}:${f.id} 沒有收尾`));
  return out;
};

const BOX = { w: 230, h: 62, col: 262, gap: 34, small: 26 };
const hasCard = (b) => Boolean(b.actor || b.binding || b.label);
const fileName = (binding) => binding.split('/').pop().replace(/\.(feature|md)$/, '');

// 語法樹 → 有座標的節點與連線。主線一直往下，分支並排，回頭的線走左側。
const layoutActivity = (activity) => {
  let nodes = [];
  let edges = [];
  let seq = 0;
  const add = (node) => { const made = { key: `n${seq++}`, ...node }; nodes = [...nodes, made]; return made; };
  const link = (ends, to, extra = {}) => {
    edges = [...edges, ...ends.map((e) => ({ from: e.key, to: to.key, label: e.label ?? '', ...extra }))];
  };
  const widthOf = (items) => Math.max(1, ...items.map((it) => {
    if (it.kind === 'decision') return Math.max(1, it.branches.filter((b) => hasCard(b) || b.items.length).reduce((s, b) => s + widthOf(b.items), 0));
    if (it.kind === 'fork') return Math.max(1, it.paths.reduce((s, p) => s + widthOf(p.items), 0));
    return 1;
  }));
  const card = (part, cx, y, kind) => add({
    kind, cx, y, h: BOX.h, id: part.id ?? '', actor: part.actor, binding: part.binding, note: part.note, line: part.line,
    title: part.label || (part.binding ? fileName(part.binding) : part.guard || ''),
  });

  // 回傳 { y: 下一個可用的 y, ends: 這段結束時還開著的出口 }
  const place = (items, cx, y0, ends0) => items.reduce(({ y, ends }, it) => {
    if (it.kind === 'step') {
      const node = card(it, cx, y, 'step');
      link(ends, node);
      return { y: y + BOX.h + BOX.gap, ends: [{ key: node.key }] };
    }
    if (it.kind === 'decision') {
      const dec = add({ kind: 'decision', cx, y, h: BOX.small, id: it.id, title: it.label, note: it.note, line: it.line });
      link(ends, dec);
      const wide = it.branches.filter((b) => hasCard(b) || b.items.length);
      const total = Math.max(1, wide.reduce((s, b) => s + widthOf(b.items), 0));
      let left = cx - (total * BOX.col) / 2;
      let bottom = y + BOX.small + BOX.gap;
      let outs = [];
      it.branches.forEach((b) => {
        const from = [{ key: dec.key, label: b.guard }];
        if (!hasCard(b) && !b.items.length) {
          if (b.loopTo) edges = [...edges, { from: dec.key, toId: b.loopTo, label: b.guard, back: true }];
          else outs = [...outs, ...from];
          return;
        }
        const w = widthOf(b.items);
        const bx = left + (w * BOX.col) / 2;
        left += w * BOX.col;
        let by = y + BOX.small + BOX.gap;
        let bends = from;
        if (hasCard(b)) {
          const node = card(b, bx, by, 'branch');
          link(bends, node);
          bends = [{ key: node.key }];
          by += BOX.h + BOX.gap;
        }
        const done = place(b.items, bx, by, bends);
        bottom = Math.max(bottom, done.y);
        if (b.loopTo) edges = [...edges, ...done.ends.map((e) => ({ from: e.key, toId: b.loopTo, label: e.label ?? '', back: true }))];
        else outs = [...outs, ...done.ends];
      });
      return { y: bottom, ends: outs };
    }
    if (it.kind === 'fork') {
      const bar = add({ kind: 'bar', cx, y, h: 8, id: it.id, title: '', note: it.note, line: it.line });
      link(ends, bar);
      const total = Math.max(1, it.paths.reduce((s, p) => s + widthOf(p.items), 0));
      let left = cx - (total * BOX.col) / 2;
      let bottom = y + 8 + BOX.gap;
      let outs = [];
      it.paths.forEach((p) => {
        const w = widthOf(p.items);
        const px = left + (w * BOX.col) / 2;
        left += w * BOX.col;
        const node = card(p, px, y + 8 + BOX.gap, 'branch');
        link([{ key: bar.key }], node);
        const done = place(p.items, px, y + 8 + BOX.gap + BOX.h + BOX.gap, [{ key: node.key }]);
        bottom = Math.max(bottom, done.y);
        outs = [...outs, ...done.ends];
      });
      const join = add({ kind: 'bar', cx, y: bottom, h: 8, id: it.id, title: '' });
      link(outs, join);
      return { y: bottom + 8 + BOX.gap, ends: [{ key: join.key }] };
    }
    return { y, ends };
  }, { y: y0, ends: ends0 });

  const start = add({ kind: 'start', cx: 0, y: 0, h: BOX.small, id: '', title: '開始' });
  const body = place(activity.items, 0, BOX.small + BOX.gap, [{ key: start.key }]);
  const end = add({ kind: 'end', cx: 0, y: body.y, h: BOX.small, id: '', title: '結束' });
  link(body.ends, end);

  const byId = (id) => nodes.find((n) => n.id === id && (n.kind === 'step' || n.kind === 'decision'));
  const dangling = edges.filter((e) => e.toId && !byId(e.toId));
  const resolved = edges.filter((e) => !e.toId || byId(e.toId)).map((e) => (e.toId ? { ...e, to: byId(e.toId).key } : e));
  const minX = Math.min(...nodes.map((n) => n.cx)) - BOX.w / 2;
  const maxX = Math.max(...nodes.map((n) => n.cx)) + BOX.w / 2;
  return {
    nodes, edges: resolved,
    warnings: dangling.map((e) => ({ line: 0, message: `回頭的目標 ${e.toId} 不存在` })),
    box: { minX, maxX, height: body.y + BOX.small },
  };
};

// 播放順序：照檔案裡出現的順序走每一張卡。
const tourOf = (layout) => layout.nodes.filter((n) => n.kind === 'step' || n.kind === 'branch').map((n) => n.key);

const ActivityKit = { workflowActivity, parseActivity, layoutActivity, tourOf, BOX };
if (typeof module !== 'undefined') module.exports = ActivityKit;
