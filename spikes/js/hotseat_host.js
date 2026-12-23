// Configure and host a fixed-seed tiny hotseat game, the way mp-create-game.js does it.
(() => {
  Configuration.editGame().reset(GameModeTypes.HOTSEAT);
  GameSetup.setGameParameterValue('MapSize', 'MAPSIZE_TINY');
  GameSetup.setGameParameterValue('GameRandomSeed', 4242);
  GameSetup.setGameParameterValue('MapRandomSeed', 4243);
  return 'host=' + Network.hostMultiplayerGame(ServerType.SERVER_TYPE_HOTSEAT);
})()
