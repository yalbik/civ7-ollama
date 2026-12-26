// Game-side half of the bridge, injected into the UI context as globalThis.__ollama.
//
// Rules enforced here as well as in Python:
//   * every mutation requires the given seat to be the active local player;
//   * every operation is checked with canStart() before sendRequest();
//   * snapshots contain only what that player has revealed or can see.
//
// Operation argument shapes follow petershk/civ7-autopilot bot.js / bot2.js
// (MIT, (c) 2026 Hermann Peterscheck).
(() => {
  const INV = { X: -9999, Y: -9999, UnitAbilityType: -1 };
  const safe = (f, d = null) => { try { const v = f(); return v === undefined ? d : v; } catch (e) { return d; } };
  const text = (loc) => {
    if (!loc) return '';
    return String(safe(() => Locale.compose(loc), loc))
      .replace(/\[icon:YIELD_([A-Za-z_]+)\]/g, (m, a) => ' ' + a.toLowerCase().replace(/_/g, ' ') + ' ')
      .replace(/\[[^\]]*\]/g, ' ')
      .replace(/\s+/g, ' ')
      .replace(/ ([.,:;)])/g, '$1')
      .trim()
      .slice(0, 400);
  };
  const info = (table, key) => safe(() => GameInfo[table].lookup(key));
  const at = (l) => (l ? [l.x, l.y] : null);
  const same = (a, b) => !!a && !!b && a.owner === b.owner && a.id === b.id && a.type === b.type;
  const dist = (a, b) => GameplayMap.getPlotDistance(a.x, a.y, b.x, b.y);
  const revealed = (pid, x, y) => GameplayMap.getRevealedState(pid, x, y);
  const canSee = (pid, x, y) => revealed(pid, x, y) === RevealedStates.VISIBLE;

  const A = {};

  // ------------------------------------------------------------------ seat
  const requireSeat = (pid) => {
    if (!UI.isInGame() || GameContext.localPlayerID !== pid) throw new Error('seat ' + pid + ' is not the local player');
    const p = Players.get(pid);
    if (!p || !p.isTurnActive) throw new Error('seat ' + pid + ' has no active turn');
    if (safe(() => GameContext.hasSentTurnComplete(), false)) throw new Error('turn already completed');
    return p;
  };
  const ownUnit = (pid, id) => {
    const u = Players.get(pid).Units.getUnits().find((v) => same(v.id, id));
    if (!u) throw new Error('unit is not owned by seat ' + pid);
    return u;
  };
  const ownCity = (pid, id) => {
    const c = Players.get(pid).Cities.getCities().find((v) => same(v.id, id));
    if (!c) throw new Error('city is not owned by seat ' + pid);
    return c;
  };

  // ------------------------------------------------------------------ status
  A.blocking = (pid) => {
    const t = Game.Notifications.getEndTurnBlockingType(pid);
    const k = Object.keys(EndTurnBlockingTypes).find((n) => EndTurnBlockingTypes[n] === t);
    if (k) return k;
    const id = safe(() => Game.Notifications.findEndTurnBlocking(pid, t));
    return id ? safe(() => Game.Notifications.getTypeName(Game.Notifications.find(id).Type), 'UNKNOWN') : 'UNKNOWN';
  };

  A.status = () => {
    const out = {
      inShell: UI.isInShell(), inGame: UI.isInGame() && typeof Game !== 'undefined', load: UI.getGameLoadingState(),
      curtain: !!document.getElementById('hotseat-screen-curtain'),
    };
    if (!out.inGame) return out;
    const cfg = Configuration.getGame();
    out.isHotseat = !!cfg.isHotseat;
    out.humans = Array.from(cfg.humanPlayerIDs || []);
    out.gameId = String(safe(() => cfg.gameSeed, 0)) + '-' + String(safe(() => Configuration.getMap().mapSeed, 0));
    out.turn = Game.turn;
    out.age = safe(() => GameInfo.Ages.lookup(Game.age).AgeType);
    out.local = GameContext.localPlayerID;
    const p = Players.get(out.local);
    out.alive = !!safe(() => p.isAlive, true);
    out.active = !!safe(() => p.isTurnActive, false);
    out.sent = !!safe(() => GameContext.hasSentTurnComplete(), false);
    out.blocking = safe(() => A.blocking(out.local), 'UNKNOWN');
    const win = out.age === 'AGE_MODERN' && safe(() => Game.VictoryManager.getVictories().find((v) => v.place === 1));
    if (win) {
      const kind = String(safe(() => info('Victories', win.victory).VictoryClassType, '')).replace('VICTORY_CLASS_', '').toLowerCase();
      const winners = Players.getAlive().filter((o) => o.isMajor && o.team === win.team).map((o) => playerName(o.id) || `player ${o.id + 1}`);
      out.victory = `${winners.join(' and ')} won the game (${kind || 'final'} victory)`;
    }
    return out;
  };

  // Hotseat hands each human a curtain. The model's seat gets an opaque cover of its own,
  // so its map stays hidden from the person at the keyboard, and then the game's curtain is
  // dismissed the normal way. Leaving the game's curtain up instead stacks a new one each turn.
  const COVER_ID = 'ollama-cover';
  const blockInput = (e) => { e.stopImmediatePropagation(); e.preventDefault(); };
  const removeCover = () => {
    document.getElementById(COVER_ID)?.remove();
    window.removeEventListener('engine-input', blockInput, true);
    if (globalThis.__ollamaCoverTimer) clearInterval(globalThis.__ollamaCoverTimer);
    globalThis.__ollamaCoverTimer = null;
  };
  const showCover = (pid, message) => {
    let cover = document.getElementById(COVER_ID);
    if (!cover) {
      cover = document.createElement('div');
      cover.id = COVER_ID;
      cover.style.cssText = 'position:fixed;left:0;top:0;width:100%;height:100%;z-index:100000;background-color:#101418;'
        + 'display:flex;flex-direction:column;align-items:center;justify-content:center;color:#e8d9b0;font-size:2rem;pointer-events:auto;';
      cover.appendChild(document.createElement('div'));
      document.body.appendChild(cover);
      window.addEventListener('engine-input', blockInput, true);
      // Lift the cover only once another player's curtain is up, so AI turns stay hidden too.
      globalThis.__ollamaCoverTimer = setInterval(() => {
        const other = !UI.isInGame() || GameContext.localPlayerID !== pid;
        if (other && (!UI.isInGame() || document.getElementById('hotseat-screen-curtain'))) removeCover();
      }, 200);
    }
    cover.firstChild.textContent = message;
  };

  A.takeSeat = (pid, message) => {
    const p = requireSeat(pid);
    showCover(pid, message);
    const curtains = document.querySelectorAll('hotseat-curtain');
    curtains.forEach((e) => e.remove());
    const r = Game.PlayerOperations.canStart(pid, PlayerOperationTypes.ACKNOWLEDGE_TURN_START, {}, false);
    if (r.Success) Game.PlayerOperations.sendRequest(pid, PlayerOperationTypes.ACKNOWLEDGE_TURN_START, {});
    return { curtains: curtains.length, active: !!p.isTurnActive };
  };
  A.setCover = (message) => {
    const cover = document.getElementById(COVER_ID);
    if (cover) cover.firstChild.textContent = message;
    return !!cover;
  };
  A.releaseSeat = () => { removeCover(); return true; };

  // A conquered seat gets the game's end screens. Close them and hand on the turn, as the
  // screen's own "Next Turn" button does for a defeated hotseat player.
  A.leaveDefeat = (pid) => {
    if (GameContext.localPlayerID !== pid || safe(() => Players.get(pid).isAlive, true)) return false;
    if (!safe(() => GameContext.hasSentTurnComplete(), false)) GameContext.sendTurnComplete();
    Promise.all([import('/core/ui/context-manager/context-manager.js'), import('/core/ui/context-manager/display-queue-manager.js'),
      import('/core/ui/interface-modes/interface-modes.js')]).then(([cm, dq, im]) => {
      for (const tag of ['screen-victory-progress', 'endgame-screen']) if (document.querySelector(tag)) cm.ContextManager.pop(tag);
      dq.DisplayQueueManager.closeMatching('EndgameScreen');
      im.InterfaceMode.switchToDefault();
    });
    document.querySelectorAll('hotseat-curtain').forEach((e) => e.remove());
    return true;
  };

  // ------------------------------------------------------------------ snapshot
  const unitInfo = (u) => {
    const d = info('Units', u.type) || {};
    return {
      id: u.id, type: String(d.UnitType || '?').replace('UNIT_', ''), at: at(u.location),
      moves: safe(() => u.Movement.movementMovesRemaining, 0),
      hp: safe(() => u.Health.maxDamage - u.Health.damage), maxHp: safe(() => u.Health.maxDamage),
      civilian: safe(() => d.CoreClass === 'CORE_CLASS_CIVILIAN', false), founder: !!d.FoundCity,
    };
  };

  const queueOf = (c) => {
    const q = safe(() => c.BuildQueue.getQueue(), []) || [];
    if (!q.length) return null;
    const type = safe(() => c.BuildQueue.currentProductionTypeHash);
    const d = info('Constructibles', type) || info('Units', type) || info('Projects', type);
    return { item: d ? text(d.Name) : 'something', turns: safe(() => c.BuildQueue.currentTurnsLeft) };
  };

  const yieldOf = (p, name) => safe(() => Math.round(p.Stats.getNetYield(YieldTypes[name]) * 10) / 10);

  const metPlayers = (pid) => {
    const me = Players.get(pid);
    return Players.getAlive().filter((o) => o.id !== pid && safe(() => me.Diplomacy.hasMet(o.id), false)).map((o) => ({
      id: o.id,
      name: text(o.isMajor ? o.leaderName : o.name),
      civ: text(o.civilizationName),
      kind: o.isMajor ? 'major' : o.isIndependent ? 'independent' : 'city-state',
      atWar: !!safe(() => me.Diplomacy.isAtWarWith(o.id), false),
    }));
  };

  // Foreign units and settlements in plots the player can currently see / has revealed.
  const sightings = (pid) => {
    const me = Players.get(pid);
    const anchors = me.Units.getUnits().map((u) => u.location).concat(me.Cities.getCities().map((c) => c.location));
    const near = (l) => anchors.reduce((m, a) => Math.min(m, dist(a, l)), 99);
    const units = [];
    const cities = [];
    for (const o of Players.getAlive()) {
      if (o.id === pid) continue;
      for (const u of safe(() => o.Units.getUnits(), []) || []) {
        const l = u.location;
        if (!canSee(pid, l.x, l.y) || !safe(() => Visibility.isVisible(pid, u.id), false)) continue;
        const d = info('Units', u.type) || {};
        units.push({
          owner: o.id, type: String(d.UnitType || '?').replace('UNIT_', ''), at: at(l), distance: near(l),
          hostile: !!(safe(() => me.Diplomacy.isAtWarWith(o.id), false) || o.isIndependent || o.isBarbarian),
        });
      }
      for (const c of safe(() => o.Cities.getCities(), []) || []) {
        const l = c.location;
        if (revealed(pid, l.x, l.y) === RevealedStates.HIDDEN) continue;
        cities.push({ owner: o.id, at: at(l), distance: near(l), visible: canSee(pid, l.x, l.y) });
      }
    }
    units.sort((a, b) => a.distance - b.distance);
    return { units: units.slice(0, 40), cities: cities.slice(0, 30) };
  };

  const plotFacts = (pid, x, y) => {
    if (revealed(pid, x, y) === RevealedStates.HIDDEN) return { unexplored: true };
    const t = safe(() => info('Terrains', GameplayMap.getTerrainType(x, y)).TerrainType.replace('TERRAIN_', ''));
    const f = safe(() => { const v = GameplayMap.getFeatureType(x, y); return v >= 0 ? info('Features', v).FeatureType.replace('FEATURE_', '') : null; });
    const r = safe(() => { const v = GameplayMap.getResourceType(x, y); return v >= 0 ? info('Resources', v).ResourceType.replace('RESOURCE_', '') : null; });
    const out = { terrain: t };
    if (f) out.feature = f;
    if (r) out.resource = r;
    if (safe(() => GameplayMap.isRiver(x, y), false) || safe(() => GameplayMap.isNavigableRiver(x, y), false)) out.river = true;
    return out;
  };

  const resourcesNear = (pid, centers, radius) => {
    const seen = new Set();
    const out = [];
    for (const c of centers) {
      for (const i of safe(() => GameplayMap.getPlotIndicesInRadius(c.x, c.y, radius), []) || []) {
        if (seen.has(i)) continue;
        seen.add(i);
        const l = GameplayMap.getLocationFromIndex(i);
        const facts = plotFacts(pid, l.x, l.y);
        if (facts.resource) out.push({ at: [l.x, l.y], resource: facts.resource });
      }
    }
    return out.slice(0, 40);
  };

  const rules = () => ({
    victories: Array.from(GameInfo.Victories).map((v) => ({ type: v.VictoryType, name: text(v.Name), rule: text(v.Description) })),
  });

  // Victory standings for this player only, from whatever score API the build
  // exposes. Returns [] when the API is absent; never guesses rival scores.
  const victoryStandings = (p) => {
    const out = [];
    for (const v of Array.from(GameInfo.Victories)) {
      const score = safe(() => {
        const api = p.Victories;
        if (!api) return null;
        if (typeof api.getScore === 'function') return api.getScore(v.VictoryType);
        if (typeof api.getVictoryScore === 'function') return api.getVictoryScore(v.VictoryType);
        if (typeof api.getProgress === 'function') return api.getProgress(v.VictoryType);
        return null;
      }, null);
      const rank = safe(() => {
        const api = p.Victories;
        if (!api || typeof api.getRank !== 'function') return null;
        return api.getRank(v.VictoryType);
      }, null);
      if (typeof score === 'number' && typeof rank === 'number') {
        out.push({ type: v.VictoryType, rank, score });
      }
    }
    return out;
  };

  const identity = (p) => {
    const leader = info('Leaders', p.leaderType) || {};
    const civ = info('Civilizations', p.civilizationType) || {};
    const traits = (table, column, value) => Array.from(GameInfo[table]).filter((t) => t[column] === value).map((t) => {
      const d = info('Traits', t.TraitType);
      if (d && d.Description) return (d.Name ? text(d.Name) + ': ' : '') + text(d.Description);
      return t.TraitType.replace('TRAIT_', '').toLowerCase().replace(/_/g, ' ');
    });
    return {
      leaderType: leader.LeaderType, leader: text(leader.Name), civType: civ.CivilizationType, civ: text(civ.Name),
      leaderTraits: safe(() => traits('LeaderTraits', 'LeaderType', leader.LeaderType), []),
      civTraits: safe(() => traits('CivilizationTraits', 'CivilizationType', civ.CivilizationType), []),
    };
  };

  A.snapshot = (pid) => {
    const p = requireSeat(pid);
    const age = safe(() => GameInfo.Ages.lookup(Game.age).AgeType);
    const cities = p.Cities.getCities();
    const units = p.Units.getUnits();
    return {
      turn: Game.turn,
      age,
      ageProgress: safe(() => [Game.AgeProgressManager.getCurrentAgeProgressionPoints(), Game.AgeProgressManager.getMaxAgeProgressionPoints()]),
      me: identity(p),
      mapSize: [GameplayMap.getGridWidth(), GameplayMap.getGridHeight()],
      economy: {
        gold: safe(() => Math.round(p.Treasury.goldBalance)),
        influence: safe(() => Math.round(p.DiplomacyTreasury.diplomacyBalance)),
        goldPerTurn: yieldOf(p, 'YIELD_GOLD'), science: yieldOf(p, 'YIELD_SCIENCE'), culture: yieldOf(p, 'YIELD_CULTURE'),
        production: yieldOf(p, 'YIELD_PRODUCTION'), food: yieldOf(p, 'YIELD_FOOD'), happiness: yieldOf(p, 'YIELD_HAPPINESS'),
      },
      settlements: { count: safe(() => p.Stats.numSettlements, cities.length), cap: safe(() => p.Stats.settlementCap) },
      cities: cities.map((c) => ({
        id: c.id, name: text(c.name), town: !!c.isTown, capital: !!safe(() => c.isCapital, false), at: at(c.location),
        population: safe(() => c.population), queue: queueOf(c), unrest: !!safe(() => c.Happiness.hasUnrest, false),
      })),
      units: units.map(unitInfo),
      research: {
        tech: safe(() => { const n = p.Techs.getTargetNode?.(); const c = p.Techs.getResearching?.(); return nodeName(c) || nodeName(n); }),
        civic: safe(() => { const n = p.Culture.getTargetNode?.(); const c = p.Culture.getResearching?.(); return nodeName(c) || nodeName(n); }),
      },
      victoryStandings: safe(() => victoryStandings(p), []),
      events: safe(() => trackEvents(pid, p), []),
      known: metPlayers(pid),
      seen: sightings(pid),
      resources: resourcesNear(pid, cities.map((c) => c.location).concat(units.map((u) => u.location)), 4),
      rules: rules(),
      tree: {
        tech: safe(() => treeNames([p.Techs.getTreeType()]), []),
        civic: safe(() => treeNames(Array.from(p.Culture.getAvailableTrees())), []),
      },
    };
  };

  // Every node of the given progression trees, so long-term priorities can name later research.
  function treeNames(trees) {
    return trees.flatMap((tree) => (Game.ProgressionTrees.getTreeStructure(tree) || []).map((n) => nodeName(n.nodeType))).filter(Boolean);
  }

  function nodeName(node) {
    if (node === null || node === undefined) return null;
    const type = typeof node === 'object' ? node.type ?? node.nodeType : node;
    const d = info('ProgressionTreeNodes', type);
    return d ? text(d.Name) : null;
  }

  // ------------------------------------------------------------------ decisions
  // Each decision: {key, kind, subject, options:[{key, label, action, tags}], default}
  const decision = (list, key, kind, subject, options, preferred) => {
    if (!options.length) return;
    options.forEach((o, i) => { o.key = 'o' + (i + 1); });
    const chosen = (preferred && options.find(preferred)) || options[0];
    list.push({ key, kind, subject, options, default: chosen.key });
  };

  const military = (d) => !!d && d.CoreClass !== 'CORE_CLASS_CIVILIAN' && !d.FoundCity;

  const bestPlot = (c, def, plots) => {
    const all = safe(() => c.Yields.calculateAllBuildingsPlacements());
    const entry = all && all.buildings ? all.buildings.find((b) => b.constructibleType === def.$hash) : null;
    let best = plots[0];
    let value = -1e9;
    for (const pl of (entry && entry.placements) || []) {
      if (!plots.includes(pl.plotID)) continue;
      const v = (pl.yieldChanges || []).reduce((a, b) => a + (typeof b === 'number' ? b : 0), 0);
      if (v > value) { value = v; best = pl.plotID; }
    }
    return best;
  };

  const productionOptions = (p, c) => {
    const options = [];
    const query = (kind) => safe(() => Game.CityOperations.canStartQuery(c.id, CityOperationTypes.BUILD, kind), []) || [];
    for (const { index, result } of query(CityQueryType.Unit)) {
      const d = info('Units', index);
      if (!d || !result.Success) continue;
      const args = { UnitType: GameInfo.Types.lookup(d.UnitType).Hash };
      if (!Game.CityOperations.canStart(c.id, CityOperationTypes.BUILD, args, false).Success) continue;
      const turns = safe(() => c.BuildQueue.getTurnsLeft(d.UnitType));
      const tags = [d.FoundCity ? 'settler' : String(d.UnitType).includes('SCOUT') ? 'scout' : military(d) ? 'military' : 'civilian'];
      options.push({
        label: `Train ${text(d.Name)} (${tags[0]}, ${turns} turns) ${text(d.Description)}`.trim(),
        action: { type: 'set_production', city: c.id, item: d.UnitType, args }, tags, turns,
      });
    }
    for (const { index, result } of query(CityQueryType.Constructible)) {
      const d = info('Constructibles', index);
      if (!d || !result.Success || result.InQueue) continue;
      const plots = [...(result.Plots || []), ...(result.ExpandUrbanPlots || [])];
      if (!plots.length) continue;
      const plot = result.InProgress && result.Plots && result.Plots.length ? result.Plots[0] : bestPlot(c, d, plots);
      const l = GameplayMap.getLocationFromIndex(plot);
      const args = { ConstructibleType: GameInfo.Types.lookup(d.ConstructibleType).Hash, X: l.x, Y: l.y };
      if (!Game.CityOperations.canStart(c.id, CityOperationTypes.BUILD, args, false).Success) continue;
      const wonder = d.ConstructibleClass === 'WONDER';
      const tags = [wonder ? 'wonder' : 'building'];
      const turns = safe(() => c.BuildQueue.getTurnsLeft(d.ConstructibleType));
      options.push({
        label: `Build ${text(d.Name)} (${tags[0]}, ${turns} turns) ${text(d.Description)}`.trim(),
        action: { type: 'set_production', city: c.id, item: d.ConstructibleType, args }, tags, turns,
      });
    }
    for (const pr of GameInfo.Projects) {
      if (pr.CityOnly && c.isTown) continue;
      const args = { ProjectType: pr.$index };
      const r = safe(() => Game.CityOperations.canStart(c.id, CityOperationTypes.BUILD, args, false));
      if (!r || !r.Success || (r.Requirements && (r.Requirements.FullFailure || r.Requirements.MeetsRequirements === false))) continue;
      options.push({
        label: `Project ${text(pr.Name)} (${safe(() => c.BuildQueue.getTurnsLeft(pr.ProjectType))} turns)`,
        action: { type: 'set_production', city: c.id, item: pr.ProjectType, args: { ProjectType: GameInfo.Types.lookup(pr.ProjectType).Hash } },
        tags: ['project'],
      });
    }
    // Scouts last, so that they are never what a fallback picks first.
    return options.sort((a, b) => a.tags.includes('scout') - b.tags.includes('scout')).slice(0, 30);
  };

  const researchOptions = (p, isTech) => {
    const source = isTech ? p.Techs : p.Culture;
    const op = isTech ? PlayerOperationTypes.SET_TECH_TREE_NODE : PlayerOperationTypes.SET_CULTURE_TREE_NODE;
    const out = [];
    for (const node of safe(() => source.getAllAvailableNodeTypes(), []) || []) {
      const d = info('ProgressionTreeNodes', node);
      if (!d) continue;
      const args = { ProgressionTreeNodeType: d.$hash };
      if (!Game.PlayerOperations.canStart(p.id, op, args, false).Success) continue;
      const depth = safe(() => Game.ProgressionTrees.getNode(p.id, node).depthUnlocked, 0);
      const unlocks = Array.from(GameInfo.ProgressionTreeNodeUnlocks)
        .filter((u) => u.ProgressionTreeNodeType === d.ProgressionTreeNodeType && !u.Hidden && u.UnlockDepth === depth + 1)
        .map((u) => {
          const table = { KIND_UNIT: 'Units', KIND_CONSTRUCTIBLE: 'Constructibles', KIND_TRADITION: 'Traditions', KIND_PROJECT: 'Projects' }[u.TargetKind];
          const t = table ? info(table, u.TargetType) : null;
          return t ? text(t.Name) : null;
        }).filter(Boolean).slice(0, 6);
      const turns = safe(() => source.getTurnsForNode(node));
      out.push({
        label: `${text(d.Name)}${depth > 0 ? ' (mastery)' : ''} (${turns} turns) unlocks: ${unlocks.join(', ') || 'modifiers'}`,
        action: { type: isTech ? 'set_tech' : 'set_civic', node: d.ProgressionTreeNodeType, args },
        tags: [isTech ? 'tech' : 'civic'], turns,
      });
    }
    return out;
  };

  const notificationsOf = (pid) => (Game.Notifications.getIdsForPlayer(pid) || []).map((id) => {
    const n = safe(() => Game.Notifications.find(id)) || {};
    return { id, raw: n, type: safe(() => Game.Notifications.getTypeName(n.Type), '?'), blocks: !!safe(() => Game.Notifications.getBlocksTurnAdvancement(id), false) };
  });

  // What happened while this seat was not playing: units and settlements
  // lost, wars declared or ended, new contacts. Without this the model
  // never learns a settler was killed or a city was taken; it only sees
  // the unit or city missing and has to guess. Two sources, both safe:
  // the game's notification queue (each id reported once) and a diff of
  // the unit/city roster against the previous snapshot, which only fires
  // when the turn advances, so re-snapshotting within a turn never
  // re-reports the same loss. Age transitions reset the roster, so they
  // reseed without events.
  const EVENT_KINDS = [
    [/UNIT.*(LOST|DESTROYED|KILLED|DEATH)/, 'unit_lost', 'a unit was destroyed'],
    [/CITY.*LOST|SETTLEMENT.*LOST|CITY.*CAPTURED_BY/, 'city_lost', 'a settlement was lost'],
    [/CITY.*CAPTURED|SETTLEMENT.*CAPTURED|CONQUERED/, 'city_gained', 'a settlement was captured'],
    [/DECLARED_WAR|WAR_DECLARED|WAR_START/, 'war_declared', 'a war was declared'],
    [/WAR_ENDED|PEACE_TREATY|CEASEFIRE/, 'war_ended', 'a war ended'],
    [/PLAYER_MET/, 'player_met', 'a new leader was met'],
  ];
  const trackEvents = (pid, p) => {
    const events = [];
    const seen = globalThis.__ollamaSeenNotes = globalThis.__ollamaSeenNotes || new Set();
    for (const n of notificationsOf(pid)) {
      if (seen.has(n.id)) continue;
      seen.add(n.id);
      for (const [pattern, kind, label] of EVENT_KINDS) {
        if (pattern.test(n.type)) { events.push({ kind, text: `${label} (notification: ${n.type})` }); break; }
      }
    }
    if (seen.size > 200) for (const id of [...seen].slice(0, seen.size - 200)) seen.delete(id);
    const age = safe(() => GameInfo.Ages.lookup(Game.age).AgeType);
    const units = p.Units.getUnits().map((u) => ({
      key: `${u.id.owner}:${u.id.id}:${u.id.type}`,
      label: String(((info('Units', u.type) || {}).UnitType || 'unit')).replace('UNIT_', ''),
      at: at(u.location),
    }));
    const cities = p.Cities.getCities().map((c) => ({ key: `${c.id.owner}:${c.id.id}:${c.id.type}`, at: at(c.location) }));
    const war = {};
    for (const o of Players.getAlive()) {
      if (o.id !== pid) war[o.id] = !!safe(() => p.Diplomacy.isAtWarWith(o.id), false);
    }
    const state = globalThis.__ollamaRoster = globalThis.__ollamaRoster || {};
    const previous = state[pid];
    if (!previous || previous.turn === Game.turn || previous.age !== age) {
      // First snapshot, or already diffed this turn, or an age transition:
      // seed the roster and report nothing.
      state[pid] = { turn: Game.turn, age, units, cities, war };
      return events;
    }
    if (previous.turn < Game.turn) {
      const unitKeys = new Set(units.map((u) => u.key));
      for (const gone of previous.units) {
        if (!unitKeys.has(gone.key) && gone.at) {
          events.push({ kind: 'unit_lost', text: `Your ${gone.label} at (${gone.at[0]},${gone.at[1]}) was destroyed.` });
        }
      }
      const cityKeys = new Set(cities.map((c) => c.key));
      for (const gone of previous.cities) {
        if (!cityKeys.has(gone.key) && gone.at) {
          events.push({ kind: 'city_lost', text: `Your settlement at (${gone.at[0]},${gone.at[1]}) was lost.` });
        }
      }
      const previousCityKeys = new Set(previous.cities.map((c) => c.key));
      for (const fresh of cities) {
        if (!previousCityKeys.has(fresh.key) && fresh.at) {
          events.push({ kind: 'city_gained', text: `Your settlement at (${fresh.at[0]},${fresh.at[1]}) was founded or captured.` });
        }
      }
      for (const [other, atWar] of Object.entries(war)) {
        if (previous.war[other] === atWar) continue;
        const name = playerName(Number(other));
        events.push({ kind: atWar ? 'war_declared' : 'war_ended',
          text: atWar ? `${name} declared war on you.` : `The war with ${name} ended.` });
      }
    }
    state[pid] = { turn: Game.turn, age, units, cities, war };
    return events;
  };

  const populationOptions = (pid, c) => {
    const r = Game.CityCommands.canStart(c.id, CityCommandTypes.EXPAND, {}, false);
    const out = [];
    (r.Plots || []).forEach((plot, i) => {
      const l = GameplayMap.getLocationFromIndex(plot);
      const facts = plotFacts(pid, l.x, l.y);
      const improvement = safe(() => text(info('Constructibles', r.ConstructibleTypes[i]).Name), 'improvement');
      out.push({
        label: `Grow onto (${l.x},${l.y}) ${facts.terrain || ''} ${facts.feature || ''} ${facts.river ? 'NAVIGABLE_RIVER ' : ''}${facts.resource ? 'with ' + facts.resource : ''} building ${improvement}`.replace(/\s+/g, ' '),
        action: { type: 'expand_city', city: c.id, x: l.x, y: l.y }, tags: facts.resource ? ['resource'] : [],
      });
    });
    return out.slice(0, 12);
  };

  const readyUnit = (u) => {
    if (safe(() => u.Movement.movementMovesRemaining, 0) <= 0) return false;
    const activity = safe(() => u.activityType);
    if (activity !== UnitActivityTypes.AWAKE && activity !== UnitActivityTypes.NONE) return false;
    const queued = safe(() => Units.getQueuedOperationDestination(u.id));
    // A queued move that the unit can still reach this turn is already an
    // order; one it cannot reach is stale, so give the unit a decision.
    return !(queued && queued.x >= 0 && safe(() => Units.getReachableMovement(u.id), []).some((i) => {
      const l = typeof i === 'number' ? GameplayMap.getLocationFromIndex(i) : i;
      return l && l.x === queued.x && l.y === queued.y;
    }));
  };

  const moveArgs = (x, y) => ({ X: x, Y: y, Modifiers: UnitOperationMoveModifiers.ATTACK + UnitOperationMoveModifiers.MOVE_IGNORE_UNEXPLORED_DESTINATION });

  const canMove = (p, u, x, y) => {
    const war = safe(() => p.Diplomacy.willMoveStartWar(u.id, { x, y }));
    if (war && war.Success) return false;
    return !!Game.UnitOperations.canStart(u.id, UnitOperationTypes.MOVE_TO, moveArgs(x, y), false).Success;
  };

  const UNIT_OPS = [
    ['UNITOPERATION_AUTOMATE_EXPLORE', 'Explore automatically', 'explore'],
    ['UNITOPERATION_REST_UNTIL_HEALED', 'Rest until healed', 'heal'],
    ['UNITOPERATION_FORTIFY', 'Fortify here and defend', 'fortify'],
    ['UNITOPERATION_ALERT', 'Sleep until an enemy appears', 'alert'],
    ['UNITOPERATION_SKIP_TURN', 'Do nothing this turn', 'skip'],
  ];

  const unitOptions = (p, u, warGoals = [], missions = []) => {
    const pid = p.id;
    const d = info('Units', u.type) || {};
    const here = u.location;
    const options = [];
    const kind = String(d.UnitType);
    if (d.FoundCity && Game.UnitOperations.canStart(u.id, 'UNITOPERATION_FOUND_CITY', INV, false).Success) {
      const spots = safe(() => p.AI.getBestSettleLocationsForSettler(5, here), []) || [];
      const recommended = spots.some((s) => s.location.x === here.x && s.location.y === here.y);
      const hereFacts = plotFacts(pid, here.x, here.y);
      const terrain = [hereFacts.terrain, hereFacts.feature, hereFacts.river ? 'NAVIGABLE_RIVER' : null,
                       hereFacts.resource].filter(Boolean).join(' ');
      const parts = spots.filter((s) => s.location.x === here.x && s.location.y === here.y)
        .flatMap((s) => (s.factors || []).map((f) => (f.positive ? '+' : '-') + text(f.title)));
      options.push({
        label: `Found a settlement here (${here.x},${here.y}) ${terrain}${recommended ? ' - a recommended site' : ''}${parts.length ? ' (' + parts.join('; ') + ')' : ''}`.replace(/\s+/g, ' '),
        action: { type: 'found_city', unit: u.id }, tags: ['found', ...(recommended ? ['recommended'] : [])],
      });
    }
    if (d.FoundCity) {
      for (const s of safe(() => p.AI.getBestSettleLocationsForSettler(3, here), []) || []) {
        const l = s.location;
        if (l.x === here.x && l.y === here.y) continue;
        const why = (s.factors || []).map((f) => (f.positive ? '+' : '-') + text(f.title)).join(', ');
        const march = marchOption(p, u, l, `recommended site (${why})`);
        if (march) options.push({ ...march, label: march.label.slice(0, 220) });
      }
    }
    options.push(...attackOptions(p, u));
    options.push(...specialOptions(p, u));
    if (/MERCHANT|TRADER/.test(kind)) options.push(...tradeOptions(p, u));
    if (/MISSIONARY|RELIGIOUS|APOSTLE/.test(kind)) {
      for (const t of missions.slice().sort((a, b) => dist(here, a.at) - dist(here, b.at)).slice(0, 3)) {
        const march = marchOption(p, u, t.at, `unconverted settlement ${t.label}`);
        if (march) options.push({ ...march, tags: ['mission', 'march'] });
      }
    }
    if (military(d)) {
      for (const t of warGoals.slice().sort((a, b) => dist(here, a.at) - dist(here, b.at)).slice(0, 3)) {
        const march = marchOption(p, u, t.at, t.label);
        if (march) options.push({ ...march, tags: ['march', 'offensive'] });
      }
    }
    const reachable = (safe(() => Units.getReachableMovement(u.id), []) || [])
      .map((i) => (typeof i === 'number' ? GameplayMap.getLocationFromIndex(i) : i))
      .filter((l) => l && (l.x !== here.x || l.y !== here.y));
    const scored = reachable.map((l) => {
      const unexplored = (safe(() => GameplayMap.getPlotIndicesInRadius(l.x, l.y, 2), []) || []).filter((i) => {
        const n = GameplayMap.getLocationFromIndex(i);
        return revealed(pid, n.x, n.y) === RevealedStates.HIDDEN;
      }).length;
      return { l, unexplored, facts: plotFacts(pid, l.x, l.y), distance: dist(here, l) };
    }).sort((a, b) => b.unexplored - a.unexplored || b.distance - a.distance);
    let offered = 0;
    for (const s of scored) {
      if (offered >= 5) break;
      const occupied = (safe(() => MapUnits.getUnits(s.l.x, s.l.y), []) || []).length > 0 && canSee(pid, s.l.x, s.l.y);
      if (occupied || !canMove(p, u, s.l.x, s.l.y)) continue;
      offered++;
      const terrainBits = [s.facts.terrain, s.facts.feature, s.facts.river ? 'NAVIGABLE_RIVER' : null, s.facts.resource]
        .filter(Boolean).join(' ');
      // A military unit moving next to a hostile it could attack next turn
      // is an advance, not a retreat: say so, so the model can plan the
      // strike instead of pulling back to fortify.
      const adjacentHostile = military(d) ? (safe(() => GameplayMap.getPlotIndicesInRadius(s.l.x, s.l.y, 1), []) || [])
        .map((i) => GameplayMap.getLocationFromIndex(i)).filter((l) => l && unitsAt(l).some((e) => e.owner !== pid && isHostile(p, e.owner))).length : 0;
      options.push({
        label: (`Move to (${s.l.x},${s.l.y}) ${terrainBits || 'unexplored'}; ${s.unexplored} unexplored tiles nearby`
          + (adjacentHostile ? `; ${adjacentHostile} hostile unit(s) in reach next turn` : '')).replace(/\s+/g, ' '),
        action: { type: 'move_unit', unit: u.id, x: s.l.x, y: s.l.y }, tags: ['move'], unexplored: s.unexplored,
      });
    }
    for (const [operation, label, tag] of UNIT_OPS) {
      if (tag === 'explore' && !kind.includes('SCOUT')) continue;
      if (tag === 'heal' && !safe(() => u.Health.damage > 0, false)) continue;
      if (!safe(() => Game.UnitOperations.canStart(u.id, operation, INV, false).Success, false)) continue;
      options.push({ label, action: { type: 'unit_operation', unit: u.id, operation }, tags: [tag] });
    }
    return options;
  };

  const unitDefault = (d) => (o) => {
    if (d.FoundCity) return o.tags.includes('found') || o.tags.includes('march');
    if (/MERCHANT|TRADER/.test(String(d.UnitType))) return o.tags.includes('trade');
    if (/MISSIONARY|RELIGIOUS|APOSTLE/.test(String(d.UnitType))) return o.tags.includes('spread') || o.tags.includes('mission');
    if (o.tags.includes('great-person')) return true;
    if (String(d.UnitType).includes('SCOUT')) return o.tags.includes('explore') || (o.tags.includes('move') && o.unexplored > 0);
    if (military(d)) {
      // A military unit never defaults to standing still. A favorable attack
      // (healthy, and the target is weaker than the attacker) is the default;
      // a damaged unit heals; a healthy one with no good attack marches
      // toward the nearest hostile, and only then fortifies.
      if (o.tags.includes('attack') && (o.hp || 100) >= 60 && (o.targetHp ?? 999) < (o.hp || 100)) return true;
      if ((o.hp || 100) < 60 && o.tags.includes('heal')) return true;
      if (o.tags.includes('march') && o.tags.includes('offensive')) return true;
      if (o.tags.includes('fortify')) return true;
      return o.tags.includes('move');
    }
    return o.tags.includes('heal') || o.tags.includes('fortify') || o.tags.includes('skip');
  };

  const governmentOptions = (p) => {
    const seen = new Set();
    const out = [];
    for (const g of GameInfo.StartingGovernments) {
      const d = info('Governments', g.GovernmentType);
      if (!d || seen.has(d.GovernmentType)) continue;
      seen.add(d.GovernmentType);
      const args = { GovernmentType: d.$index, Action: PlayerOperationParameters.Activate };
      if (!Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.CHANGE_GOVERNMENT, args, false).Success) continue;
      out.push({ label: `Adopt ${text(d.Name)}. ${text(d.Description)}`, action: { type: 'set_government', name: d.GovernmentType, args }, tags: [] });
    }
    return out;
  };

  const celebrationOptions = (p) => (safe(() => p.Culture.getGoldenAgeChoices(), []) || []).map((h) => info('GoldenAges', h)).filter(Boolean)
    .map((d) => ({ label: text(d.Description) || d.GoldenAgeType, action: { type: 'choose_celebration', name: d.GoldenAgeType, args: { GoldenAgeType: Database.makeHash(d.GoldenAgeType) } }, tags: [] }));

  const pantheonOptions = (p) => Array.from(GameInfo.Beliefs)
    .filter((b) => b.BeliefClassType === 'BELIEF_CLASS_PANTHEON' && safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.FOUND_PANTHEON, { BeliefType: b.$hash }, false).Success, false))
    .map((b) => ({ label: `${text(b.Name)}: ${text(b.Description)}`, action: { type: 'choose_pantheon', name: b.BeliefType, args: { BeliefType: Database.makeHash(b.BeliefType) } }, tags: [] }))
    .slice(0, 12);

  const pendingStory = (p) => {
    const stories = p.Stories;
    if (!stories) return null;
    const valid = (x) => x && x.id !== undefined && x.id !== -1;
    let id = safe(() => stories.getFirstPendingDiscoveryLastMetID());
    if (!valid(id)) id = safe(() => stories.getFirstPendingMetId());
    if (!valid(id)) return null;
    const story = safe(() => stories.find(id));
    const def = story && info('NarrativeStories', story.type);
    if (!def) return null;
    const links = def.VariableLinks ? safe(() => stories.getOrderedLinks(id), []) || []
      : Array.from(GameInfo.NarrativeStory_Links).filter((l) => l.FromNarrativeStoryType === def.NarrativeStoryType).map((l) => l.ToNarrativeStoryType);
    return { id, def, links };
  };

  // Unlocked policies that can be slotted now.
  const policyOptions = (p) => {
    const culture = p.Culture;
    const types = Object.values(CultureSlotTypes);
    const active = new Set(types.flatMap((t) => safe(() => culture.getActiveTraditions(t), []) || []));
    const out = [];
    for (const hash of new Set(types.flatMap((t) => safe(() => culture.getUnlockedTraditions(t), []) || []))) {
      const d = info('Traditions', hash);
      if (!d || active.has(hash)) continue;
      const args = { TraditionType: d.$index, Action: PlayerOperationParameters.Activate };
      if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.CHANGE_TRADITION, args, false).Success, false)) continue;
      out.push({ label: `${text(d.Name)}: ${text(d.Description)}`, action: { type: 'set_policy', name: d.TraditionType, args }, tags: [] });
    }
    return out.slice(0, 16);
  };

  const narrativeOptions = (p) => {
    const s = pendingStory(p);
    if (!s) return { subject: '', options: [] };
    const options = [];
    for (const link of s.links) {
      const child = info('NarrativeStories', link);
      if (!child) continue;
      const args = { TargetType: child.NarrativeStoryType, Target: s.id, Action: PlayerOperationParameters.Activate };
      if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.CHOOSE_NARRATIVE_STORY_DIRECTION, args, false).Success, false)) continue;
      options.push({ label: text(child.Name) + ' ' + text(child.Description || child.Completion), action: { type: 'choose_narrative', name: child.NarrativeStoryType, args }, tags: [] });
    }
    if (!options.length) {
      const args = { TargetType: 'CLOSE', Target: s.id, Action: PlayerOperationParameters.Activate };
      options.push({ label: 'Acknowledge', action: { type: 'choose_narrative', name: 'CLOSE', args }, tags: [] });
    }
    return { subject: text(s.def.Name) + ' ' + text(s.def.Completion || s.def.Description), options };
  };

  const firstMeetOptions = (pid, other) => ['NEUTRAL', 'FRIENDLY', 'UNFRIENDLY'].map((attitude) => {
    const type = DiplomacyPlayerFirstMeets['PLAYER_REALATIONSHIP_FIRSTMEET_' + attitude];
    const args = { Player1: pid, Player2: other, Type: type };
    if (type === undefined || !safe(() => Game.PlayerOperations.canStart(pid, PlayerOperationTypes.RESPOND_DIPLOMATIC_FIRST_MEET, args, false).Success, false)) return null;
    return { label: `Greet them in a ${attitude.toLowerCase()} manner`, action: { type: 'first_meet', other, attitude, args }, tags: [attitude.toLowerCase()] };
  }).filter(Boolean);

  // canStart accepts promotions the unit cannot take (the request is then ignored), so ask the unit too.
  const promotionOptions = (u) => Array.from(GameInfo.UnitPromotionDisciplineDetails).map((d) => {
    const discipline = Database.makeHash(d.UnitPromotionDisciplineType);
    const promotion = Database.makeHash(d.UnitPromotionType);
    if (!safe(() => u.Experience.canEarnPromotion(discipline, promotion, false), false)) return null;
    const args = { PromotionType: promotion, PromotionDisciplineType: discipline };
    if (!safe(() => Game.UnitCommands.canStart(u.id, UnitCommandTypes.PROMOTE, args, false).Success, false)) return null;
    const pd = info('UnitPromotions', d.UnitPromotionType) || {};
    return { label: `${text(pd.Name)}: ${text(pd.Description)}`, action: { type: 'promote_unit', unit: u.id, name: d.UnitPromotionType, args }, tags: [] };
  }).filter(Boolean).slice(0, 12);

  const syncretismOptions = (p) => {
    const kinds = [['SYNCRETIC_CHOICE_UNITS', PlayerOperationTypes.CHOOSE_SYNCRETISM_UNITS, 'units'],
      ['SYNCRETIC_CHOICE_INFRASTRUCTURE', PlayerOperationTypes.CHOOSE_SYNCRETISM_INFRASTRUCTURE, 'buildings']];
    const out = [];
    for (const [choice, op, what] of kinds) {
      for (const civ of safe(() => Game.Unlocks.getSyncreticCivUnlocksForChoice(p.id, SyncreticChoiceTypes[choice]), []) || []) {
        const args = { CivilizationType: civ };
        if (!safe(() => Game.PlayerOperations.canStart(p.id, op, args, false).Success, false)) continue;
        const trait = info('LegacyCivilizationTraits', civ);
        const name = text((info('Civilizations', trait && trait.CivilizationType) || {}).Name);
        out.push({ label: `Adopt the unique ${what} of ${name}`, action: { type: 'choose_syncretism', name, op, args }, tags: [what] });
      }
    }
    return out.slice(0, 16);
  };

  // ------------------------------------------------------------------ warfare and movement targets
  const atWarWith = (p, other) => !!safe(() => p.Diplomacy.isAtWarWith(other), false);
  const isHostile = (p, other) => {
    const o = Players.get(other);
    return !!o && (atWarWith(p, other) || !!o.isBarbarian);
  };
  const majorWar = (p) => Players.getAlive().some((o) => o.id !== p.id && o.isMajor && atWarWith(p, o.id));
  const unitsAt = (l) => (safe(() => MapUnits.getUnits(l.x, l.y), []) || []).map((id) => Units.get(id)).filter(Boolean);
  const cityOwnerAt = (l) => safe(() => { const c = MapCities.getCity(l.x, l.y); return c ? c.owner : null; }, null);
  const unitName = (u) => String((info('Units', u.type) || {}).UnitType || '?').replace('UNIT_', '');
  const playerName = (id) => { const o = Players.get(id); return o ? text(o.isMajor ? o.leaderName : o.civilizationFullName || o.name) : 'unknown'; };

  // Enemy settlements the player has revealed, and hostile units it can see.
  const warTargets = (p) => {
    const out = [];
    for (const o of Players.getAlive()) {
      if (o.id === p.id || !isHostile(p, o.id)) continue;
      for (const c of safe(() => o.Cities.getCities(), []) || []) {
        const l = c.location;
        if (revealed(p.id, l.x, l.y) !== RevealedStates.HIDDEN) out.push({ at: l, label: `enemy settlement of ${playerName(o.id)}` });
      }
      for (const u of safe(() => o.Units.getUnits(), []) || []) {
        const l = u.location;
        if (canSee(p.id, l.x, l.y) && safe(() => Visibility.isVisible(p.id, u.id), false)) out.push({ at: l, label: `hostile ${unitName(u)}` });
      }
    }
    return out;
  };

  // The reachable plot that gets closest to a goal (for marching across several turns).
  const stepToward = (p, u, goal) => {
    const here = u.location;
    let best = null;
    let bestDistance = dist(here, goal);
    for (const i of safe(() => Units.getReachableMovement(u.id), []) || []) {
      const l = typeof i === 'number' ? GameplayMap.getLocationFromIndex(i) : i;
      const d = dist(l, goal);
      if (d < bestDistance && !unitsAt(l).length && canMove(p, u, l.x, l.y)) { best = l; bestDistance = d; }
    }
    return best;
  };

  const marchOption = (p, u, goal, what) => {
    const direct = canMove(p, u, goal.x, goal.y) && !unitsAt(goal).length && cityOwnerAt(goal) === null;
    const to = direct ? goal : stepToward(p, u, goal);
    if (!to) return null;
    return {
      label: `March toward ${what} at (${goal.x},${goal.y}), ${dist(u.location, goal)} tiles away`,
      action: { type: 'move_unit', unit: u.id, x: to.x, y: to.y }, tags: ['march'],
    };
  };

  const attackOptions = (p, u) => {
    const out = [];
    const seen = new Set();
    const targets = [...(safe(() => Units.getReachableTargets(u.id), []) || []), ...(safe(() => Units.getReachableTargetsRanged(u.id), []) || [])];
    for (const index of targets) {
      if (out.length >= 5) break;
      const l = typeof index === 'number' ? GameplayMap.getLocationFromIndex(index) : index;
      if (!l || seen.has(l.x + ',' + l.y) || !canSee(p.id, l.x, l.y)) continue;
      seen.add(l.x + ',' + l.y);
      const enemy = unitsAt(l).find((e) => e.owner !== p.id && isHostile(p, e.owner));
      const city = cityOwnerAt(l);
      const district = safe(() => Districts.getAtLocation(l), null);
      const enemySite = (city !== null && city !== p.id && atWarWith(p, city)) || (district && district.owner !== p.id && atWarWith(p, district.owner));
      if (!enemy && !enemySite) continue;
      const xy = { X: l.x, Y: l.y };
      const ranged = safe(() => Game.UnitOperations.canStart(u.id, UnitOperationTypes.RANGE_ATTACK, xy, false).Success, false);
      if (!ranged && !canMove(p, u, l.x, l.y)) continue;
      const hp = safe(() => u.Health.maxDamage - u.Health.damage);
      const theirs = enemy ? safe(() => enemy.Health.maxDamage - enemy.Health.damage) : null;
      const what = enemy ? unitName(enemy) : 'enemy fortification';
      // Terrain decides whether this is a good fight: a fortified defender on
      // a hill or in forest fights much harder than one on a flat tile, and
      // the attacker's own tile matters for the counterattack.
      const facts = plotFacts(p.id, l.x, l.y);
      const defenderTerrain = [facts.terrain, facts.feature].filter(Boolean).join(' ');
      const hereFacts = plotFacts(p.id, u.location.x, u.location.y);
      const hereTerrain = [hereFacts.terrain, hereFacts.feature].filter(Boolean).join(' ');
      out.push({
        label: `ATTACK ${what} at (${l.x},${l.y}); your hp ${hp}${theirs === null ? '' : `, theirs ${theirs}`}`
          + (defenderTerrain ? `; defender on ${defenderTerrain}` : '')
          + (hereTerrain ? `; you on ${hereTerrain}` : ''),
        action: { type: 'attack', unit: u.id, x: l.x, y: l.y }, tags: ['attack', ...(enemySite ? ['siege'] : [])], hp, targetHp: theirs,
      });
    }
    return out;
  };

  // ------------------------------------------------------------------ specialised units
  const canCommand = (u, command, args) => safe(() => Game.UnitCommands.canStart(u.id, command, args ?? INV, false).Success, false);
  const canOperate = (u, operation, args) => safe(() => Game.UnitOperations.canStart(u.id, operation, args ?? INV, false).Success, false);

  const COMMANDS = [
    ['UNITCOMMAND_UPGRADE', 'Upgrade this unit (costs gold)', 'upgrade'],
    ['UNITCOMMAND_UPGRADE_ARMY', 'Upgrade this army (costs gold)', 'upgrade'],
    ['UNITCOMMAND_PACK_ARMY', 'Commander: pack nearby units into an army', 'army'],
    ['UNITCOMMAND_UNPACK_ARMY', 'Commander: deploy the army onto the map', 'army'],
    ['UNITCOMMAND_ACTIVATE_GREAT_PERSON', 'Use this great person here', 'great-person'],
    ['UNITCOMMAND_RESETTLE', 'Settle this unit back into the city population', 'resettle'],
  ];
  const TARGET_FREE_OPERATIONS = [
    ['UNITOPERATION_EXCAVATE', 'Excavate the artifact here', 'artifact'],
    ['UNITOPERATION_RESEARCH_ARTIFACTS', 'Research artifacts here', 'artifact'],
    ['UNITOPERATION_PILLAGE', 'Pillage this plot', 'pillage'],
    ['UNITOPERATION_SPREAD_RELIGION', 'Spread your religion here', 'spread'],
  ];

  const specialOptions = (p, u) => {
    const out = [];
    for (const [command, label, tag] of COMMANDS) {
      if (canCommand(u, command)) out.push({ label, action: { type: 'unit_command', unit: u.id, command }, tags: [tag] });
    }
    for (const [operation, label, tag] of TARGET_FREE_OPERATIONS) {
      if (canOperate(u, operation)) out.push({ label, action: { type: 'unit_operation', unit: u.id, operation }, tags: [tag] });
    }
    return out;
  };

  const tradeOptions = (p, u) => {
    const out = [];
    // status is a list of result codes; the first one says whether the route can be opened.
    const open = (safe(() => p.Trade.projectPossibleTradeRoutes(), []) || [])
      .filter((r) => (r.status && r.status[0]) === TradeRouteStatus.SUCCESS)
      .sort((a, b) => (b.importPayloads || []).length - (a.importPayloads || []).length);
    for (const route of open) {
      if (out.length >= 5) break;
      const city = safe(() => Cities.get(route.targetCityId));
      if (!city || !city.location) continue;
      const l = city.location;
      const imports = [...new Set((route.importPayloads || []).map((r) => text((info('Resources', r.uniqueResource.resource) || {}).Name)).filter(Boolean))];
      const gain = imports.length ? `, importing ${imports.join(', ')}` : '';
      const where = `${text(city.name)} (${playerName(city.owner)})${gain}`;
      if (canCommand(u, UnitCommandTypes.MAKE_TRADE_ROUTE, { X: l.x, Y: l.y })) {
        out.push({ label: `Start a trade route with ${where}`, action: { type: 'trade_route', unit: u.id, x: l.x, y: l.y }, tags: ['trade', 'start'] });
      } else {
        const march = marchOption(p, u, l, `trade partner ${where}`);
        if (march) out.push({ ...march, tags: ['trade', 'march'] });
      }
    }
    return out;
  };

  // Settlements where a missionary still has work to do.
  const missionTargets = (p) => {
    const mine = safe(() => p.Religion.getReligionType(), -1);
    if (mine === undefined || mine === null || mine === -1) return [];
    const out = [];
    for (const o of Players.getAlive()) {
      for (const c of safe(() => o.Cities.getCities(), []) || []) {
        if (revealed(p.id, c.location.x, c.location.y) === RevealedStates.HIDDEN) continue;
        if (safe(() => c.Religion.majorityReligion, null) === mine) continue;
        out.push({ at: c.location, label: text(c.name) });
      }
    }
    return out;
  };

  // ------------------------------------------------------------------ diplomacy, war and deals
  const metMajors = (p) => Players.getAlive().filter((o) => o.id !== p.id && o.isMajor && safe(() => p.Diplomacy.hasMet(o.id), false));
  const metMinors = (p) => Players.getAlive().filter((o) => o.id !== p.id && !o.isMajor && !o.isBarbarian && safe(() => p.Diplomacy.hasMet(o.id), false));
  const relationship = (p, other) => safe(() => Object.keys(DiplomacyPlayerRelationships)
    .find((k) => DiplomacyPlayerRelationships[k] === p.Diplomacy.getRelationshipEnum(other)).replace('PLAYER_RELATIONSHIP_', '').toLowerCase(), 'unknown');
  const strength = (o) => safe(() => Math.round(o.Stats.getMilitaryStrength()), null);
  const keep = (label) => ({ label, action: { type: 'no_action' }, tags: ['keep'] });

  // A rejected offer is not repeated for a while, so the other players are not pestered every turn.
  const PEACE_COOLDOWN = 6;
  const peaceOffers = () => (globalThis.__ollamaPeace = globalThis.__ollamaPeace || {});
  const recentlyOfferedPeace = (pid, other) => {
    const offered = peaceOffers()[`${pid}:${other}:${Game.age}`];
    return offered !== undefined && Game.turn - offered < PEACE_COOLDOWN;
  };

  const warOptions = (p) => {
    const options = [keep('Keep current relations')];
    const mine = strength(p);
    for (const o of metMajors(p)) {
      const about = `${playerName(o.id)} (${relationship(p, o.id)}, their military ${strength(o) ?? '?'}, yours ${mine ?? '?'})`;
      if (atWarWith(p, o.id)) {
        if (!recentlyOfferedPeace(p.id, o.id) && safe(() => p.Diplomacy.canMakePeaceWith(o.id).Success, false)) {
          options.push({ label: `Offer peace to ${about}`, action: { type: 'propose_peace', other: o.id }, tags: ['peace'] });
        }
        continue;
      }
      for (const [kind, warType, action] of [['formal', WarTypes.FORMAL_WAR, DiplomacyActionTypes.DIPLOMACY_ACTION_DECLARE_FORMAL_WAR],
        ['surprise', WarTypes.SURPRISE_WAR, DiplomacyActionTypes.DIPLOMACY_ACTION_DECLARE_WAR]]) {
        if (!safe(() => p.Diplomacy.canDeclareWarOn(o.id, warType).Success, false)) continue;
        const args = { Player1: p.id, Player2: o.id, Type: action };
        if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.DECLARE_WAR, args, false).Success, false)) continue;
        options.push({ label: `Declare ${kind} war on ${about}`, action: { type: 'declare_war', other: o.id, args }, tags: ['war', kind] });
        break;
      }
    }
    return options;
  };

  const WAR_ACTIONS = /DECLARE_WAR|DECLARE_FORMAL_WAR|MAKE_PEACE/;
  const diplomacyOptions = (p) => {
    const options = [keep('No diplomatic action this turn')];
    for (const o of [...metMajors(p), ...metMinors(p)]) {
      const list = safe(() => Game.Diplomacy.getProjectDataForUI(p.id, o.id, DiplomacyActionTargetTypes.NO_DIPLOMACY_TARGET,
        DiplomacyActionGroups.NO_DIPLOMACY_ACTION_GROUP, -1, DiplomacyActionTargetTypes.NO_DIPLOMACY_TARGET), []) || [];
      for (const a of list) {
        if (options.length >= 25 || WAR_ACTIONS.test(a.actionTypeName)) continue;
        const usable = a.projectStatus === DiplomacyProjectStatus.PROJECT_AVAILABLE
          || (a.projectStatus === DiplomacyProjectStatus.PROJECT_NO_VIABLE_TARGETS && (a.targetList1 || []).length);
        if (!usable) continue;
        const args = { Amount: 1, Player1: p.id, Type: a.actionType, Player2: o.id };
        if (!o.isMajor) args.ID = o.id;
        const second = (a.targetList2 || [])[0];
        if (second) args[['Player3', 'Amount2', 'Unit', 'City'].includes(second.parameterName) ? second.parameterName : 'ID2'] = second.targetID;
        if (!safe(() => Game.PlayerOperations.canStart(p.id, a.operationType, args, false).Success, false)) continue;
        const cost = safe(() => (a.targetList1.find((t) => t.targetID === o.id) || a.targetList1[0]).costYieldD, 0);
        const name = a.actionTypeName.replace('DIPLOMACY_ACTION_', '');
        options.push({
          label: `${text(a.actionDisplayName) || name} with ${playerName(o.id)} (${o.isMajor ? relationship(p, o.id) : 'minor power'}, ${cost || 0} influence). ${text(a.projectDescription)}`.slice(0, 220),
          action: { type: 'diplomatic_action', other: o.id, name, op: a.operationType, args },
          tags: [/SABOTAGE|DENOUNCE|INCITE|ESPIONAGE|CLOSE_BORDERS/.test(name) ? 'hostile' : 'friendly'],
        });
      }
    }
    return options;
  };

  const responseOptions = (p, actionId) => {
    const data = safe(() => Game.Diplomacy.getResponseDataForUI(actionId), null);
    if (!data) return { subject: '', options: [] };
    const options = (data.responseList || []).filter((r) => r.canSelect !== false).map((r) => {
      const args = { ID: data.actionID, Type: r.responseType };
      if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.RESPOND_DIPLOMATIC_ACTION, args, false).Success, false)) return null;
      return {
        label: `${text(r.responseName)}: ${text(r.responseDescription)} (cost ${r.cost || 0} influence)`,
        action: { type: 'respond_diplomacy', id: data.actionID, args }, tags: r.cost ? ['costs'] : ['free'],
      };
    }).filter(Boolean);
    return { subject: `${playerName(data.initialPlayer)} proposes ${text(data.titleString)}. ${text(data.descriptionString)}`, options };
  };

  const callToArms = (p) => {
    const id = safe(() => Game.Diplomacy.getNextCallToArms(p.id), -1);
    const data = id === undefined || id === null || id === -1 ? null : safe(() => Game.Diplomacy.getDiplomaticEventData(id), null);
    if (!data) return null;
    const allyIsTarget = !!safe(() => p.Diplomacy.hasAllied(data.targetPlayer), false);
    return { ally: allyIsTarget ? data.targetPlayer : data.initialPlayer, enemy: allyIsTarget ? data.initialPlayer : data.targetPlayer };
  };

  const dealItems = (pid, other) => {
    const deal = { direction: DiplomacyDealDirection.INCOMING ?? DiplomacyDealDirection.OUTGOING, player1: pid, player2: other };
    const working = safe(() => Game.DiplomacyDeals.getWorkingDeal(deal), null);
    return ((working && working.itemIds) || []).map((id) => {
      const item = safe(() => Game.DiplomacyDeals.getWorkingDealItem(deal, id), null);
      if (!item) return null;
      const type = Object.keys(DiplomacyDealItemTypes).find((k) => DiplomacyDealItemTypes[k] === item.type) || 'ITEM';
      return `${type.toLowerCase()}${item.amount ? ' ' + item.amount : ''} from ${playerName(item.from ?? other)}`;
    }).filter(Boolean);
  };

  // Deal proposals arrive as statements; keep the ones still waiting for an answer.
  if (typeof engine !== 'undefined' && !globalThis.__ollamaStatements) {
    globalThis.__ollamaStatements = [];
    engine.on('DiplomacyStatement', (data) => {
      const v = data.values || {};
      globalThis.__ollamaStatements.push({ session: data.sessionId, to: v.ToPlayer, from: v.FromPlayer, deal: v.DealAction });
      if (globalThis.__ollamaStatements.length > 100) globalThis.__ollamaStatements.shift();
    });
  }
  const pendingDeals = (pid) => (globalThis.__ollamaStatements || []).filter((s) => s.to === pid && s.deal !== undefined && s.deal !== -1
    && s.deal === DiplomacyDealProposalActions.PROPOSED);
  const closeSessions = (pid, other) => {
    for (const id of safe(() => Game.DiplomacySessions.getOpenSessionIDs(pid), []) || []) safe(() => Game.DiplomacySessions.closeSession(id));
    globalThis.__ollamaStatements = (globalThis.__ollamaStatements || []).filter((s) => !(s.to === pid && (other === undefined || s.from === other)));
  };

  // ------------------------------------------------------------------ religion, resources and progression
  const religionOptions = (p) => Array.from(GameInfo.Religions).map((r) => {
    if (safe(() => Game.Religion.hasBeenFounded(r.ReligionType), false)) return null;
    const args = { ReligionType: Database.makeHash(r.ReligionType) };
    if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.FOUND_RELIGION, args, false).Success, false)) return null;
    return { label: `Found ${text(r.Name)}`, action: { type: 'found_religion', name: r.ReligionType, args }, tags: [] };
  }).filter(Boolean).slice(0, 8);

  const beliefOptions = (p) => Array.from(GameInfo.Beliefs).filter((b) => b.BeliefClassType !== 'BELIEF_CLASS_PANTHEON').map((b) => {
    const args = { BeliefType: Database.makeHash(b.BeliefType) };
    if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.ADD_BELIEF, args, false).Success, false)) return null;
    return { label: `${text(b.Name)} (${b.BeliefClassType.replace('BELIEF_CLASS_', '').toLowerCase()}): ${text(b.Description)}`.slice(0, 220), action: { type: 'add_belief', name: b.BeliefType, args }, tags: [] };
  }).filter(Boolean).slice(0, 16);

  const unassignedResources = (p) => (safe(() => p.Resources.getResources(), []) || [])
    .filter((r) => !r.isAssigned && !(r.assignedCity && r.assignedCity.id !== -1));
  const assignResources = (p) => {
    const cities = p.Cities.getCities().slice().sort((a, b) => (a.isTown ? 1 : 0) - (b.isTown ? 1 : 0));
    let assigned = 0;
    for (const res of unassignedResources(p)) {
      for (const c of cities) {
        const args = { Location: res.isOffMap ? { x: -1, y: -1 } : GameplayMap.getLocationFromIndex(res.value), City: c.id.id, Flags: !!res.isOffMap, ID: res.isOffMap ? res.value : -1 };
        if (safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.ASSIGN_RESOURCE, args, false).Success, false)) {
          Game.PlayerOperations.sendRequest(p.id, PlayerOperationTypes.ASSIGN_RESOURCE, args);
          assigned++;
          break;
        }
      }
    }
    safe(() => Game.PlayerOperations.sendRequest(p.id, PlayerOperationTypes.CONSIDER_ASSIGN_RESOURCE, {}));
    return assigned;
  };

  const attributeOptions = (p) => {
    const out = [];
    for (const at of GameInfo.Attributes) {
      if (!at.ProgressionTreeType) continue;
      for (const n of safe(() => Game.ProgressionTrees.getTreeStructure(at.ProgressionTreeType), []) || []) {
        const d = info('ProgressionTreeNodes', n.nodeType);
        if (!d) continue;
        const args = { ProgressionTreeNodeType: d.$hash };
        if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.BUY_ATTRIBUTE_TREE_NODE, args, false).Success, false)) continue;
        out.push({ label: `${at.AttributeType.replace('ATTRIBUTE_', '').toLowerCase()} attribute ${text(d.Name)}: ${text(d.Description)}`.slice(0, 200), action: { type: 'buy_attribute', name: d.ProgressionTreeNodeType, args }, tags: [at.AttributeType.replace('ATTRIBUTE_', '').toLowerCase()] });
      }
    }
    return out.slice(0, 12);
  };

  const cityStateBonus = (p) => {
    const cs = safe(() => Game.CityStates.getCityStateBonusToSelect(p.id), -1);
    if (cs === undefined || cs === null || cs < 0) return { subject: '', options: [] };
    const options = Array.from(GameInfo.CityStateBonuses).filter((b) => safe(() => Game.CityStates.canHaveBonus(p.id, cs, b.CityStateBonusType), false))
      .map((b) => ({ label: `${text(b.Name)}: ${text(b.Description)}`.slice(0, 220), action: { type: 'choose_city_state_bonus', name: b.CityStateBonusType, args: { OtherPlayer: cs, CityStateBonusType: Database.makeHash(b.CityStateBonusType) } }, tags: [] }));
    return { subject: `Choose your bonus from the city-state ${playerName(cs)}`, options: options.slice(0, 12) };
  };

  // ------------------------------------------------------------------ city spending, defence and capture
  const purchaseOptions = (p, c) => {
    const out = [];
    const gold = safe(() => p.Treasury.goldBalance, 0);
    const upgrade = { Directive: OrderTypes.ORDER_TOWN_UPGRADE };
    if (c.isTown && safe(() => Game.CityCommands.canStart(c.id, CityCommandTypes.PURCHASE, upgrade, false).Success, false)) {
      out.push({ label: `Upgrade this town to a city (${safe(() => c.Gold.getTownUpgradeCost())} gold)`, action: { type: 'upgrade_town', city: c.id, args: upgrade }, tags: ['upgrade-town'] });
    }
    for (const [table, key, kind] of [['Units', 'UnitType', CityQueryType.Unit], ['Constructibles', 'ConstructibleType', CityQueryType.Constructible]]) {
      for (const { index, result } of safe(() => Game.CityCommands.canStartQuery(c.id, CityCommandTypes.PURCHASE, kind), []) || []) {
        const d = info(table, index);
        if (!d || !result.Success) continue;
        const args = { [key]: GameInfo.Types.lookup(d[key]).Hash };
        if (table === 'Constructibles') {
          const plots = [...(result.Plots || []), ...(result.ExpandUrbanPlots || [])];
          if (!plots.length) continue;
          const l = GameplayMap.getLocationFromIndex(bestPlot(c, d, plots));
          args.X = l.x;
          args.Y = l.y;
        }
        if (!safe(() => Game.CityCommands.canStart(c.id, CityCommandTypes.PURCHASE, args, false).Success, false)) continue;
        const cost = table === 'Units' ? safe(() => c.Gold.getUnitPurchaseCost(YieldTypes.YIELD_GOLD, d[key])) : result.Cost;
        if (cost !== null && cost > gold) continue;
        const tags = [table === 'Units' ? (d.FoundCity ? 'settler' : military(d) ? 'military' : 'civilian') : 'building'];
        out.push({ label: `Buy ${text(d.Name)} for ${cost ?? '?'} gold (${tags[0]})`, action: { type: 'purchase', city: c.id, item: d[key], args }, tags });
      }
    }
    if (!out.length) return [];
    return [keep(`Save your gold (${Math.round(gold)})`), ...out.slice(0, 10)];
  };

  const cityAttackOptions = (p, c) => {
    const r = safe(() => Game.CityCommands.canStart(c.id, CityCommandTypes.RANGE_ATTACK, {}, false), null);
    const out = [];
    for (const index of (r && r.Plots) || []) {
      const l = GameplayMap.getLocationFromIndex(index);
      const enemy = unitsAt(l).find((e) => e.owner !== p.id);
      if (!enemy || !canSee(p.id, l.x, l.y)) continue;
      if (!safe(() => Game.CityCommands.canStart(c.id, CityCommandTypes.RANGE_ATTACK, { X: l.x, Y: l.y }, false).Success, false)) continue;
      out.push({ label: `Fire on ${unitName(enemy)} at (${l.x},${l.y})`, action: { type: 'city_attack', city: c.id, x: l.x, y: l.y }, tags: ['attack'] });
    }
    return out.slice(0, 6);
  };

  const razeOptions = (c) => [['KEEP', 2, 'Keep the settlement'], ['RAZE', 3, 'Raze it to the ground'], ['LIBERATE', 0, 'Liberate it']]
    .map(([name, directive, label]) => {
      const args = { Directive: directive };
      if (!safe(() => Game.CityCommands.canStart(c.id, CityCommandTypes.DESTROY, args, false).Success, false)) return null;
      return { label, action: { type: 'raze_city', city: c.id, name, args }, tags: [name.toLowerCase()] };
    }).filter(Boolean);

  const specialistOptions = (p, c) => {
    const out = [];
    for (const inf of safe(() => c.Workers.GetAllPlacementInfo(), []) || []) {
      if (inf.IsBlocked || inf.NumWorkers >= inf.MaxWorkers) continue;
      const args = { Location: inf.PlotIndex, Amount: 1 };
      if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.ASSIGN_WORKER, args, false).Success, false)) continue;
      const l = GameplayMap.getLocationFromIndex(inf.PlotIndex);
      const facts = plotFacts(p.id, l.x, l.y);
      const terrain = [facts.terrain, facts.feature, facts.river ? 'NAVIGABLE_RIVER' : null,
                       facts.resource].filter(Boolean).join(' ');
      out.push({ label: `Add a specialist at (${l.x},${l.y}) ${terrain}`.replace(/\s+/g, ' '),
                 action: { type: 'add_specialist', city: c.id, args }, tags: ['specialist'] });
    }
    return out.slice(0, 6);
  };

  // ------------------------------------------------------------------ age transition
  const nextCivParameter = (pid) => GameSetup.findPlayerParameter(pid, 'AgeTransitionPlayerCivilization');

  const ageCivOptions = (pid) => {
    const parameter = safe(() => nextCivParameter(pid));
    return ((parameter && parameter.domain.possibleValues) || [])
      .filter((v) => v.invalidReason === GameSetupDomainValueInvalidReason.Valid && v.value !== 'RANDOM')
      .map((v) => {
        const name = text(GameSetup.resolveString(v.name)) || v.value;
        const about = text(safe(() => GameSetup.resolveString(v.description), '')).slice(0, 200);
        return { label: about ? `${name}: ${about}` : name, action: { type: 'choose_age_civ', civ: v.value, name }, tags: [] };
      });
  };

  // Dedication picking is still the Advanced Start deck in 1.5.1 (the
  // AdvancedStart object and its MODIFY_DECK / USE_EFFECT / MARK_COMPLETED
  // operations are unchanged); only the Legacy Path system that fed it is gone.
  const dedicationState = (p) => {
    const a = safe(() => p.AdvancedStart);
    return a && !safe(() => a.getPlacementComplete(), true) ? a : null;
  };

  const dedicationOptions = (p) => {
    const a = dedicationState(p);
    if (!a) return [];
    const out = [];
    for (const card of safe(() => a.getAvailableCards(), []) || []) {
      const args = { Type: 'ADD', ID: card.id };
      if (!safe(() => Game.PlayerOperations.canStart(p.id, PlayerOperationTypes.ADVANCED_START_MODIFY_DECK, args, false).Success, false)) continue;
      out.push({ label: `${text(card.name)}: ${text(card.description)}`, action: { type: 'add_dedication', name: text(card.name), args }, tags: ['dedication'] });
    }
    if (!out.length) out.push({ label: 'Finish choosing dedications and begin the age', action: { type: 'finish_dedications' }, tags: [] });
    return out.slice(0, 12);
  };

  const finishDedications = (p) => {
    const a = dedicationState(p);
    if (!a) return { ok: false, reason: 'dedications are already chosen' };
    for (const card of a.getCards()) {
      for (const effect of card.info.effects) {
        for (let i = 0; i < effect.amount; i++) playerSend(p.id, PlayerOperationTypes.ADVANCED_START_USE_EFFECT, { ID: effect.id });
      }
    }
    return playerSend(p.id, PlayerOperationTypes.ADVANCED_START_MARK_COMPLETED, {});
  };

  // ------------------------------------------------------------------ decisions
  const MAX_UNIT_DECISIONS = 30;

  A.decisions = (pid) => {
    const p = requireSeat(pid);
    const list = [];
    const blocking = A.blocking(pid);
    const notes = notificationsOf(pid);
    const has = (type) => notes.some((n) => n.type === type);
    const atWar = majorWar(p);

    if (blocking === 'CHOOSE_CIVILIZATION') {
      decision(list, 'age_civ', 'age_civ', 'The age is over: choose the civilization you will lead in the next age', ageCivOptions(pid));
    }
    if (has('NOTIFICATION_AGE_TRANSITION') || has('NOTIFICATION_ADVANCED_START')) {
      const cards = dedicationOptions(p);
      if (cards.length) decision(list, 'dedication', 'dedication', 'Choose a dedication to carry into the new age', cards);
    }
    for (const n of notes.filter((v) => v.type === 'NOTIFICATION_DIPLOMATIC_RESPONSE_REQUIRED')) {
      const r = responseOptions(p, n.raw.Target && n.raw.Target.id);
      decision(list, `respond_${n.raw.Target && n.raw.Target.id}`, 'diplomacy_response', r.subject, r.options, (o) => o.tags.includes('free'));
    }
    if (blocking === 'DIPLOMATIC_ALLY_AT_WAR' || has('NOTIFICATION_DIPLOMATIC_ALLY_AT_WAR')) {
      const call = callToArms(p);
      if (call) {
        decision(list, 'call_to_arms', 'call_to_arms', `Your ally ${playerName(call.ally)} calls you to war against ${playerName(call.enemy)}`, [
          { label: 'Decline: your alliance ends', action: { type: 'answer_call_to_arms', join: false, ally: call.ally, enemy: call.enemy }, tags: ['decline'] },
          { label: 'Join the war', action: { type: 'answer_call_to_arms', join: true, ally: call.ally, enemy: call.enemy }, tags: ['war', 'join'] },
        ]);
      }
    }
    for (const s of pendingDeals(pid)) {
      decision(list, `deal_${s.from}`, 'deal', `${playerName(s.from)} offers a deal: ${dealItems(pid, s.from).join(', ') || 'peace terms'}`, [
        { label: 'Accept the deal', action: { type: 'answer_deal', other: s.from, accept: true }, tags: ['accept'] },
        { label: 'Reject the deal', action: { type: 'answer_deal', other: s.from, accept: false }, tags: ['reject'] },
      ], (o) => o.tags.includes('reject'));
    }

    const units = p.Units.getUnits();
    const targets = warTargets(p);
    const missions = missionTargets(p);
    const threatened = (u) => targets.some((t) => dist(t.at, u.location) <= 4);
    let unitDecisions = 0;
    const ordered = units.slice().sort((a, b) => (threatened(b) ? 1 : 0) - (threatened(a) ? 1 : 0));
    for (const u of ordered) {
      const d = info('Units', u.type) || {};
      const name = unitName(u);
      if (safe(() => u.Experience.canPromote, false)) {
        decision(list, `promote_${u.id.id}`, 'promotion', `${name} at (${u.location.x},${u.location.y}) earned a promotion`, promotionOptions(u));
      }
      // A founder is never dropped: if it is the only unit that can settle,
      // end-turn needs its order and expansion depends on it.
      if (!readyUnit(u) && !(military(d) && (atWar || threatened(u)) && safe(() => u.Movement.movementMovesRemaining, 0) > 0)) {
        if (d.FoundCity && safe(() => u.Movement.movementMovesRemaining, 0) > 0) {
          const options = unitOptions(p, u, targets, missions);
          if (options.length) {
            decision(list, `unit_${u.id.id}`, 'unit', `${name} at (${u.location.x},${u.location.y}), ${safe(() => u.Movement.movementMovesRemaining)} moves`, options, unitDefault(d));
          }
        }
        continue;
      }
      if (unitDecisions >= MAX_UNIT_DECISIONS && !d.FoundCity) continue;
      unitDecisions++;
      decision(list, `unit_${u.id.id}`, 'unit', `${name} at (${u.location.x},${u.location.y}), ${safe(() => u.Movement.movementMovesRemaining)} moves`, unitOptions(p, u, targets, missions), unitDefault(d));
    }

    for (const c of p.Cities.getCities()) {
      const cityName = text(c.name);
      const attacks = cityAttackOptions(p, c);
      if (attacks.length) {
        attacks.push(keep('Hold fire'));
        decision(list, `fire_${c.id.id}`, 'city_attack', `${cityName} can fire on an enemy`, attacks);
      }
      if (safe(() => c.isJustConqueredFrom, false) && (blocking === 'CONSIDER_RAZE_CITY' || has('NOTIFICATION_CONSIDER_RAZE_CITY'))) {
        decision(list, `raze_${c.id.id}`, 'capture', `You captured ${cityName}: decide its fate`, razeOptions(c), (o) => o.tags.includes('keep'));
      }
      if (safe(() => c.Growth.isReadyToPlacePopulation, false)) {
        const places = populationOptions(pid, c);
        decision(list, `grow_${c.id.id}`, 'population', `${cityName} grew and must place population`, places.concat(c.isTown ? [] : specialistOptions(p, c)), (o) => o.tags.includes('resource') || o.label.startsWith('Grow onto'));
      }
      if (safe(() => c.BuildQueue.getQueue().length, 0) === 0) {
        const options = productionOptions(p, c);
        if (options.length) {
          const wanted = c.isTown ? 'building'
            : atWar ? 'military'
            : units.some((u) => String((info('Units', u.type) || {}).UnitType).includes('SCOUT')) ? 'building' : 'scout';
          decision(list, `build_${c.id.id}`, 'production', `${cityName} (population ${c.population}) has nothing to build`, options,
            (o) => o.tags.includes(wanted));
        }
      }
      if (c.isTown && notes.some((n) => n.type === 'NOTIFICATION_CHOOSE_TOWN_PROJECT' && same(n.raw.Target, c.id))) {
        const r = safe(() => Game.CityCommands.canStart(c.id, CityCommandTypes.CHANGE_GROWTH_MODE, { Type: GrowthTypes.PROJECT }, false));
        const options = [{ label: 'Keep growing', action: { type: 'set_town_focus', city: c.id, name: 'GROWTH', args: { Type: GrowthTypes.EXPAND, ProjectType: ProjectTypes.NO_PROJECT, City: c.id.id } }, tags: ['growth'] }];
        for (const id of (r && r.Projects) || []) {
          const pr = info('Projects', id);
          if (pr) options.push({ label: `${text(pr.Name)}: ${text(pr.Description)}`, action: { type: 'set_town_focus', city: c.id, name: pr.ProjectType, args: { Type: GrowthTypes.PROJECT, ProjectType: pr.$hash, City: c.id.id } }, tags: ['project'] });
        }
        decision(list, `town_${c.id.id}`, 'town_focus', `Choose a focus for the town of ${cityName}`, options);
      }
      const buys = purchaseOptions(p, c);
      if (buys.length) decision(list, `buy_${c.id.id}`, 'purchase', `Spend gold in ${cityName}?`, buys);
    }

    if (blocking === 'SELECT_CAPITAL' || has('NOTIFICATION_SELECT_CAPITAL')) {
      decision(list, 'capital', 'capital', 'Choose your new capital', p.Cities.getCities().map((c) => ({
        label: `${text(c.name)} (population ${c.population})`, action: { type: 'select_capital', city: c.id, args: { Player1: pid, City: c.id.id, Swap: false } }, tags: [] })));
    }
    if (blocking === 'RESEARCH' || has('NOTIFICATION_CHOOSE_TECH')) decision(list, 'tech', 'tech', 'Choose the next technology', researchOptions(p, true));
    if (blocking === 'CULTURE' || has('NOTIFICATION_CHOOSE_CULTURE_NODE')) decision(list, 'civic', 'civic', 'Choose the next civic', researchOptions(p, false));
    if (blocking === 'CONSIDER_GOVERNMENT_CHANGE' || has('NOTIFICATION_CHOOSE_GOVERNMENT')) decision(list, 'government', 'government', 'Choose a government', governmentOptions(p));
    if (blocking === 'CHOOSE_GOLDEN_AGE' || has('NOTIFICATION_CHOOSE_GOLDEN_AGE')) decision(list, 'celebration', 'celebration', 'Choose a celebration bonus', celebrationOptions(p));
    if (blocking === 'PANTHEON' || has('NOTIFICATION_CHOOSE_PANTHEON')) decision(list, 'pantheon', 'pantheon', 'Choose a pantheon', pantheonOptions(p));
    if (blocking === 'RELIGION' || has('NOTIFICATION_CHOOSE_RELIGION')) decision(list, 'religion', 'religion', 'Found your religion', religionOptions(p));
    if (blocking === 'BELIEF' || has('NOTIFICATION_CHOOSE_BELIEF')) decision(list, 'belief', 'belief', 'Choose a belief for your religion', beliefOptions(p));
    if (blocking === 'TRADITIONS' || blocking === 'CRISIS' || has('NOTIFICATION_TRADITIONS_AVAILABLE') || has('NOTIFICATION_CRISIS')) {
      decision(list, 'policy', 'policy', 'Fill an empty policy slot', policyOptions(p));
    }
    if (blocking === 'ASSIGN_NEW_RESOURCES' || has('NOTIFICATION_ASSIGN_NEW_RESOURCES')) {
      decision(list, 'resources', 'resources', `You have ${unassignedResources(p).length} unassigned resources`, [
        { label: 'Assign them to your settlements', action: { type: 'assign_resources' }, tags: [] },
      ]);
    }
    if (has('NOTIFICATION_CHOOSE_SYNCRETISM') || blocking === 'NOTIFICATION_CHOOSE_SYNCRETISM') {
      decision(list, 'syncretism', 'syncretism', 'Adopt something unique from another civilization', syncretismOptions(p));
    }
    if (has('NOTIFICATION_CAN_BUY_ATTRIBUTE_SKILL')) decision(list, 'attribute', 'attribute', 'Spend an attribute point', attributeOptions(p));
    const bonus = cityStateBonus(p);
    if (bonus.options.length) decision(list, 'city_state', 'city_state', bonus.subject, bonus.options);
    if (notes.some((n) => /NARRATIVE_STORY|DISCOVERY_STORY/.test(n.type))) {
      const n = narrativeOptions(p);
      decision(list, 'narrative', 'narrative', n.subject, n.options);
    }
    for (const n of notes.filter((v) => v.type === 'NOTIFICATION_PLAYER_MET')) {
      const other = n.raw.Player === pid ? n.raw.Player2 : n.raw.Player;
      if (!Players.get(other)) continue;
      decision(list, `meet_${other}`, 'first_meet', `You met ${playerName(other)}`, firstMeetOptions(pid, other), (x) => x.tags.includes('neutral'));
    }
    const war = warOptions(p);
    if (war.length > 1) decision(list, 'war', 'war', atWar ? 'You are at war' : 'War and peace with the other leaders', war);
    const diplomacy = diplomacyOptions(p);
    if (diplomacy.length > 1) decision(list, 'diplomacy', 'diplomacy', `Spend influence? You have ${safe(() => Math.round(p.DiplomacyTreasury.diplomacyBalance))}`, diplomacy);
    return list;
  };

  // ------------------------------------------------------------------ execution
  const marker = (pid, action) => {
    const p = Players.get(pid);
    switch (action.type) {
      case 'move_unit': case 'attack': case 'unit_operation': case 'found_city': case 'promote_unit': {
        const u = p.Units.getUnits().find((v) => same(v.id, action.unit));
        if (!u) return 'gone';
        return JSON.stringify([at(u.location), safe(() => u.Movement.movementMovesRemaining), safe(() => u.activityType),
          safe(() => at(Units.getQueuedOperationDestination(u.id))), safe(() => u.Experience.canPromote),
          safe(() => [u.Experience.getTotalPromotionsEarned, u.Experience.getStoredPromotionPoints]),
          action.type === 'attack' ? safe(() => u.Health.damage) : null]);
      }
      case 'set_production': return JSON.stringify(queueOf(ownCity(pid, action.city)));
      case 'expand_city': return String(safe(() => ownCity(pid, action.city).Growth.isReadyToPlacePopulation));
      case 'set_tech': return JSON.stringify([safe(() => p.Techs.getResearching()), safe(() => p.Techs.getTargetNode())]);
      case 'set_civic': return JSON.stringify([safe(() => p.Culture.getResearching()), safe(() => p.Culture.getTargetNode())]);
      case 'set_government': return String(safe(() => p.Culture.getGovernmentType()));
      case 'set_policy': return JSON.stringify(Object.values(CultureSlotTypes).map((t) => safe(() => p.Culture.getActiveTraditions(t))));
      case 'declare_war': case 'propose_peace': return String(atWarWith(p, action.other));
      case 'unit_command': case 'trade_route': {
        const u = p.Units.getUnits().find((v) => same(v.id, action.unit));
        return u ? JSON.stringify([u.type, safe(() => u.Movement.movementMovesRemaining), safe(() => u.activityType)]) : 'gone';
      }
      default: return null;
    }
  };

  const send = (api, target, type, args) => {
    const r = api.canStart(target, type, args, false);
    if (!r || !r.Success) return { ok: false, reason: ((r && r.FailureReasons) || []).map(text).join('; ') || 'the game does not allow it now' };
    api.sendRequest(target, type, args);
    return { ok: true };
  };
  const playerSend = (pid, type, args) => send(Game.PlayerOperations, pid, type, args);

  const UNIT_COMMANDS = new Set(COMMANDS.map(([name]) => name));
  const ALL_UNIT_OPS = new Set([...UNIT_OPS.map(([name]) => name), ...TARGET_FREE_OPERATIONS.map(([name]) => name)]);

  A.execute = (pid, action) => {
    const p = requireSeat(pid);
    if (action.unit) ownUnit(pid, action.unit);
    if (action.city) ownCity(pid, action.city);
    const before = marker(pid, action);
    let result;
    switch (action.type) {
      case 'no_action': return { ok: true };
      case 'set_production': result = send(Game.CityOperations, action.city, CityOperationTypes.BUILD, action.args); break;
      case 'expand_city': result = send(Game.CityCommands, action.city, CityCommandTypes.EXPAND, { X: action.x, Y: action.y }); break;
      case 'add_specialist': result = playerSend(pid, PlayerOperationTypes.ASSIGN_WORKER, action.args); break;
      case 'set_town_focus':
        result = send(Game.CityCommands, action.city, CityCommandTypes.CHANGE_GROWTH_MODE, action.args);
        if (result.ok) safe(() => Game.CityOperations.sendRequest(action.city, CityOperationTypes.CONSIDER_TOWN_PROJECT, {}));
        break;
      case 'purchase': case 'upgrade_town': result = send(Game.CityCommands, action.city, CityCommandTypes.PURCHASE, action.args); break;
      case 'raze_city': result = send(Game.CityCommands, action.city, CityCommandTypes.DESTROY, action.args); break;
      case 'city_attack': result = send(Game.CityCommands, action.city, CityCommandTypes.RANGE_ATTACK, { X: action.x, Y: action.y }); break;
      case 'set_tech': result = playerSend(pid, PlayerOperationTypes.SET_TECH_TREE_NODE, action.args); break;
      case 'set_civic': result = playerSend(pid, PlayerOperationTypes.SET_CULTURE_TREE_NODE, action.args); break;
      case 'found_city': result = send(Game.UnitOperations, action.unit, 'UNITOPERATION_FOUND_CITY', INV); break;
      case 'move_unit': case 'attack': {
        const u = ownUnit(pid, action.unit);
        const war = safe(() => p.Diplomacy.willMoveStartWar(u.id, { x: action.x, y: action.y }));
        if (war && war.Success) return { ok: false, reason: 'that would declare war' };
        const xy = { X: action.x, Y: action.y };
        if (action.type === 'attack' && Game.UnitOperations.canStart(u.id, UnitOperationTypes.RANGE_ATTACK, xy, false).Success) {
          result = send(Game.UnitOperations, u.id, UnitOperationTypes.RANGE_ATTACK, xy);
        } else {
          result = send(Game.UnitOperations, u.id, UnitOperationTypes.MOVE_TO, moveArgs(action.x, action.y));
        }
        break;
      }
      case 'trade_route': result = send(Game.UnitCommands, action.unit, UnitCommandTypes.MAKE_TRADE_ROUTE, { X: action.x, Y: action.y }); break;
      case 'unit_command': {
        if (!UNIT_COMMANDS.has(action.command)) return { ok: false, reason: 'unknown unit command' };
        result = send(Game.UnitCommands, action.unit, action.command, INV);
        break;
      }
      case 'unit_operation': {
        if (!ALL_UNIT_OPS.has(action.operation)) return { ok: false, reason: 'unknown unit operation' };
        result = send(Game.UnitOperations, action.unit, action.operation, INV);
        break;
      }
      case 'promote_unit': result = send(Game.UnitCommands, action.unit, UnitCommandTypes.PROMOTE, action.args); break;
      case 'set_government': result = playerSend(pid, PlayerOperationTypes.CHANGE_GOVERNMENT, action.args); break;
      case 'set_policy':
        result = playerSend(pid, PlayerOperationTypes.CHANGE_TRADITION, action.args);
        if (result.ok) safe(() => Game.PlayerOperations.sendRequest(pid, PlayerOperationTypes.CONSIDER_ASSIGN_TRADITIONS, {}));
        break;
      case 'choose_age_civ': {
        if (!ageCivOptions(pid).some((o) => o.action.civ === action.civ)) return { ok: false, reason: 'that civilization is not available' };
        GameSetup.setPlayerParameterValue(pid, 'AgeTransitionPlayerCivilization', action.civ);
        result = playerSend(pid, PlayerOperationTypes.SET_AGE_TRANSITION_DATA, { Finished: true });
        if (result.ok) closeAgeScreen();
        break;
      }
      case 'add_dedication': result = playerSend(pid, PlayerOperationTypes.ADVANCED_START_MODIFY_DECK, action.args); break;
      case 'finish_dedications': result = finishDedications(p); break;
      case 'choose_syncretism': result = playerSend(pid, action.op, action.args); break;
      case 'choose_celebration': result = playerSend(pid, PlayerOperationTypes.CHOOSE_GOLDEN_AGE, action.args); break;
      case 'choose_pantheon': result = playerSend(pid, PlayerOperationTypes.FOUND_PANTHEON, action.args); break;
      case 'found_religion': result = playerSend(pid, PlayerOperationTypes.FOUND_RELIGION, action.args); break;
      case 'add_belief': result = playerSend(pid, PlayerOperationTypes.ADD_BELIEF, action.args); break;
      case 'choose_narrative': result = playerSend(pid, PlayerOperationTypes.CHOOSE_NARRATIVE_STORY_DIRECTION, action.args); break;
      case 'buy_attribute':
        result = playerSend(pid, PlayerOperationTypes.BUY_ATTRIBUTE_TREE_NODE, action.args);
        if (result.ok) safe(() => Game.PlayerOperations.sendRequest(pid, PlayerOperationTypes.CONSIDER_ASSIGN_ATTRIBUTE, {}));
        break;
      case 'choose_city_state_bonus': result = playerSend(pid, PlayerOperationTypes.CHOOSE_CITY_STATE_BONUS, action.args); break;
      case 'select_capital': result = playerSend(pid, PlayerOperationTypes.SELECT_CAPITAL, action.args); break;
      case 'assign_resources': result = { ok: true, note: assignResources(p) }; break;
      case 'declare_war': result = playerSend(pid, PlayerOperationTypes.DECLARE_WAR, action.args); break;
      case 'propose_peace': {
        const possible = safe(() => p.Diplomacy.canMakePeaceWith(action.other), null);
        if (!possible || !possible.Success) return { ok: false, reason: 'peace is not possible yet' };
        const deal = { direction: DiplomacyDealDirection.OUTGOING, player1: pid, player2: action.other };
        Game.DiplomacyDeals.clearWorkingDeal(deal);
        Game.DiplomacyDeals.addItemToWorkingDeal(deal, { type: DiplomacyDealItemTypes.AGREEMENTS, agreementType: DiplomacyDealItemAgreementTypes.MAKE_PEACE });
        Game.DiplomacyDeals.sendWorkingDeal(deal, DiplomacyDealProposalActions.PROPOSED);
        peaceOffers()[`${pid}:${action.other}:${Game.age}`] = Game.turn;
        result = { ok: true };
        break;
      }
      case 'diplomatic_action': result = playerSend(pid, action.op, action.args); break;
      case 'respond_diplomacy': result = playerSend(pid, PlayerOperationTypes.RESPOND_DIPLOMATIC_ACTION, action.args); break;
      case 'answer_call_to_arms': {
        if (action.join) {
          result = atWarWith(p, action.enemy) ? { ok: true } : playerSend(pid, PlayerOperationTypes.DECLARE_WAR, { Player1: pid, Player2: action.enemy, Type: DiplomacyActionTypes.DIPLOMACY_ACTION_DECLARE_FORMAL_WAR });
        } else {
          result = playerSend(pid, PlayerOperationTypes.CANCEL_ALLIANCE, { Player1: pid, Player2: action.ally, Type: DiplomacyActionTypes.DIPLOMACY_ACTION_FORM_ALLIANCE });
        }
        for (const n of notificationsOf(pid)) if (n.type === 'NOTIFICATION_DIPLOMATIC_ALLY_AT_WAR') safe(() => Game.Notifications.dismiss(n.id));
        break;
      }
      case 'answer_deal': {
        const deal = { direction: DiplomacyDealDirection.OUTGOING, player1: pid, player2: action.other };
        Game.DiplomacyDeals.sendWorkingDeal(deal, action.accept ? DiplomacyDealProposalActions.ACCEPTED : DiplomacyDealProposalActions.REJECTED);
        closeSessions(pid, action.other);
        result = { ok: true };
        break;
      }
      case 'first_meet': {
        result = playerSend(pid, PlayerOperationTypes.RESPOND_DIPLOMATIC_FIRST_MEET, action.args);
        if (result.ok) {
          for (const n of notificationsOf(pid)) {
            if (n.type === 'NOTIFICATION_PLAYER_MET' && (n.raw.Player === action.other || n.raw.Player2 === action.other)) safe(() => Game.Notifications.dismiss(n.id));
          }
        }
        break;
      }
      default: return { ok: false, reason: 'unknown action type ' + action.type };
    }
    result.before = before;
    return result;
  };

  // True when the state an action should change has changed; null when it cannot be observed.
  A.verify = (pid, action, before) => {
    if (before === null || before === undefined) return null;
    return marker(pid, action) !== before;
  };

  // Screens that only report something; closing them loses nothing.
  const INFO_SCREENS = ['screen-espionage-details', 'screen-reward-unlocked', 'diplo-message-popup', 'screen-narrative-event',
    'small-narrative-event', 'screen-tech-civic-complete'];
  const closeInfoScreens = () => setTimeout(() => {
    import('/core/ui/context-manager/context-manager.js').then(({ ContextManager }) => {
      for (const tag of INFO_SCREENS) if (document.querySelector(tag)) ContextManager.pop(tag);
    });
  }, 500);
  A.tidy = () => { closeInfoScreens(); return true; };

  const closeAgeScreen = () => setTimeout(() => {
    import('/core/ui/interface-modes/interface-modes.js').then(({ InterfaceMode }) => {
      if (UI.isInGame() && document.querySelector('age-transition-bootstrap')) InterfaceMode.switchToDefault();
    });
  }, 500);

  // Give every unit that is still blocking the turn a safe order. Used when
  // end-turn is refused, so a unit that is not ready for the model cannot hold
  // the turn forever. Never attacks or moves into combat. A unit with a queued
  // move it can still reach this turn is left alone: that move is already an
  // order. Every other unit with moves left is cancelled and skipped.
  A.forceClearUnits = (pid) => {
    const p = Players.get(pid);
    if (!p) return [];
    const log = [];
    for (const u of p.Units.getUnits()) {
      if (safe(() => u.Movement.movementMovesRemaining, 0) <= 0) continue;
      const queued = safe(() => Units.getQueuedOperationDestination(u.id), null);
      if (queued && queued.x >= 0 && safe(() => Units.getReachableMovement(u.id), []).some((i) => {
        const l = typeof i === 'number' ? GameplayMap.getLocationFromIndex(i) : i;
        return l && l.x === queued.x && l.y === queued.y;
      })) {
        continue;
      }
      if (safe(() => Game.UnitCommands.canStart(u.id, 'UNITCOMMAND_CANCEL', {}, false).Success, false)) {
        safe(() => Game.UnitCommands.sendRequest(u.id, 'UNITCOMMAND_CANCEL', {}));
      }
      if (safe(() => Game.UnitOperations.canStart(u.id, 'UNITOPERATION_SKIP_TURN', INV, false).Success, false)) {
        Game.UnitOperations.sendRequest(u.id, 'UNITOPERATION_SKIP_TURN', INV);
        log.push('held a unit in place');
      }
    }
    return log;
  };

  // Clear blockers that no decision covers. Never attacks, declares war or concedes anything.
  // Each notification id is handled once per turn: a dismiss/activate that
  // does not clear the blocker must not be re-sent every round, or the turn
  // loops re-issuing the same dismissal until the bridge gives up.
  A.unstick = (pid) => {
    requireSeat(pid);
    const p = Players.get(pid);
    const log = [];
    const seen = globalThis.__ollamaUnstickSeen = globalThis.__ollamaUnstickSeen || {};
    const key = `${pid}:${Game.turn}`;
    const handled = seen[key] || (seen[key] = new Set());
    if (Object.keys(seen).length > 4) for (const k of Object.keys(seen)) if (k !== key) delete seen[k];
    for (const n of notificationsOf(pid)) {
      if (handled.has(n.id)) continue;
      handled.add(n.id);
      if (n.type.includes('ADVISOR')) {
        safe(() => Game.PlayerOperations.sendRequest(pid, PlayerOperationTypes.VIEWED_ADVISOR_WARNING, { Target: n.id }));
        log.push('read an advisor warning');
      }
    }
    // Messages from other leaders that need no answer would otherwise hold the screen.
    if ((safe(() => Game.DiplomacySessions.getOpenSessionIDs(pid), []) || []).length && !pendingDeals(pid).length) {
      closeSessions(pid);
      log.push('closed a diplomacy message');
    }
    const blocking = A.blocking(pid);
    if (blocking === 'UNITS' || blocking === 'UNIT_NEEDS_ORDERS' || blocking === 'STACKED_UNITS') {
      // Give every unordered unit a safe order first. If the blocker clears,
      // stop here; otherwise fall through to the unit branch below, which
      // separates stacked units and escalates.
      log.push(...A.forceClearUnits(pid));
      if (A.blocking(pid) === 'NONE') return log;
    }
    if (blocking === 'CHOOSE_CIVILIZATION') {
      const option = ageCivOptions(pid)[0];
      if (option && A.execute(pid, option.action).ok) log.push('chose ' + option.action.name + ' for the next age');
    } else if (blocking === 'NOTIFICATION_AGE_TRANSITION' || blocking === 'NOTIFICATION_ADVANCED_START') {
      const option = dedicationOptions(p)[0];
      if (option && A.execute(pid, option.action).ok) log.push(option.action.name ? 'took the dedication ' + option.action.name : 'finished the dedications');
    } else if (blocking === 'TRADITIONS' || blocking === 'CRISIS') {
      const option = policyOptions(p)[0];
      if (option) safe(() => Game.PlayerOperations.sendRequest(pid, PlayerOperationTypes.CHANGE_TRADITION, option.action.args));
      safe(() => Game.PlayerOperations.sendRequest(pid, PlayerOperationTypes.CONSIDER_ASSIGN_TRADITIONS, {}));
      log.push(option ? 'filled a policy slot' : 'kept current policies');
    } else if (blocking === 'UNITS' || blocking === 'UNIT_NEEDS_ORDERS' || blocking === 'STACKED_UNITS') {
      log.push(...A.forceClearUnits(pid));
      if (blocking === 'STACKED_UNITS') {
        for (const u of p.Units.getUnits()) {
          if (unitsAt(u.location).length < 2) continue;
          const to = (safe(() => Units.getReachableMovement(u.id), []) || []).map((i) => GameplayMap.getLocationFromIndex(i))
            .find((l) => !unitsAt(l).length && canMove(p, u, l.x, l.y));
          if (to) {
            Game.UnitOperations.sendRequest(u.id, UnitOperationTypes.MOVE_TO, moveArgs(to.x, to.y));
            log.push('separated stacked units');
            break;
          }
        }
      }
      // If the blocker survived the pass, escalate: a fresh order on every
      // unit with moves left, regardless of activity. This is the last resort
      // before the bridge gives up on the turn, so it must be unconditional.
      if (A.blocking(pid) === blocking) {
        for (const u of p.Units.getUnits()) {
          if (safe(() => u.Movement.movementMovesRemaining, 0) <= 0) continue;
          safe(() => Game.UnitCommands.sendRequest(u.id, 'UNITCOMMAND_CANCEL', {}));
          if (safe(() => Game.UnitOperations.canStart(u.id, 'UNITOPERATION_SKIP_TURN', INV, false).Success, false)) {
            Game.UnitOperations.sendRequest(u.id, 'UNITOPERATION_SKIP_TURN', INV);
            log.push('held a unit in place');
          }
        }
      }
    } else if (blocking === 'ASSIGN_NEW_RESOURCES') {
      assignResources(p);
      log.push('assigned resources');
    } else if (blocking === 'NOTIFICATION_CHOOSE_NARRATIVE_STORY_DIRECTION') {
      // A story direction needs a real choice, not a dismiss: pick the
      // first legal direction, or acknowledge when none is offered.
      const n = narrativeOptions(p);
      const option = n.options[0];
      if (option && A.execute(pid, option.action).ok) log.push('narrative: ' + option.label);
      else if (A.blocking(pid) === blocking) log.push('narrative choice not available');
    } else if (blocking === 'NEW_POPULATION') {
      // A growth city that never got a placement still blocks the turn.
      // Grow onto the first legal plot; the model re-decides growth in the
      // next decisions pass if the blocker clears.
      for (const c of p.Cities.getCities()) {
        if (!safe(() => c.Growth.isReadyToPlacePopulation, false)) continue;
        const places = populationOptions(pid, c);
        if (places.length && A.execute(pid, places[0].action).ok) {
          log.push('grew ' + text(c.name) + ' onto ' + places[0].label);
          break;
        }
      }
    } else if (blocking !== 'NONE') {
      const t = Game.Notifications.getEndTurnBlockingType(pid);
      const id = safe(() => Game.Notifications.findEndTurnBlocking(pid, t));
      if (id && !handled.has(id)) {
        handled.add(id);
        if (safe(() => Game.Notifications.canUserDismissNotification(id), false)) {
          Game.Notifications.dismiss(id);
          log.push('dismissed ' + blocking);
        } else {
          // Notices such as espionage results only clear when opened; then close what they open.
          safe(() => Game.Notifications.activate(id));
          closeInfoScreens();
          log.push('read ' + blocking);
        }
      }
    }
    return log;
  };

  A.endTurn = (pid) => {
    requireSeat(pid);
    const blocking = A.blocking(pid);
    if (blocking === 'UNITS' || blocking === 'UNIT_NEEDS_ORDERS' || blocking === 'STACKED_UNITS') {
      // Last line of defence: never let end-turn be refused for an unordered
      // unit. Give every such unit a safe order, then retry.
      A.forceClearUnits(pid);
      if (A.blocking(pid) !== 'NONE') return { ok: false, reason: A.blocking(pid) };
    }
    if (A.blocking(pid) !== 'NONE') return { ok: false, reason: A.blocking(pid) };
    safe(() => UI.Player.deselectAllUnits());
    GameContext.sendTurnComplete();
    return { ok: true };
  };

  globalThis.__ollama = A;
  return true;
})()
