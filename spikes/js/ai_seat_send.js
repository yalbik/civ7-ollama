// Spike only: does sendRequest act for an AI player even though canStart says no?
(() => {
  const inv = { X: -9999, Y: -9999, UnitAbilityType: -1 };
  const u = Players.get(1).Units.getUnits()[0];
  Game.UnitOperations.sendRequest(u.id, 'UNITOPERATION_FOUND_CITY', inv);
  return 'sent for ' + JSON.stringify(u.id);
})()
