# El Aliviadero → Roblox Studio

Todo lo necesario está en esta carpeta.

| Archivo | Para qué |
|---|---|
| `El_Aliviadero_5v5.rbxlx` | Lugar base: colisión, 10 spawns, 2 equipos, punto de captura con su script, Lighting y 21 luces |
| `AL_*.glb` (8) | Mallas HQ en studs, con sus texturas PBR 1024 px dentro |
| `MontarAliviadero.luau` | Script de montaje para la barra de comandos |
| `AL_manifest.json` | Referencia: piezas, materiales, luces |

## Pasos
1. **Abre** `El_Aliviadero_5v5.rbxlx` en Studio (File > Open from File).
2. **Importa los 8 GLB** con File > Import 3D, uno por uno (o varios a la vez si tu versión lo permite):
   `AL_ObraCivil`, `AL_Patio`, `AL_GaleriaNorte`, `AL_CanalDePurga`, `AL_SpawnA`, `AL_SpawnB`, `AL_PuntoCentral`, `AL_Compuertas`.
   - Deja las opciones por defecto. No te preocupes por la escala ni la posición: el script las corrige con las anclas.
   - Si el importador ofrece importar materiales o texturas, actívalo.
3. **Ejecuta el montaje**: View > Command Bar, pega el contenido de `MontarAliviadero.luau` y pulsa Enter.
   En Output debe salir `[Aliviadero] <sector>: alineado` 8 veces y el resumen de mallas.
4. **Lighting > Technology = Future** (no se puede cambiar por script).
5. **Prueba** con Play: aparición, caminar por las 3 rutas, captura del punto.
6. **Guarda** el lugar.

## Si algo sale distinto
- **"Sin texturas PBR: ..."**: el importador no creó los `SurfaceAppearance`. Esas piezas usan el material y el color medio de su textura, que se ven bien de lejos. Para las texturas completas, sube las imágenes de `../textures/AL_<Material>_{Color,Normal,Roughness,Metalness}.png` (Asset Manager > Bulk Import), copia los ids en la tabla `IDS` del script, quita el `--` de esa línea y vuelve a ejecutarlo. Las piezas que ya estaban montadas se actualizan.
- **"no encontrado"**: falta importar ese GLB, o el importador cambió el nombre de las anclas `AL_Ancla_*`.
- **Ctrl+Z** deshace todo el montaje.

## Cómo queda
- `Workspace.ElAliviadero_HQ`: la parte visual (305 MeshParts, ~218k triángulos, ninguna de más de 9.4k). No tiene colisión.
- `Workspace.ElAliviadero` (del `.rbxlx`): la colisión, invisible. La corona del punto sigue visible porque el servidor cambia su color al capturar. Los spawns, el volumen de captura y las luces no cambian.

## En el juego REALIDAD 2059 (2026-12-04)
El mapa es `ServerStorage.Maps.ElAliviadero` y se juega en **MODO ENTRENAMIENTO** (slot −3, x = −2000). El lugar **no está guardado**: guardar o publicar queda a cargo del usuario.
- **Lo construye `src/server/Maps/ElAliviadero.luau`**: `require(game.ServerScriptService.CyberpunkOnlineServer.Maps.ElAliviadero).Build()` en la barra de comandos, en modo Edit, con los 8 modelos `AL_*` insertados.
  - Toma los modelos sueltos (los alinea por sus anclas) o la copia ya alineada `Workspace.ElAliviadero_HQ`, y los quita de Workspace.
  - `Build(true)` lo rehace y conserva los sectores que no se vuelvan a insertar.
- **La parte de juego sale de `src/server/Maps/ElAliviaderoData.luau`**, generado por `../make_collision_luau.py` desde `AL_Colision.rbxmx`:
  - 200 sólidos de colisión y el techo invisible a 64 studs.
  - Los 10 spawns (`Spawns/TeamA`, `Spawns/TeamB`).
  - `Objectives/CaptureZone` y los 48 segmentos del anillo.
  - Las 26 luces de trabajo.
- **Entrenamiento**, en el patio A:
  - 30 pedestales de armas frente al mamparo del spawn A.
  - 5 maniquíes delante del contenedor petróleo.
  - La zona de daño en el ala norte y la estación médica en el ala sur.
