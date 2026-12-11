# DESBORDE (demo): importar en Studio

Archivos de esta carpeta: `AD_ObraCivil`, `AD_Patio`, `AD_Galeria`, `AD_Rebosadero`, `AD_Spawns`, `AD_PuntoCentral` y `AD_Props` (.glb).
Las mallas se llaman `AD__<Material>__<código><n>`. Las anclas son `AD_Ancla_0/X/N_<Sector>`.

## Assets subidos demo 1 (Model, 2026-12-11) · place v254, HQ
| Sector | Asset id |
|---|---|
| AD_ObraCivil | 124233325084295 |
| AD_Patio | 124105231186947 |
| AD_Galeria | 82809860424065 |
| AD_Rebosadero | 82825490880515 |
| AD_Spawns | 140566260861332 |
| AD_PuntoCentral | 129495977843658 |
| AD_Props | 74916578333622 |

Inserta cada uno con `InsertService:LoadAsset(id)`, renómbralo `AD_<Sector>`, ponlo en `Workspace` y ejecuta
`require(game.ServerScriptService.CyberpunkOnlineServer.Maps.AliviaderoDesborde).Build(true)`.
