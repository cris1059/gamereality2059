# DESBORDE (demo): importar en Studio

Archivos de esta carpeta: `AD_ObraCivil`, `AD_Patio`, `AD_GaleriaNorte`, `AD_CanalDePurga`, `AD_SpawnA`, `AD_SpawnB`, `AD_PuntoCentral`, `AD_Compuertas` y `AD_Props` (.glb).
Las mallas se llaman `AD__<Material>__<código><n>`. Las anclas son `AD_Ancla_0/X/N_<Sector>`.

## Assets subidos demo v2 (Model, 2026-12-11)
| Sector | Asset id |
|---|---|
| AD_ObraCivil | 73630470920322 |
| AD_Patio | 129949247945207 |
| AD_GaleriaNorte | 109719790837078 |
| AD_CanalDePurga | 72880724784436 |
| AD_SpawnA | 88348473408752 |
| AD_SpawnB | 102167289303315 |
| AD_PuntoCentral | 114778803816032 |
| AD_Compuertas | 98247473139290 |
| AD_Props | 96451913237415 |

Inserta cada uno con `InsertService:LoadAsset(id)`, renómbralo `AD_<Sector>`, ponlo en `Workspace` y ejecuta
`require(game.ServerScriptService.CyberpunkOnlineServer.Maps.AliviaderoDesborde).Build(true)`.
