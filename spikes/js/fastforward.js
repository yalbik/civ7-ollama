// Dev only: fast-forward a hotseat game. Autoplay runs the computer players; this plays any seat
// still waiting for input with agent.js decisions. Needs globalThis.__ollama.
// With __EXPLORE__ true it often picks a non-default option, to exercise war, diplomacy and the rest.
(() => {
  clearInterval(globalThis.__ff);
  const stats = (globalThis.__ffStats = globalThis.__ffStats || { turns: 0, failures: {}, stuck: [], used: {} });
  let last = '';
  let repeats = 0;
  const pick = (d) => {
    const preferred = __PREFER__ && d.options.find((o) => __PREFER__.test(o.label));
    if (preferred) return preferred;
    const fallback = d.options.find((o) => o.key === d.default);
    if (!__EXPLORE__ || Math.random() > 0.5) return fallback;
    const choices = d.options.filter((o) => o.action.name !== 'RAZE');
    return choices[Math.floor(Math.random() * choices.length)];
  };
  globalThis.__ff = setInterval(() => {
    document.querySelectorAll('hotseat-curtain').forEach((e) => e.remove());
    if (!UI.isInGame() || UI.getGameLoadingState() !== 8) return;
    const pid = GameContext.localPlayerID;
    const p = Players.get(pid);
    const A = globalThis.__ollama;
    if (p && p.isHuman && !p.isAlive) { A.leaveDefeat(pid); return; }
    if (!p || !p.isHuman || !p.isTurnActive || GameContext.hasSentTurnComplete()) return;
    try {
      for (const d of A.decisions(pid)) {
        const option = pick(d);
        if (option.action.type === 'no_action') continue;
        stats.used[option.action.type] = (stats.used[option.action.type] || 0) + 1;
        const r = A.execute(pid, option.action);
        if (!r.ok) {
          const key = option.action.type + ': ' + r.reason;
          stats.failures[key] = (stats.failures[key] || 0) + 1;
        }
      }
      A.unstick(pid);
      const ended = A.endTurn(pid);
      if (ended.ok) {
        stats.turns++;
      } else {
        const key = Game.turn + ':' + pid + ':' + ended.reason;
        repeats = key === last ? repeats + 1 : 0;
        last = key;
        if (repeats === 15) stats.stuck.push(key);
      }
    } catch (e) {
      const key = String(e.message || e) + ' ' + String(e.stack || '').slice(0, 200);
      stats.failures[key] = (stats.failures[key] || 0) + 1;
    }
  }, 700);
  return 'fast-forward on';
})()
