# FROST//ZERO · DESHIELO (prueba): importar en Studio

Archivos de esta carpeta: `FD_Terreno`, `FD_Hangar`, `FD_Patios`, `FD_Glaciar`, `FD_Grieta`, `FD_Centro` y `FD_Props` (.glb).
No hay `FD_Fondo`: el fondo se clona del `Visual.Fondo` de `ServerStorage.Maps.FrostZero`.
Las mallas se llaman `FD__<Material>__<código><n>`. Las anclas son `FD_Ancla_0/X/N_<Sector>`.
Las texturas PBR son las de FROST//ZERO (`FrostZero/hq/roblox/FZ_texturas.json`).

## Assets subidos (Model, v2 2026-12-12: isla del taladro con foso, pasarelas, torres de vigía y puente grúa; todos aprobados; place v278)

| Sector | Asset id |
|---|---|
| FD_Terreno | 121805418079497 |
| FD_Hangar | 94026953272555 |
| FD_Patios | 95980981602044 |
| FD_Glaciar | 95829035901157 |
| FD_Grieta | 100813166352456 |
| FD_Centro | 125467429551140 |
| FD_Props | 96615944330273 |

(v1, place v275: 133790614269819, 102778608025830, 138702597966401, 76025181882177, 82058212894991, 88303438287411, 81181703604685.)

Sube los GLB de uno en uno. Inserta cada uno con `InsertService:LoadAsset(id)`, renómbralo `FD_<Sector>` y ponlo en `Workspace`.
Después ejecuta `require(game.ServerScriptService.CyberpunkOnlineServer.Maps.FrostDeshielo).Build(true)`.
En Edit, copia antes los módulos: `require()` guarda en caché la versión anterior.
