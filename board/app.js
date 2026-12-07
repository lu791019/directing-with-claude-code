// 直接開檔案＝展示模式（假資料，拖拉只改畫面）。經 server.py 開＝工作模式（讀真實案子資料夾，連 cmux 終端機）。
const state = { cards: CARDS, lang: 'both', ent: false, sel: CARDS[0].id, step: null, drag: null, bounce: null, live: false, projects: [], fileSteps: {}, form: false, token: '', zoom: 'near', guide: false, panel: true, intro: null };

const $ = (q) => document.querySelector(q);
const esc = (v) => String(v).replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
const card = (id) => state.cards.find((c) => c.id === id);
const replace = (next) => { state.cards = state.cards.map((c) => (c.id === next.id ? next : c)); };

const names = (s) => {
  if (state.lang === 'eng') return `<b>${s.eng}</b>`;
  if (state.lang === 'film') return `<b>${s.film}</b>`;
  return `<b>${s.eng}</b><i>${s.film}</i>`;
};

const toast = (text, bad) => {
  const el = $('#toast');
  el.textContent = text;
  el.className = bad ? 'show bad' : 'show';
  clearTimeout(toast.t);
  toast.t = setTimeout(() => { el.className = ''; }, 4200);
};

const load = async () => {
  const res = await fetch('/api/state');
  if (!res.ok) throw new Error(`讀不到案子狀態（${res.status}）`);
  const data = await res.json();
  state.cards = data.cards;
  state.projects = data.projects;
  state.fileSteps = data.fileSteps;
  state.token = data.token;
  if (!card(state.sel)) state.sel = data.cards[0]?.id ?? null;
};

const api = async (path, body) => {
  const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Board': '1', 'X-Board-Token': state.token }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `請求失敗（${res.status}）`);
  await load();
  return data;
};

const run = async (path, body, okText) => {
  try {
    const data = await api(path, body);
    state.bounce = null;
    if (okText) toast(typeof okText === 'function' ? okText(data) : okText);
    render();
    return data;
  } catch (err) {
    state.bounce = body.id ?? null;
    toast(err.message, true);
    render();
    return null;
  }
};

const cardHtml = (c) => {
  const lack = missing(c, c.at, state.ent);
  const size = SIZES[c.size];
  const status = lack.length ? `缺 ${lack.map((m) => m.label.split(/[；（]/)[0]).join('、')}` : c.at === 16 ? '已上映' : '可以往下';
  return `<div class="card${c.id === state.sel ? ' sel' : ''}${c.id === state.bounce ? ' bounce' : ''}" draggable="true" data-id="${esc(c.id)}">
    <div class="p">${esc(c.prod)}${c.workspace ? '<span class="term">終端機已連</span>' : ''}</div><div class="t">${esc(c.title)}</div>
    <div class="s">${state.lang === 'film' ? size.film : size.name}</div>
    <div class="m ${lack.length ? 'wait' : 'ready'}">${esc(status)}</div>
    <div class="bar"><i style="width:${Math.round((size.steps.indexOf(c.at) / (size.steps.length - 1)) * 100)}%"></i></div>
  </div>`;
};

const boardHtml = () => {
  const sel = card(state.sel);
  const path = sel ? SIZES[sel.size].steps : [];
  return STEPS.map((s) => {
    const off = sel && !path.includes(s.n);
    const guard = state.ent && ENT[s.n] ? `<div class="ent">${ENT[s.n].name}</div>` : '';
    return `<section class="col${off ? ' off' : ''}${state.step === s.n ? ' on' : ''}" data-n="${s.n}">
      <header data-n="${s.n}"><span class="n">${s.n}</span>${names(s)}${DIRECTOR.includes(s.n) ? '<u class="dir">導演</u>' : ''}<em>${state.lang === 'film' ? s.crew : s.who}</em>${guard}</header>
      <div class="cards">${state.cards.filter((c) => c.at === s.n).map(cardHtml).join('')}</div>
    </section>`;
  }).join('');
};

