(() => {
  const inv = { X: -9999, Y: -9999, UnitAbilityType: -1 };
  const out = {};
  for (const pid of [0, 1]) {
    const units = Players.get(pid).Units.getUnits();
    out['p' + pid] = units.map((u) => {
      const def = GameInfo.Units.lookup(u.type);
      const found = Game.UnitOperations.canStart(u.id, 'UNITOPERATION_FOUND_CITY', inv, false);
      const fortify = Game.UnitOperations.canStart(u.id, 'UNITOPERATION_SKIP_TURN', inv, false);
      return { id: u.id, type: def && def.UnitType, at: u.location, found: found && found.Success, skip: fortify && fortify.Success };
    });
  }
  const tech = GameInfo.ProgressionTreeNodes.length;
  out.p1Gold = Players.get(1).Treasury?.goldBalance;
  out.nodes = tech;
  return JSON.stringify(out);
})()
