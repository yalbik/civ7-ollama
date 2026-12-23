// Single-player configuration with a second human slot on player 1.
(() => {
  Configuration.editGame().reset(GameModeTypes.SINGLEPLAYER);
  try { GameSetup.setGameParameterValue('MapSize', 'MAPSIZE_TINY'); } catch (e) { return 'mapsize ' + e; }
  Configuration.editPlayer(1).setSlotStatus(SlotStatus.SS_TAKEN);
  return 'ok';
})()
