// Start a fixed-seed tiny single-player game with players 0 and 1 both human.
(() => {
  Configuration.editGame().reset(GameModeTypes.SINGLEPLAYER);
  GameSetup.setGameParameterValue('MapSize', 'MAPSIZE_TINY');
  GameSetup.setGameParameterValue('GameRandomSeed', 4242);
  GameSetup.setGameParameterValue('MapRandomSeed', 4243);
  Configuration.editPlayer(0).setSlotStatus(SlotStatus.SS_TAKEN);
  Configuration.editPlayer(1).setSlotStatus(SlotStatus.SS_TAKEN);
  engine.call('startGame');
  return 'started';
})()
