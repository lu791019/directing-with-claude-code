// 關卡判定。純函式，不改傳入的卡片。
const stepOf = (n) => STEPS.find((s) => s.n === n);

const missing = (card, n, ent) => {
  const s = stepOf(n);
  const list = [];
  if (s.cmd && !card.done.includes(n)) list.push({ kind: 'step', n, label: s.out, cmd: s.cmd });
  if (ent && ENT[n] && !card.entDone.includes(n)) list.push({ kind: 'ent', n, label: ENT[n].name, cmd: ENT[n].cmd });
  return list;
};

const nextStep = (card) => {
  const steps = SIZES[card.size].steps;
  return steps[steps.indexOf(card.at) + 1] ?? null;
};

const tryMove = (card, target, ent) => {
  if (target === card.at) return { ok: false, reason: '' };
  const steps = SIZES[card.size].steps;

  if (target < card.at) {
    const retake = RETAKE_FROM.includes(card.at) && target === RETAKE_TO;
    const reframe = card.at === 5 && target === 3;
    if (!retake && !reframe) {
      return { ok: false, reason: `只有看樣片、挑穿幫、試映沒過才回頭，而且只回第 ${RETAKE_TO} 步重拍` };
    }
    return {
      ok: true,
      note: retake ? '沒過，回第 10 步重拍這一顆鏡頭' : '停下重想，回故事發想會議',
      card: { ...card, at: target, done: card.done.filter((n) => n < target), entDone: card.entDone.filter((n) => n < target) },
    };
  }

  if (!steps.includes(target)) {
    return { ok: false, reason: `「${SIZES[card.size].name}」不走第 ${target} 步 ${stepOf(target).eng}` };
  }
  const next = nextStep(card);
  if (target !== next) {
    return { ok: false, reason: `不能跳過第 ${next} 步 ${stepOf(next).eng}` };
  }
  const lack = missing(card, card.at, ent);
  if (lack.length) {
    return { ok: false, reason: `第 ${card.at} 步還缺：${lack.map((m) => m.label).join('、')}`, lack };
  }
  return { ok: true, card: { ...card, at: target } };
};

const doStep = (card, kind) =>
  kind === 'ent'
    ? { ...card, entDone: [...card.entDone, card.at] }
    : { ...card, done: [...card.done, card.at] };

if (typeof module !== 'undefined') module.exports = { missing, nextStep, tryMove, doStep };