- **Luz:** el preset `tormenta` de `MapsConfig`: tarde nublada, niebla densa gris (Atmosphere 0.42: el punto central se ve desde el patio y el fondo se pierde). `crepusculo` (el atardecer seco de Blender) sigue disponible.
- **Tormenta** (`MapsConfig.Maps.ElAliviadero.weather = "tormenta"`, solo este mapa; `src/client/Weather`, `WeatherConfig`, `shared/Weather/StormSchedule`):
  - Lluvia en celdas alrededor de la cámara que se cortan en el primer techo (no llueve dentro de la galería), salpicaduras y ondas en el suelo plano, cortinas de lluvia lejanas y niebla baja con el viento.
  - Rayos ramificados que bajan de una nube iluminada, dibujados proyectados a 260 studs (la niebla no se los come) y cortados por encima de los muros. Iluminan toda la escena con cada descarga de retorno. Hay relámpagos dentro de las nubes.
  - Truenos con el retardo del sonido (0.28 m/stud, 343 m/s): chasquido si caen cerca, retumbo grave y apagado si caen lejos. La lluvia suena distinta bajo techo.
  - Es determinista: todos los clientes de la misma copia ven y oyen los mismos rayos, sin red.
  - Calidad gráfica: `GraphicsConfig.Profiles.*.weather`.
  - Texturas: `clima/make_weather_textures.py` las genera en `clima/` de esta carpeta, subidas como Decal:

    | Textura | Image id |
    |---|---|
    | AL_LluviaGota | 98779379728713 |
    | AL_LluviaCortina | 134126549817880 |
    | AL_Salpicadura | 102404114563582 |
    | AL_Onda | 81380713433461 |
    | AL_Niebla | 97465275359781 |
    | AL_RayoBrillo v2 | 102737740678532 |

  - Sonidos: ProSoundEffects (gratis, Creator Store).
  - Pruebas: suite `src/server/Tests/WeatherTests.luau`.
- **Selector de mapas:** la tarjeta lleva su esquema (`MapPicker`, `ART.ElAliviadero`).
- **Pruebas:** suite `src/server/Tests/ElAliviaderoTests.luau`.
- **Partidas:** está en la rotación de `MatchConfig.Maps`, junto a NEXUS DATA VAULT, Plaza Desvelo y FROST//ZERO (Distrito Nexus se borró el 2026-12-10).
- **Consola de hackeo:** en el centro del punto, sobre las placas de la válvula y mirando al canal (`MapsConfig.Maps.ElAliviadero.props`). La pone `MapProps` en cada copia, tanto en partidas como en entrenamiento.

| Sector | Asset id (Model, paquete) |
|---|---|
| AL_ObraCivil | 76128100685934 (v9; v8 99882720690561) |
| AL_Patio | 113643523254393 (v9; v8 132329811121165) |
| AL_GaleriaNorte | 112292733232976 (v9; v8 98187716605951) |
| AL_CanalDePurga | 117382785939743 (v9.1; v9 112810174050934; v8 87907667733964) |
| AL_SpawnA | 107394272168876 |
| AL_SpawnB | 116551069018141 (v8; antes 105610577775326) |
| AL_PuntoCentral | 110270683226046 |
| AL_Compuertas | 129863595009053 (v9.1; v9 117471675690231; v8 126674112931166) |
| AL_Props | 87837595964253 (v9, nuevo: una copia de cada prop clonado; no es un sector, lo clona `Build()`) |

Open Cloud no acepta `.rbxmx` como Model, por eso `AL_Colision.rbxmx` no se sube y la capa de juego se reconstruye desde los datos Luau.
`MontarAliviadero.luau` acepta los dos nombres de ancla (`AL_Ancla_0_<sector>` o `AL_Ancla_0` dentro de `AL_<sector>`). Para montarlo en otro sitio, cambia `ORIGIN`.

## Revisión con los estándares (v8, 2026-12-08)
Revisado contra `assets-source/maps/ESTANDARES_MAPAS.md`. Cambios en `../../work/arena_layout.py`, regenerado todo (`make_arena_place.py`, `make_arena_blend.py`, `hq_build.py`, `make_collision_rbxmx.py`, `make_collision_luau.py`):
- **Barandales con colisión desde el suelo:** antes solo chocaba el pasamanos (0,96–1,12 m) y con el deslizamiento (la cadera baja 0,39 m) se podía pasar por debajo. Ahora cada barandal abierto tiene una losa invisible de 0,15 × 1,12 m (pieza con `tag="solo_colision"`: está en la colisión, no en las mallas). Son 20, y siguen siendo 200 sólidos.
- **Nada flota:** las marcas de nivel (muro norte), las de avenida (canal) y las placas de las compuertas estaban a 8–9 cm de su pared; ahora apoyan en ella.
- **Simetría especular:** la bomba interior de B era la de A girada, no reflejada (4 sólidos sin gemelo). Ahora `pump(..., flip=-s)` y los 200 sólidos tienen gemelo.
- **Equipo B en magenta** (`Neon_Magenta`, FF3CAA, el de `MatchConfig.Teams.B`). Antes era ámbar, aunque sus placas de spawn ya eran magenta. El ámbar queda para las lámparas.
- GLB nuevos: ObraCivil, Patio, CanalDePurga, Compuertas y SpawnB (tabla de arriba). Build con módulos recién copiados.
- QA en Play: 20 suites, El Aliviadero 13/13 (casos nuevos: gemelo especular, losas de barandal, equipo B magenta, intro reflejada, mapa construido). Rayos a 0,11, 0,31, 0,56 y 0,81 m contra los 20 barandales: 240/240 detenidos. Revisión de piezas aisladas en el `.blend`: 0. Place guardado (versión 202).