const mapHtml = () => {
  const sel = card(state.sel);
  const path = sel ? SIZES[sel.size].steps : [];
  const view = state.step ?? sel?.at;
  return STEPS.map((s) => {
    const cls = [sel && !path.includes(s.n) ? 'off' : '', sel?.at === s.n ? 'at' : sel?.done.includes(s.n) && s.n < sel.at ? 'done' : '', view === s.n ? 'on' : ''].join(' ');
    const dots = state.cards.filter((c) => c.at === s.n).map((c) => `<i class="${c.id === state.sel ? 'me' : ''}" title="${esc(c.title)}"></i>`).join('');
    return `<div class="mc ${cls}" data-jump="${s.n}" title="${s.eng}｜${s.film}"><b>${s.n}${DIRECTOR.includes(s.n) ? '<u class="dir">導演</u>' : ''}</b><span>${state.lang === 'eng' ? s.eng : s.film}</span><div class="dots">${dots}</div></div>`;
  }).join('');
};

const actsHtml = () => {
  const view = state.step ?? card(state.sel)?.at;
  return ACTS.map((a, i) => {
    const on = state.intro === null ? a === actOf(view) : i <= state.intro;
    return `<div class="ac${on ? ' on' : ''}" style="grid-column:span ${a.steps[1] - a.steps[0] + 1}"><b>${a.name}</b><span>${a.line}</span></div>`;
  }).join('');
};

const GUIDE = {
  live: ['點一張卡，右邊會說它卡在哪、下一步做什麼', '按「開終端機」，Claude 會開在下方', '按「送這一步的指令」，回終端機按 Enter', '產出的檔案出現，卡片自己往右走；也可以拖，條件沒到會被擋'],
  demo: ['點一張卡，右邊是這一步誰做、靠什麼擋', '直接把卡片拖到下一欄，條件沒到會被擋下', '按右邊的按鈕補上缺的東西，再拖一次就過了', '最上面那一列是 16 步全貌，點一格就跳過去'],
};
const guideHtml = () => `<ol>${GUIDE[state.live ? 'live' : 'demo'].map((t, i) => `<li><b>${i + 1}</b>${t}</li>`).join('')}</ol><button data-guide="0">收起 ✕</button>`;

const nextHint = (c, n) => {
  if (n === 16) return '已經上映，這個案子走完了。';
  if (!state.live) return missing(c, n, state.ent).length ? '按下面的按鈕補上缺的東西，再把卡片拖到下一欄。現在直接拖會被擋。' : '條件都到了，把卡片拖到下一欄。';
  if (!c.workspace) return '先按「開終端機」，Claude 會開在看板下方。';
  const file = state.fileSteps[n];
  if (file) return `按「送這一步的指令」，回終端機按 Enter。${file} 出現後，卡片會自己往下走。`;
  return '按「送這一步的指令」，回終端機按 Enter。做完再按「這一步做完了」，或把卡片拖到下一欄。';
};

const row = (k, v) => (v ? `<dt>${k}</dt><dd>${v}</dd>` : '');

const demoActions = (c, n) => [
  ...missing(c, n, state.ent).map((m) => `<button data-do="${m.kind}">${m.cmd}</button>`),
  RETAKE_FROM.includes(n) ? `<button class="ghost" data-retake="1">判定沒過，回第 ${RETAKE_TO} 步重拍</button>` : '',
  n === 5 ? '<button class="ghost" data-reframe="1">停下重想，回第 3 步</button>' : '',
].join('');

const liveActions = (c, n) => {
  const fileNeed = state.fileSteps[n];
  const entLack = missing(c, n, state.ent).find((m) => m.kind === 'ent');
  return [
    c.workspace ? '' : '<button data-live="open">開終端機</button>',
    c.workspace && stepOf(n).cmd && n !== 16 && n !== 1 ? '<button data-live="send">送這一步的指令</button>' : '',
    fileNeed ? `<p class="hint">這一步要等 ${esc(fileNeed)} 出現才會自動往下。</p>` : n === 16 ? '' : '<button class="ghost" data-live="mark">這一步做完了</button>',
    entLack ? `<button class="ghost" data-live="ent">${entLack.cmd}</button>` : '',
    RETAKE_FROM.includes(n) ? `<button class="ghost" data-live="retake">判定沒過，回第 ${RETAKE_TO} 步重拍</button>` : '',
    n === 5 ? '<button class="ghost" data-live="retake">停下重想，回第 3 步</button>' : '',
    `<select data-size>${Object.entries(SIZES).map(([k, v]) => `<option value="${k}"${k === c.size ? ' selected' : ''}>${v.name}・${v.film}</option>`).join('')}</select>`,
  ].join('');
};

