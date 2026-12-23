(() => {
  const t = (name) => { try { return typeof globalThis[name]; } catch (e) { return 'error:' + e; } };
  const names = ['fetch', 'WebSocket', 'XMLHttpRequest', 'localStorage', 'sessionStorage', 'indexedDB',
    'require', 'process', 'Worker', 'FileReader', 'engine', 'Game', 'GameContext', 'Players', 'Configuration',
    'GameSetup', 'Network', 'UI', 'Autoplay', 'Automation', 'Online', 'Modding', 'GameStateStorage', 'UnitOperations'];
  const out = {};
  for (const n of names) out[n] = t(n);
  out.isInShell = UI.isInShell();
  out.userAgent = navigator.userAgent;
  out.href = location.href;
  out.GameModeTypes = typeof GameModeTypes !== 'undefined' ? Object.keys(GameModeTypes) : null;
  out.ServerType = typeof ServerType !== 'undefined' ? ServerType : null;
  out.SlotStatus = typeof SlotStatus !== 'undefined' ? SlotStatus : null;
  out.NetworkKeys = Object.getOwnPropertyNames(Object.getPrototypeOf(Network)).concat(Object.keys(Network));
  out.ConfigurationKeys = Object.keys(Configuration);
  return JSON.stringify(out);
})()
