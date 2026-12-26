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
    id: 1, isTurnActive: true, Units: { getUnits: () => ourUnits }, Cities: { getCities: () => ourCities },
    Diplomacy: { hasMet: () => false, isAtWarWith: () => false, willMoveStartWar: (_u, to) => ({ Success: to.x === 9 }) },
  },
};
let local = me;
let allowed = true;
let blocking = 'NONE';
let sticky = false;
let turnCompletes = 0;
let notifications = [];
let ourUnits = [unit];
let ourCities = [];
const note = (id, type) => ({ id, Type: type, Target: null });
const anyConst = new Proxy({}, { get: (_t, name) => name });
const operations = {
  canStart: () => ({ Success: allowed }),
  sendRequest: (...args) => {
    sent.push(args[1]);
    if (args[1] === 'UNITOPERATION_SKIP_TURN' && !sticky) blocking = 'NONE';
  },
};
Object.assign(globalThis, {
  UI: { isInGame: () => true }, Locale: { compose: (s) => s }, GameInfo: new Proxy({}, { get: () => Object.assign([], { lookup: () => null }) }),
  GameContext: { get localPlayerID() { return local; }, hasSentTurnComplete: () => false,
    sendTurnComplete: () => { turnCompletes++; } },
  Players: { get: (id) => players[id], getAlive: () => Object.values(players) },
  Game: { turn: 1, age: 0, UnitOperations: operations, UnitCommands: operations,
    Notifications: {
      getIdsForPlayer: () => notifications.map((n) => n.id),
      find: (id) => notifications.find((n) => n.id === id) || {},
      getTypeName: (t) => t,
      getBlocksTurnAdvancement: () => false,
      getEndTurnBlockingType: () => blocking, findEndTurnBlocking: () => null,
    } },
  Units: { getQueuedOperationDestination: () => null, getReachableMovement: () => [] },
  EndTurnBlockingTypes: { UNITS: 'UNITS', NONE: 'NONE' },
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

// Event tracking: first snapshot seeds the roster; a later turn with a
// missing unit and a fresh notification must report the loss exactly once.
const firstEvents = A.snapshot(me).events;
out.seedEvents = firstEvents;
const settler = { id: { owner: 1, id: 7, type: 26 }, location: { x: 20, y: 10 }, type: 'U',
  Movement: { movementMovesRemaining: 2 } };
ourUnits = [unit, settler];
A.snapshot(me); // same turn: no diff
ourUnits = [unit]; // settler destroyed overnight
notifications = [note('n1', 'NOTIFICATION_UNIT_DESTROYED')];
Game.turn = 2;
out.lostEvents = A.snapshot(me).events;
out.lostEventsAgain = A.snapshot(me).events;
notifications = [note('n2', 'NOTIFICATION_CITY_LOST')];
out.notificationEvents = A.snapshot(me).events;

// Unstick / end-turn contract: always a list of notes, and end-turn must
// refuse a blocked turn after force-clearing, never send it.
blocking = 'UNITS';
const unstickResult = A.unstick(me);
out.unstickIsList = Array.isArray(unstickResult);
out.unstickNotes = unstickResult;
out.blockingAfterUnstick = blocking;
blocking = 'UNITS';
out.endTurnCleared = A.endTurn(me).ok;
out.endTurnBlockedAfterClear = blocking;
out.turnCompletes = turnCompletes;
sticky = true;
blocking = 'UNITS';
out.endTurnRefused = A.endTurn(me).ok;
out.endTurnBlocked = blocking;
out.turnCompletesSticky = turnCompletes;
console.log(JSON.stringify(out));
