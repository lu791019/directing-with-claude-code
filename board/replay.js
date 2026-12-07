// 重播一次真實執行：卡片照當時的順序走，下方播那一步留下的輸出。資料在 replay-data.js。
const Replay = (() => {
  const ID = 'replay';
  const el = (q) => document.querySelector(q);
  const query = new URLSearchParams(location.search);
  const speed = Number(query.get('speed')) || 1;
  // ?cut=0,7,8 只播這幾段（做短片用），畫面標「節錄」；?big 放大字、收起右欄。
  const cut = query.get('cut')?.split(',').map(Number);
  const FULL = REPLAY.beats.map((b, idx) => ({ ...b, idx }));
  if (cut) REPLAY.beats = cut.map((i) => FULL[i]);
  // 第 3 次以後的重拍，鎖測試、修正、再複驗和前一次走法相同，快轉帶過。
  else REPLAY.beats = FULL.map((b) => (b.take >= 3 && [9, 10, 11].includes(b.n) && !b.mark ? { ...b, ms: b.ms * 0.45, ff: true } : b));
  let at = -1;
  let paused = false;
  let timers = [];
  let saved = null;

  const clear = () => { timers.forEach(clearTimeout); timers = []; el('#rpend')?.remove(); };
  const later = (fn, ms) => { timers = [...timers, setTimeout(fn, ms / speed)]; };
  const cardAt = (n) => ({
    id: ID, prod: REPLAY.prod, title: REPLAY.title, size: 'mid', at: n,
    done: SIZES.mid.steps.filter((s) => s < n), entDone: range(1, n - 1),
  });
  const total = () => REPLAY.beats.reduce((sum, b) => sum + b.ms, 0);
  const elapsed = (i) => REPLAY.beats.slice(0, i).reduce((sum, b) => sum + b.ms, 0);

  const line = (text) => {
    const cls = /^\$ /.test(text) ? 'cmd' : /FAIL|ERROR|\[重要\]|\[中\]|NOT-IN|exit [23]/.test(text) ? 'bad' : /(^|\s)OK|已解鎖|LOCKED|DONE/.test(text) ? 'good' : /^(→|#|…)/.test(text) ? 'note' : '';
    return `<div class="${cls}">${esc(text)}</div>`;
  };

  const counts = () => {
    const seen = at < 0 ? [] : FULL.slice(0, REPLAY.beats[at].idx + 1);
    return [['被擋', seen.filter((b) => b.stop).length], ['重拍', seen.filter((b) => b.mark === 'retake').length], ['導演出手', seen.filter((b) => b.who.includes('導演')).length]];
  };
  const tally = () => { el('#tally').innerHTML = counts().map(([k, v]) => `<span>${k}<b>${v}</b></span>`).join(''); };

  const say = (i) => {
    const idx = i < 0 ? -1 : REPLAY.beats[i].idx;
    const key = Object.keys(SCRIPT.from).map(Number).filter((k) => k <= idx).pop();
    const text = i < 0 ? SCRIPT.intro : SCRIPT.from[key] ?? '';
    const box = el('#rpsay');
    box.hidden = !text;
    if (box.dataset.text === text) return;
    box.dataset.text = text;
    box.querySelector('span').outerHTML = `<span>${esc(text)}</span>`;
  };

  const head = (b) => {
    const s = STEPS[b.n - 1];
    const mark = b.mark === 'retake' ? '<b class="rt">退回重拍</b>' : b.mark === 'stop' ? '<b class="st">被擋下</b>' : b.ff ? '<b class="ff">▶▶ 快轉</b>' : '';
    tally();
    el('#rphead').innerHTML = `<b class="ak">${actOf(b.n).name}</b><span class="sc">SC ${String(b.n).padStart(2, '0')}</span><b>${esc(b.who)}</b><span>${esc(s.film)}｜${esc(b.head)}</span>${mark}`;
    el('#rpbar i').style.width = `${Math.round(((elapsed(at) + b.ms) / total()) * 100)}%`;
    el('#rppause').textContent = paused ? '繼續' : '暫停';
  };

  const sc = (n) => `SC ${String(n).padStart(2, '0')}`;
  const name = (n) => `<span class="sc">${sc(n)}</span>${esc(STEPS[n - 1].film)}<small>${esc(STEPS[n - 1].eng)}</small>`;
  const skipped = (from, to) => (to > from + 1 ? range(from + 1, to - 1) : []);

  // 「為什麼在這一步」只在不是照順序走到時出現；「下一步」每一段都有。
  const way = (i) => {
    const b = REPLAY.beats[i];
    const prev = REPLAY.beats[i - 1];
    const next = REPLAY.beats[i + 1];
    const back = (x, from) => `<span class="back"><b>↩ 退回重拍</b>${name(from)}<i>→</i>${name(x.n)}<em>${esc(x.why)}</em><u>先補會失敗的測試，才准改程式</u></span>`;
    const skip = (from, x) => (skipped(from, x.n).length ? `<span class="skip"><b>跳過 ${skipped(from, x.n).map(sc).join('、')}</b><em>${esc(x.why)}</em></span>` : '');
    const here = !prev ? '' : b.mark === 'retake' ? back(b, prev.n) : cut ? (next ? '' : `<span class="skip"><em>${esc(b.why)}</em></span>`) : skip(prev.n, b) || (b.why ? `<span class="skip"><em>${esc(b.why)}</em></span>` : '');
    const then = !next ? `<span class="next"><b>下一步</b>${name(16)}<em>導演決定要不要上線</em></span>`
      : next.mark === 'retake' ? `<span class="next back"><b>下一步 ↩ 退回</b>${name(next.n)}<em>${esc(next.why)}</em></span>`
      : next.n === b.n ? `<span class="next"><b>下一步</b><em>留在這一步：${esc(next.who)}${esc(next.head)}</em></span>`
      : `<span class="next"><b>下一步</b>${name(next.n)}<em>${esc(next.who)}</em>${!cut && skipped(b.n, next.n).length ? `<u>跳過 ${skipped(b.n, next.n).map(sc).join('、')}</u>` : ''}</span>`;
    el('#rpway').innerHTML = `<div>${here}</div><div>${then}</div>`;
  };

  const colRect = (n) => document.querySelector(`.col[data-n="${n}"]`)?.getBoundingClientRect();
  const arc = (from, to) => {
    const host = el('#board');
    const box = host.getBoundingClientRect();
    const [a, z] = [colRect(from), colRect(to)];
    if (!a || !z) return;
    const [x1, x2] = [a.left + a.width / 2 - box.left, z.left + z.width / 2 - box.left];
    const y = box.height - 14;
    host.insertAdjacentHTML('beforeend', `<svg id="rparc" width="${box.width}" height="${box.height}"><defs><marker id="rphd" markerWidth="10" markerHeight="10" refX="7" refY="5" orient="auto"><path d="M0 0L10 5L0 10z"/></marker></defs><path d="M${x1} ${y - 40}Q${(x1 + x2) / 2} ${y + 34} ${x2} ${y - 40}" marker-end="url(#rphd)"/><text x="${(x1 + x2) / 2}" y="${y - 16}" text-anchor="middle">退回重拍</text></svg>`);
  };
  const marks = (i) => {
    const b = REPLAY.beats[i];
    const prev = REPLAY.beats[i - 1];
    const next = REPLAY.beats[i + 1];
    const tag = (n, cls) => document.querySelector(`.col[data-n="${n}"]`)?.classList.add(cls);
    if (b.mark === 'retake' && prev) { tag(prev.n, 'rpfrom'); arc(prev.n, b.n); }
    if (next?.mark === 'retake') { tag(next.n, 'rpback'); arc(b.n, next.n); }
    else if (next && next.n !== b.n) tag(next.n, 'rpnext');
    else if (!next) tag(16, 'rpnext');
  };

  // 被擋下的說明卡：蓋在看板上、避開卡片所在的那一側。
  const stopCard = (b) => {
    if (!b.stop) return;
    const s = b.stop;
    const row = (k, v) => `<dt>${k}</dt><dd>${v}</dd>`;
    el('#board').insertAdjacentHTML('beforeend', `<div id="rpstop" class="${b.n <= 8 ? 'r' : 'l'}"><h3><b>${esc(s.label ?? '被擋下')}</b>${name(b.n)}</h3><dl>${row('擋了什麼', `<ul>${s.what.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>`)}${row('接下來', `<em>${esc(s.then)}</em>`)}</dl></div>`);
  };

  const show = (i) => {
    clear();
    at = i;
    state.intro = null;
    const b = REPLAY.beats[i];
    state.cards = [cardAt(b.n)];
    state.sel = ID;
    state.step = b.n;
    state.take = b.take;
    state.bounce = b.mark === 'retake' ? ID : null;
    render();
    marks(i);
    stopCard(b);
    head(b);
    say(i);
    way(i);
    const out = el('#rpout');
    out.innerHTML = '';
    const gap = Math.min(260, (b.ms * 0.6) / b.lines.length);
    b.lines.forEach((text, k) => later(() => { out.insertAdjacentHTML('beforeend', line(text)); out.scrollTop = out.scrollHeight; }, 150 + gap * k));
    if (paused) { out.innerHTML = b.lines.map(line).join(''); clear(); return; }
    later(() => (i + 1 < REPLAY.beats.length ? show(i + 1) : finish()), b.ms);
  };

  // 開場全景：五幕依序亮一次，再進第 1 步。
  const intro = () => {
    const gap = cut ? 700 : 1400;
    at = -1;
    state.cards = [];
    state.sel = null;
    state.step = null;
    el('#rphead').innerHTML = `<b>全片五幕</b><span>16 步分成五段</span>`;
    tally();
    say(-1);
    el('#rpway').innerHTML = '';
    el('#rpout').innerHTML = '';
    ACTS.forEach((a, i) => later(() => {
      state.intro = i;
      render();
      const [from, to] = a.steps;
      el('#rpout').insertAdjacentHTML('beforeend', `<div><span class="note">${a.name}</span>　${from === to ? sc(from) : `${sc(from)}–${String(to).padStart(2, '0')}`}　${esc(a.line)}</div>`);
    }, 300 + i * gap));
    later(() => show(0), 300 + ACTS.length * gap + 700);
  };

  const finish = () => {
    clear();
    paused = true;
    el('#rppause').textContent = '重看';
    el('#rphead').insertAdjacentHTML('beforeend', '<b class="ok">殺青，等導演上映</b>');
    el('.stage').insertAdjacentHTML('beforeend', `<div id="rpend"><h3>殺青</h3><ul>${counts().map(([k, v]) => `<li><b>${v}</b>${k}</li>`).join('')}</ul><p>上不上線，導演決定</p></div>`);
  };

  const start = () => {
    if (state.replay) return;
    saved = { cards: state.cards, sel: state.sel, zoom: state.zoom, panel: state.panel };
    state.zoom = 'wide';
    state.panel = false;
    state.replay = true;
    paused = false;
    document.body.classList.add('replaying');
    document.body.classList.toggle('big', query.has('big'));
    if (cut) el('#rp .tag').textContent = '回顧節錄｜12/3 一次真實執行的紀錄';
    el('#rp').hidden = false;
    intro();
  };

  const stop = () => {
    clear();
    state.replay = false;
    state.take = 1;
    state.bounce = null;
    state.cards = saved.cards;
    state.sel = saved.sel;
    state.zoom = saved.zoom;
    state.panel = saved.panel;
    state.intro = null;
    state.step = null;
    document.body.classList.remove('replaying', 'big');
    el('#rp').hidden = true;
    render();
  };

  const toggle = () => {
    if (at < 0) return show(0);
    if (at === REPLAY.beats.length - 1 && paused) { paused = false; return show(0); }
    paused = !paused;
    show(at);
  };
  const step = (d) => show(at < 0 ? 0 : Math.max(0, Math.min(REPLAY.beats.length - 1, at + d)));

  document.addEventListener('click', (ev) => {
    const act = ev.target.closest('[data-rp]')?.dataset.rp;
    if (act) ({ start, stop, toggle, prev: () => step(-1), next: () => step(1) })[act]();
  });
  document.addEventListener('keydown', (ev) => {
    if (!state.replay || ev.target.closest('input, textarea, select, #xterm')) return;
    const act = { ' ': toggle, ArrowRight: () => step(1), ArrowLeft: () => step(-1), Escape: stop, b: () => document.body.classList.toggle('big') }[ev.key];
    if (act) { ev.preventDefault(); act(); }
  });

  if (params.has('replay')) ready.then(start);

  return { start, stop };
})();
