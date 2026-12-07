// 看板下方的內嵌終端機：一次接一個案子的 pty，切換時從伺服器留的回捲重播。
const Term = (() => {
  let xt = null;
  let active = null;
  let stream = null;
  let sizeKey = '';
  let pending = '';
  let sending = false;

  const el = (q) => document.querySelector(q);
  const headers = () => ({ 'Content-Type': 'application/json', 'X-Board': '1', 'X-Board-Token': state.token });
  const post = (path, body) => fetch(path, { method: 'POST', headers: headers(), body: JSON.stringify(body) });

  // 按鍵照順序送：上一批還沒回來，新的先併在一起。
  const flush = async () => {
    if (sending || !pending || !active) return;
    sending = true;
    const data = pending;
    pending = '';
    try { await post('/api/term/input', { id: active, data }); } catch (err) { toast(`送不進終端機：${err.message}`, true); }
    sending = false;
    flush();
  };

  const fit = () => {
    if (!xt || !active || el('#dock').hidden || el('#dock').classList.contains('fold')) return;
    const cell = xt._core._renderService.dimensions.css.cell;
    if (!cell || !cell.width) return;
    const box = el('#xterm');
    const cols = Math.max(20, Math.floor((box.clientWidth - 14) / cell.width));
    const rows = Math.max(5, Math.floor((box.clientHeight - 6) / cell.height));
    const key = `${active}:${cols}x${rows}`;
    if (key === sizeKey) return;
    sizeKey = key;
    xt.resize(cols, rows);
    post('/api/term/resize', { id: active, cols, rows });
  };

  const ensure = () => {
    if (xt) return;
    xt = new Terminal({ fontFamily: '"JetBrains Mono", Menlo, monospace', fontSize: 14, cursorBlink: true, scrollback: 5000, theme: { background: '#06090c', foreground: '#e6fff1', cursor: '#9cffc7', selectionBackground: '#24423a' } });
    xt.open(el('#xterm'));
    xt.onData((data) => { pending += data; flush(); });
    new ResizeObserver(fit).observe(el('#xterm'));
  };

  const read = async (id, ctl) => {
    const res = await fetch(`/api/term/stream?id=${encodeURIComponent(id)}`, { headers: headers(), signal: ctl.signal });
    if (!res.ok) throw new Error(`終端機連不上（${res.status}）`);
    const reader = res.body.getReader();
    const text = new TextDecoder();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      buf += text.decode(value, { stream: true });
      const events = buf.split('\n\n');
      buf = events.pop();
      events.forEach((ev) => {
        if (ev.startsWith('data: ')) xt.write(Uint8Array.from(atob(ev.slice(6)), (ch) => ch.charCodeAt(0)));
        else if (ev.startsWith('event: exit')) xt.write('\r\n[終端機已結束]\r\n');
      });
    }
  };

  const show = (id) => {
    el('#dock').hidden = false;
    el('#dock').classList.remove('fold');
    ensure();
    if (active !== id || !stream) {
      stream?.abort();
      active = id;
      sizeKey = '';
      pending = '';
      xt.reset();
      const ctl = new AbortController();
      stream = ctl;
      read(id, ctl).catch((err) => { if (err.name !== 'AbortError') toast(err.message, true); }).finally(() => { if (stream === ctl) stream = null; });
    }
    requestAnimationFrame(() => { fit(); xt.focus(); });
    sync();
  };

  const sync = () => {
    const open = state.cards.filter((c) => c.workspace);
    el('#tabs').innerHTML = open.map((c) => `<button data-tab="${esc(c.id)}" class="${c.id === active ? 'on' : ''}">${esc(c.prod)}・${esc(c.title)}</button>`).join('');
    if (!open.length && !el('#dock').hidden && !stream) el('#dock').hidden = true;
    document.body.classList.toggle('docked', !el('#dock').hidden && !el('#dock').classList.contains('fold'));
  };

  const fold = () => { el('#dock').classList.toggle('fold'); sync(); requestAnimationFrame(fit); };

  const close = async () => {
    if (!active) return;
    const id = active;
    stream?.abort();
    stream = null;
    active = null;
    await post('/api/term/close', { id });
    el('#dock').hidden = true;
    sync();
    await load();
    render();
  };

  return { show, sync, fold, close };
})();