const formHtml = () => `<h2>新案子<small>提案</small></h2>
  <form id="new">
    <label>專案<select name="project">${state.projects.map((p) => `<option>${esc(p)}</option>`).join('')}</select></label>
    <label>案名<input name="title" maxlength="60" required></label>
    <label>資料夾名稱（英數與 -）<input name="slug" pattern="[A-Za-z0-9][A-Za-z0-9_-]{1,48}" required></label>
    <label>一句話需求<textarea name="need" rows="3" maxlength="400" required></textarea></label>
    <label>製作規模<select name="size">${Object.entries(SIZES).map(([k, v]) => `<option value="${k}"${k === 'mid' ? ' selected' : ''}>${v.name}・${v.film}</option>`).join('')}</select></label>
    <div class="act"><button>建立案子資料夾</button><button type="button" class="ghost" data-form="0">取消</button></div>
  </form>`;

const panelHtml = () => {
  if (state.form) return formHtml();
  const c = card(state.sel);
  const n = state.step ?? c?.at ?? 1;
  const s = stepOf(n);
  const e = ENT[n];
  const here = c && c.at === n;
  const actions = here ? (state.live ? liveActions(c, n) : demoActions(c, n)) : '';
  return `<h2><span class="n">${s.n}</span>${s.eng}<small>${s.film}</small></h2>
    <dl>
      ${row('誰做', `${s.who}<span class="film">${s.crew}</span>`)}
      ${row('機制與指令', s.how)}
      ${row('產出', s.out)}
      ${row('怎麼擋', s.gate)}
      ${row('方法', s.method)}
      ${row('可搭配', s.ext)}
      ${state.ent && e ? row(`企業條件・${e.name}`, `${e.why}<span class="film">${e.film}</span>`) : ''}
    </dl>
    ${c ? `<div class="act"><h3>${esc(c.title)}</h3><p>${SIZES[c.size].name}・走 ${SIZES[c.size].steps.join(' → ')}</p>${here ? `<p class="next">${esc(nextHint(c, n))}</p>` : ''}${actions}</div>` : ''}`;
};

const render = () => {
  $('#board').innerHTML = boardHtml();
  $('#board').classList.toggle('wide', state.zoom === 'wide');
  $('#acts').innerHTML = actsHtml();
  $('#map').innerHTML = mapHtml();
  document.body.classList.toggle('nopanel', !state.panel);
  $('#ptog').classList.toggle('on', state.panel);
  $('#guide').hidden = !state.guide;
  $('#guide').innerHTML = state.guide ? guideHtml() : '';
  document.querySelectorAll('[data-zoom]').forEach((b) => b.classList.toggle('on', b.dataset.zoom === state.zoom));
  if (state.live) Term.sync();
  $('#panel').innerHTML = panelHtml();
  $('#crew').innerHTML = CREW.map(([a, b]) => `<span><b>${a}</b>${b}</span>`).join('');
  $('#add').hidden = !state.live;
  $('#mode').textContent = state.live ? '工作模式' : '展示模式';
  document.querySelectorAll('[data-lang]').forEach((b) => b.classList.toggle('on', b.dataset.lang === state.lang));
};

const bounce = (id, reason) => {
  state.bounce = id;
  toast(`拖不過去：${reason}`, true);
  render();
};

const move = (id, target) => {
  const c = card(id);
  state.sel = id;
  state.step = null;
  if (!state.live) {
    const r = tryMove(c, target, state.ent);
    if (r.ok) { replace(r.card); state.bounce = null; if (r.note) toast(r.note); return render(); }
    return r.reason ? bounce(id, r.reason) : render();
  }
  if (target === c.at) return render();
  if (target < c.at) {
    const r = tryMove(c, target, state.ent);
    return r.ok ? run('/api/retake', { id }, r.note) : bounce(id, r.reason);
  }
  const path = tryMove({ ...c, done: [...c.done, c.at], entDone: [...c.entDone, c.at] }, target, false);
  if (!path.ok) return bounce(id, path.reason);
  const entLack = missing(c, c.at, state.ent).find((m) => m.kind === 'ent');
  if (entLack) return bounce(id, `企業條件還缺：${entLack.label}`);
  return run('/api/mark', { id });
};

