// Hotseat lobby panel: Traditional AI or Ollama for the model's seat, plus model and thinking level.
//
// Mod scripts have no network access, so the helper program (bridge/menu.py) talks
// to this panel through two globals in the same UI context:
//   __ollamaHost    written by the helper: seat, models, current choice, config path
//   __ollamaRequest written here: the player's new model or thinking choice
(() => {
  const PANEL_ID = 'ollama-lobby-panel';
  const STALE_MS = 5000;
  const DEFAULT_SEAT = 1;

  const host = () => {
    const h = globalThis.__ollamaHost;
    return h && Date.now() - h.at < STALE_MS ? h : null;
  };
  const thinkValue = (label) => (label === 'off' ? false : label);
  const thinkLabel = (value) => (value === false ? 'off' : value === true ? 'on' : String(value));
  const selectedLabel = (dropdown) => {
    const item = JSON.parse(dropdown.dataset.items || '[]')[Number(dropdown.getAttribute('selected-item-index'))];
    return item ? item.label : null;
  };

  const setItems = (dropdown, labels, selected) => {
    const items = JSON.stringify(labels.map((label) => ({ label })));
    if (dropdown.dataset.items !== items) {
      dropdown.dataset.items = items;
      dropdown.setAttribute('dropdown-items', items);
    }
    if (selected >= 0 && dropdown.getAttribute('selected-item-index') !== String(selected)) {
      dropdown.setAttribute('selected-item-index', String(selected));
    }
  };

  const row = (panel, id, caption) => {
    const line = document.createElement('div');
    line.style.cssText = 'display:flex;flex-direction:row;align-items:center;margin-bottom:0.5rem;';
    const label = document.createElement('div');
    label.style.cssText = 'width:6rem;';
    label.textContent = caption;
    const dropdown = document.createElement('fxs-dropdown');
    dropdown.id = id;
    dropdown.style.cssText = 'width:18rem;';
    line.appendChild(label);
    line.appendChild(dropdown);
    panel.appendChild(line);
    return dropdown;
  };

  const build = (lobby) => {
    const seat = (host() || {}).seat ?? DEFAULT_SEAT;
    const panel = document.createElement('div');
    panel.id = PANEL_ID;
    panel.style.cssText = 'position:absolute;right:1rem;bottom:1rem;z-index:100;display:flex;flex-direction:column;'
      + 'padding:1rem;background-color:rgba(16,20,24,0.95);border:2px solid #8c7e62;color:#e8d9b0;pointer-events:auto;';
    const title = document.createElement('div');
    title.style.cssText = 'font-size:1.4rem;margin-bottom:0.75rem;';
    title.textContent = Locale.compose('LOC_OLLAMA_PANEL_TITLE');
    panel.appendChild(title);
    // The controller row is always labelled "Player N" (the seat number);
    // the model the helper is running is picked in the Model row below.
    const controller = row(panel, 'ollama-controller',
      Locale.compose('LOC_OLLAMA_PANEL_CONTROLLER', String(seat + 1)));
    const model = row(panel, 'ollama-model', Locale.compose('LOC_OLLAMA_PANEL_MODEL'));
    const thinking = row(panel, 'ollama-thinking', Locale.compose('LOC_OLLAMA_PANEL_THINKING'));
    const status = document.createElement('div');
    status.id = 'ollama-status';
    status.style.cssText = 'max-width:24rem;margin-top:0.25rem;';
    panel.appendChild(status);

    let shownController = -1;
    let pendingUntil = 0;

    controller.addEventListener('dropdown-selection-change', (event) => {
      const wantsOllama = event.detail.selectedIndex === 1;
      if (event.detail.selectedIndex === shownController) return;
      // Without the helper an Ollama seat would never move, so it stays with the game's AI.
      // (Cancelling the event would not work: fxs-dropdown still shows the cancelled choice.)
      if (wantsOllama && !host()) {
        setTimeout(() => controller.setAttribute('selected-item-index', '0'), 0);
        return;
      }
      shownController = event.detail.selectedIndex;
      Configuration.editPlayer(seat).setSlotStatus(wantsOllama ? SlotStatus.SS_TAKEN : SlotStatus.SS_COMPUTER);
      pendingUntil = Date.now() + 2000;
    });
    // The dropdown applies its new index after the event, so read the choice on the next tick.
    const request = () => setTimeout(() => {
      const h = host();
      if (!h) return;
      const chosen = selectedLabel(model) ?? h.model;
      const level = selectedLabel(thinking);
      const think = level === null ? h.think : thinkValue(level);
      if (chosen === h.model && think === h.think) return;
      globalThis.__ollamaRequest = { model: chosen, think };
      pendingUntil = Date.now() + 3000;
    }, 0);
    model.addEventListener('dropdown-selection-change', request);
    thinking.addEventListener('dropdown-selection-change', request);

    const refresh = () => {
      if (!panel.isConnected) return;
      const h = host();
      if (Date.now() >= pendingUntil) {
        if (controller.childNodes[0].textContent !== `Player ${seat + 1}`) {
          controller.childNodes[0].textContent = Locale.compose('LOC_OLLAMA_PANEL_CONTROLLER', String(seat + 1));
        }
        shownController = Configuration.getPlayer(seat).isHuman ? 1 : 0;
        setItems(controller, [Locale.compose('LOC_OLLAMA_PANEL_TRADITIONAL'), Locale.compose('LOC_OLLAMA_PANEL_OLLAMA')],
          shownController);
        const known = h || globalThis.__ollamaHost;
        if (known) {
          const models = known.models.length ? known.models : [known.model];
          setItems(model, models, models.indexOf(known.model));
          const levels = [...known.thinkValues, 'off'];
          setItems(thinking, levels, levels.indexOf(thinkLabel(known.think)));
        }
      }
      model.setAttribute('disabled', String(!h));
      thinking.setAttribute('disabled', String(!h));
      status.textContent = !h ? Locale.compose('LOC_OLLAMA_PANEL_NO_BRIDGE')
        : h.error ? Locale.compose('LOC_OLLAMA_PANEL_PROBLEM', h.error)
          : Locale.compose('LOC_OLLAMA_PANEL_READY');
      setTimeout(refresh, 500);
    };
    lobby.appendChild(panel);
    refresh();
  };

  const watch = () => {
    const lobby = document.querySelector('screen-mp-lobby');
    if (lobby && Configuration.getGame().isHotseat && !document.getElementById(PANEL_ID)) build(lobby);
  };

  if (globalThis.__ollamaLobbyTimer) clearInterval(globalThis.__ollamaLobbyTimer);
  globalThis.__ollamaLobbyTimer = setInterval(watch, 500);
})();
