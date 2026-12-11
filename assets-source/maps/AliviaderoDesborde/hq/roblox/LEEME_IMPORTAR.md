# DESBORDE (demo): importar en Studio

Archivos de esta carpeta: `AD_ObraCivil`, `AD_Patio`, `AD_GaleriaNorte`, `AD_CanalDePurga`, `AD_SpawnA`, `AD_SpawnB`, `AD_PuntoCentral`, `AD_Compuertas` y `AD_Props` (.glb).
Las mallas se llaman `AD__<Material>__<código><n>`. Las anclas son `AD_Ancla_0/X/N_<Sector>`.

## Assets subidos demo v2.1 (Model, 2026-12-11)
| Sector | Asset id |
|---|---|
| AD_ObraCivil | 124229673497768 |
| AD_Patio | 121422438545891 |
| AD_GaleriaNorte | 109719790837078 |
| AD_CanalDePurga | 72559112947892 |
| AD_SpawnA | 88348473408752 |
| AD_SpawnB | 102167289303315 |
| AD_PuntoCentral | 137696621124955 |
| AD_Compuertas | 118714857185128 |
| AD_Props | 96451913237415 |

Inserta cada uno con `InsertService:LoadAsset(id)`, renómbralo `AD_<Sector>`, ponlo en `Workspace` y ejecuta
`require(game.ServerScriptService.CyberpunkOnlineServer.Maps.AliviaderoDesborde).Build(true)`.