document.addEventListener('dragstart', (ev) => {
  const el = ev.target.closest('.card');
  if (!el) return;
  state.drag = el.dataset.id;
  ev.dataTransfer.setData('text/plain', el.dataset.id);
  ev.dataTransfer.effectAllowed = 'move';
});
document.addEventListener('dragover', (ev) => {
  if (ev.target.closest('.col')) ev.preventDefault();
});
document.addEventListener('drop', (ev) => {
  const col = ev.target.closest('.col');
  if (!col || !state.drag) return;
  ev.preventDefault();
  move(state.drag, Number(col.dataset.n));
  state.drag = null;
});

const LIVE = {
  open: async (c) => { if (await run('/api/open', { id: c.id }, '終端機開在下方，正在啟動 claude')) Term.show(c.id); },
  send: async (c) => { if (await run('/api/send', { id: c.id }, '指令已填進終端機，按 Enter 才會執行')) Term.show(c.id); },
  mark: (c) => run('/api/mark', { id: c.id }),
  ent: (c) => run('/api/mark', { id: c.id, kind: 'ent' }),
  retake: (c) => run('/api/retake', { id: c.id }, '回頭重來'),
};

document.addEventListener('click', (ev) => {
  const t = ev.target;
  const c = card(state.sel);
  if (t.dataset.live) return LIVE[t.dataset.live](c);
  if (t.dataset.tab) return Term.show(t.dataset.tab);
  if (t.dataset.dock === 'fold') return Term.fold();
  if (t.dataset.dock === 'close') return Term.close();
  const jump = t.closest('[data-jump]');
  if (jump) {
    state.step = Number(jump.dataset.jump);
    state.form = false;
    render();
    return document.querySelector(`.col[data-n="${state.step}"]`).scrollIntoView({ inline: 'center', block: 'nearest', behavior: 'smooth' });
  }
  if (t.dataset.guide) state.guide = t.dataset.guide === '1' && !state.guide;
  else if (t.dataset.panel) state.panel = !state.panel;
  else if (t.dataset.zoom) state.zoom = t.dataset.zoom;
  else if (t.dataset.lang) state.lang = t.dataset.lang;
  else if (t.dataset.form) state.form = t.dataset.form === '1';
  else if (t.dataset.do) replace(doStep(c, t.dataset.do));
  else if (t.dataset.retake) return move(c.id, RETAKE_TO);
  else if (t.dataset.reframe) return move(c.id, 3);
  else if (t.closest('.card')) { state.sel = t.closest('.card').dataset.id; state.step = null; state.form = false; if (state.live && card(state.sel)?.workspace) Term.show(state.sel); }
  else if (t.closest('.col header')) { state.step = Number(t.closest('header').dataset.n); state.form = false; }
  else return;
  state.bounce = null;
  render();
});

document.addEventListener('change', (ev) => {
  if (ev.target.id === 'ent') { state.ent = ev.target.checked; render(); }
  else if (ev.target.id === 'theme') setTheme(ev.target.value);
  else if (ev.target.dataset.size !== undefined) run('/api/size', { id: state.sel, size: ev.target.value });
});

document.addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const body = Object.fromEntries(new FormData(ev.target));
  const made = await run('/api/case', body, '案子資料夾建好了');
  if (made) { state.form = false; state.sel = made.id; render(); }
});

const params = new URLSearchParams(location.search);
const setTheme = (name) => {
  document.documentElement.dataset.theme = name;
  $('#theme').value = name;
};

const start = async () => {
  setTheme(params.get('theme') || 'set');
  if (location.protocol.startsWith('http') && !params.has('demo')) {
    try {
      await load();
      state.live = true;
      setInterval(async () => {
        if (state.form || state.drag || state.replay) return;
        try { await load(); render(); } catch (err) { toast(err.message, true); }
      }, 5000);
    } catch (err) {
      toast(`${err.message}，改用展示資料`, true);
    }
  }
  render();
  document.querySelector('.card.sel')?.closest('.col').scrollIntoView({ inline: 'center', block: 'nearest' });
  const t0 = Date.now();
  const two = (v) => String(v).padStart(2, '0');
  setInterval(() => {
    const ms = Date.now() - t0;
    const sc = state.step ?? card(state.sel)?.at ?? 1;
    $('#tc').textContent = `SC ${two(sc)}　TAKE ${state.take || 1}　${two(Math.floor(ms / 3600000))}:${two(Math.floor(ms / 60000) % 60)}:${two(Math.floor(ms / 1000) % 60)}:${two(Math.floor((ms % 1000) / 41.67))}`;
  }, 83);
};

const ready = start();