## v9 (2026-12-10): geometría con las reglas de FROST//ZERO v5
Las herramientas comunes están en `scripts/mapgeo.py` (perfiles y comprobación de flotantes, sin Blender). Cambios en `../../work/arena_layout.py` y `make_arena_blend.py`, `../hq_build.py` y `../make_collision_luau.py`. Respaldo de la v8 en `../../_v8/`.
- **Comprobación de flotantes** (`make_arena_blend.py`, salida en `_revision/flotantes.json`):
  - Encontró un fallo real: los 4 tramos de cada fila del **colector sur flotaban 0,96 m** sobre el lecho del canal y además no tenían colisión.
  - Ahora apoyan en 16 pedestales de hormigón, tienen colisión y sus tramos son simétricos (antes uno de los centrales no lo era).
  - Son 24 sólidos más: **224**. Ahora sale `FLOTANTES 0` (1585 piezas, y 0 dentro de cada prop).
- **Perfiles** (piezas `kind="mesh"`: no van al `.rbxlx` ni se biselan; se suavizan por ángulo, con aristas vivas a partir de 32°):
  - Vigas de canto de la galería en I.
  - En las 12 casetas del patio y de ribera: zócalo con vierteaguas, cornisa con talón y goterón a inglete, y cubierta de chapa.
  - Bombas con carcasa torneada (cabeza redondeada, motor con aletas y cubo).
  - Albardillas achaflanadas sobre los muros del cerramiento.
  - La colisión de lo que ahora dibuja un perfil o un prop sigue igual: la pieza queda como `solo_colision` (invisible).
- **Props clonados** (`AL_Props.glb` más `Data.Props`; `Build()` los clona en `Visual.Props`, con LOD automático):

  | Prop | Colocaciones | Triángulos | Qué tiene |
  |---|---|---|---|
  | Pila de la galería | 12 | ~440 | Zócalo, fuste achaflanado con zunchos, capitel escalonado, cabezal y placas de apoyo |
  | Poste de servicio | 6 | ~640 | Placa base con pernos, fuste cónico con collarín, caja de registro y cabezal achaflanado. La franja de equipo se queda en el sector |
  | Silo de compensación | 4 | ~2400 | Losa, virola con costuras y 5 anillos, techo cónico con boca de hombre y respiradero, escalera rasante y registro |

  Lo que sobresale de la colisión a la altura de juego mide menos de 6 cm.
- **Exportación:** los props no se trocean por teselas de 48 m (`split(..., tile=False)`). Las mallas se llaman `AL__<Material>__PR_<Tipo>_<n>`. `MontarAliviadero.luau` no los monta: los clona `Build()`.
- **Subida:** subir varios GLB grandes (15–17 MB) a la vez dio `Unknown Error` en 3 de 5. De uno en uno subieron sin problema.
- **QA:**
  - Las rutas siguen libres (3498 muestras).
  - Cada prop construido cae sobre su sólido (desvío 0,00 studs) con la base a nivel.
  - 24 suites, **374/374**; El Aliviadero 14/14, con el caso nuevo de los props.
  - Place guardado (versión 243).
  - Las capturas de Studio salían en negro, porque Studio pide reiniciarse. La revisión visual se hizo con `scripts/review_renders.py` (`--objeto "*PR_<Tipo>"`).

## v9.1 (2026-12-10): extremos de tubo
Fallos que encontró el usuario jugando. La comprobación de flotantes no los veía, porque un contacto lateral cuenta como apoyo.
- **Líneas de impulsión (A y B):**
  - Empezaban a 1 m del suelo, colgando junto al taller de ribera. Ahora nacen de un macizo de hormigón con brida.
  - Acababan al aire junto a la compuerta 03, con los dos últimos tramos solapados. Ahora entran en una cámara de válvulas sobre un pilar, como los de x 52 y 69. Las diagonales bajan sin cambiar de y; antes se tocaban.
- **Colector sur:** los 16 extremos de los tramos acababan cortados en los pasos del canal. Ahora cada tramo nace y muere dentro de un macizo de anclaje que llega al lecho. Los pasos no cambian.
- **Comprobación nueva:** `make_arena_blend.py` exige `EXTREMOS DE TUBO AL AIRE 0`, además de `FLOTANTES 0`.
- **Colisión:** 234 sólidos. Son 14 más (8 macizos, 2 bases, 2 cámaras y 2 pilares) y 4 menos (los tramos finales que sobraban).
- **Subidos:** AL_CanalDePurga y AL_Compuertas. Los demás sectores no cambian.
- **Validación:**
  - `ARENA_GEOMETRY_OK`: 3498 muestras de ruta.
  - Las bases quedan a ras de suelo, los macizos en el lecho (−4 m) y las cámaras sobre su pilar.
  - Play: 375/375. Place v248.
