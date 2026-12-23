// Loads bridge/agent.js against a mock game and runs one scenario; prints JSON.
const fs = require('fs');
const path = require('path');

const sent = [];
const me = 1;
const unit = { id: { owner: 1, id: 5, type: 26 }, location: { x: 3, y: 3 }, type: 'U', Movement: { movementMovesRemaining: 2 } };
const foreign = (id, x) => ({ id: { owner: 0, id, type: 26 }, location: { x, y: 3 }, type: 'U' });
const players = {
  0: { id: 0, isMajor: true, Units: { getUnits: () => [foreign(1, 4), foreign(2, 20)] }, Cities: { getCities: () => [{ location: { x: 25, y: 3 } }] } },
  1: {
    id: 1, isTurnActive: true, Units: { getUnits: () => [unit] }, Cities: { getCities: () => [] },
    Diplomacy: { hasMet: () => false, isAtWarWith: () => false, willMoveStartWar: (_u, to) => ({ Success: to.x === 9 }) },
  },
};
let local = me;
let allowed = true;
const anyConst = new Proxy({}, { get: (_t, name) => name });
const operations = { canStart: () => ({ Success: allowed }), sendRequest: (...args) => sent.push(args[1]) };
Object.assign(globalThis, {
  UI: { isInGame: () => true }, Locale: { compose: (s) => s }, GameInfo: new Proxy({}, { get: () => Object.assign([], { lookup: () => null }) }),
  GameContext: { get localPlayerID() { return local; }, hasSentTurnComplete: () => false },
  Players: { get: (id) => players[id], getAlive: () => Object.values(players) },
  Game: { turn: 1, age: 0, UnitOperations: operations, Notifications: { getIdsForPlayer: () => [] } },
  UnitOperationTypes: anyConst, UnitOperationMoveModifiers: { ATTACK: 1, MOVE_IGNORE_UNEXPLORED_DESTINATION: 2 },
  GameplayMap: {
    getRevealedState: (_p, x) => (x < 10 ? 2 : 0),
    getPlotDistance: (ax, ay, bx, by) => Math.abs(ax - bx) + Math.abs(ay - by),
    getGridWidth: () => 60, getGridHeight: () => 38,
  },
  RevealedStates: { HIDDEN: 0, REVEALED: 1, VISIBLE: 2 },
  Visibility: { isVisible: () => true },
});
(0, eval)(fs.readFileSync(path.join(__dirname, '..', 'bridge', 'agent.js'), 'utf8'));
const A = globalThis.__ollama;
const attempt = (action) => { try { return A.execute(me, action); } catch (e) { return { ok: false, reason: String(e.message) }; } };
const move = (extra) => ({ type: 'move_unit', unit: unit.id, x: 4, y: 4, ...extra });

const out = {};
out.ok = attempt(move()).ok;
out.war = attempt(move({ x: 9 })).reason;
out.unowned = attempt(move({ unit: { owner: 0, id: 1, type: 26 } })).reason;
allowed = false;
out.illegal = attempt(move()).ok;
allowed = true;
local = 0;
out.notOurTurn = attempt(move()).reason;
local = me;
out.sent = sent.length;
const seen = A.snapshot(me).seen;
out.visibleForeignUnits = seen.units.map((u) => u.at);
out.foreignCities = seen.cities.length;
console.log(JSON.stringify(out));
