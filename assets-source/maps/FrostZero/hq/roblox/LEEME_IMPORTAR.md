# FROST//ZERO → Roblox Studio

Mapa 5v5 de control de zona, 192 × 120 m. Tiene la misma escala que El Aliviadero (1 stud = 0,28 m) y techo invisible a 64 studs. Es una estación de perforación al aire libre en el polo.
Desde la v3 (2026-12-08) tiene simetría especular, como El Aliviadero: la colisión de B es la de A reflejada oeste-este. Las mitades están conectadas por una meseta glaciar continua al norte y una grieta continua al sur. Cada mitad tiene su propio aspecto: HAB-3 frente a HAB-7, SKADI frente a HEIMDALL, refinería frente a torre de comunicaciones y oruga frente a quitanieves.

## Archivos
| Archivo | Para qué |
|---|---|
| `FZ_Props.glb` (v5) | Una copia de cada prop clonado (contenedor ISO y caja de muestras), en el origen, con sus anclas `FZ_Ancla_*_Props`. Mallas `FZ__<Material>__PR_<Tipo>_<n>`. |
| `FZ_props.json` (v5) | Colocaciones de los props en metros del plano (x, y, z, yaw y tinte). `../make_frost_data.py` las pasa a `Data.Props`. |
| `_revision/flotantes.json` (v5) | Piezas que no tocan nada (debe estar vacío). |
| `FZ_*.glb` (7) | Mallas HQ en studs, sin texturas embebidas. El aspecto lo ponen los materiales de Roblox (Snow, Glacier, Ice, Metal, DiamondPlate y Neon) y, desde la v4, una SurfaceAppearance PBR en los metales y la pintura que crea `Build()` a partir de `Data.Textures`. |
| `../textures/FZ_*.png` (24) | Texturas PBR tileables de 1024 px horneadas por `../frost_materials.py`: Panel, Corrugado, Acero, Placa, Tanque y Peligro, cada una con Color, Normal, Roughness y Metalness. Panel y Corrugado son *overlay*: el alfa del color deja ver `Part.Color`, así una textura sirve para varios tintes. |
| `FZ_texturas.json` | (Se crea al subir las texturas.) Ids de las imágenes, `{"Panel": {"Color": id, "Normal": id, ...}}`. `../make_frost_data.py` los lee. |
| `FZ_manifest.json` | Referencia: mallas, materiales y triángulos. |
| `MontarFrostZero.luau` | Montaje en un paso desde la barra de comandos. |
| `../frost_hq.py` | Escena Blender, render y exportación: `blender -b --factory-startup --python frost_hq.py -- --render` |
| `../make_frost_data.py` | Genera `src/server/Maps/FrostZeroData.luau` a partir de `../../planos/frost_layout.py`. |

## Assets subidos v5.1 (Model, 2026-12-10) · sin z-fighting
`frost_hq.py` pasa `scripts/blend_zfight.py` antes de exportar: separa 4 mm las caras coplanares de materiales
distintos que se solapaban (88 piezas; tapas de cajas Acero/Panel, nieve sobre placas, bajos de neón del hangar).
Cambian Centro, Glaciar, Hangar, Patios y Props; Terreno, Grieta y Fondo siguen igual.
| Sector | Asset id |
|---|---|
| FZ_Centro | 88728238009265 |
| FZ_Glaciar | 136669413023034 |
| FZ_Hangar | 82627031983298 |
| FZ_Patios | 72553760081654 |
| FZ_Props | 111046893801724 |

## Assets subidos v5 (Model, 2026-12-10)
Solo cambian Patios, Glaciar, Grieta y Centro; Props es nuevo. Terreno, Hangar y Fondo siguen con los ids v4.
| Sector | Asset id |
|---|---|
| FZ_Patios | 130855386563105 |
| FZ_Glaciar | 136454611360305 |
| FZ_Grieta | 83314180887361 |
| FZ_Centro | 103710890163069 |
| FZ_Props | 105831584918703 |

## Assets subidos v4 (Model, 2026-12-10)
| Sector | Asset id |
|---|---|
| FZ_Terreno | 137201104711121 |
| FZ_Hangar | 123221188199583 |
| FZ_Patios | 108905800273252 |
| FZ_Glaciar | 128861393697974 |
| FZ_Grieta | 123868520390780 |
| FZ_Centro | 104572674930598 |
| FZ_Fondo | 106039648278023 |

## Assets subidos v3 (Model, 2026-12-08)
| Sector | Asset id |
|---|---|
| FZ_Terreno | 84144983511226 |
| FZ_Hangar | 86494471827379 |
| FZ_Patios | 124997337488706 |
| FZ_Glaciar | 116731994733400 |
| FZ_Grieta | 123523331735161 |
| FZ_Centro | 131891872584701 |
| FZ_Fondo | 112519757010772 |

Desde la v3 cada sector contiene las dos mitades completas. `Build()` ya no clona nada y pinta los neones `Neon_Equipo` en cian (A) y `Neon_EquipoB` en magenta (B).

## Pasos
1. Abre REALIDAD 2059 en Studio, en modo Edit, con Rojo conectado.
2. Pega `MontarFrostZero.luau` en View > Command Bar y pulsa Enter. El script (desde la v5 carga también `FZ_Props`):
   - carga los modelos que falten;
   - crea `ServerStorage.Maps.FrostZero`;
   - quita las copias de Workspace.
3. En Output debe aparecer `FROST//ZERO lista en ServerStorage.Maps: ... mallas`.
4. Pulsa Play. La suite `FROST//ZERO tests passed: N/N` también revisa el mapa construido.
5. Guarda el place.

## En el juego
- Rotación: `MatchConfig.Maps`. Entrenamiento: slot −4. Selector: `MapsConfig.Order` y `MapPicker` (`ART.FrostZero`).
- **Iluminación:** preset `tarde_polar`.
  - Es la tarde antes de anochecer, a las 17:18 y a 78° N: el sol está a unos 6° y se pone a las 18:00.
  - Luz cálida en el sol y bruma gris lila que suaviza la distancia.
  - En el selector sale `DUSK`.
- **Clima:** `ventisca`, una ventisca leve (`client/Weather/SnowField`). Tiene estas partes:
  - **Copos:** más densos, inclinados por el viento y con ráfagas. Mueren en la superficie más alta que cruzan a favor del viento, así no entran bajo techo.
  - **Nieve levantada:** ráfagas bajas que solo salen sobre celdas abiertas y viven poco, para no llegar a una pared.
  - **Velos:** velos tenues a media distancia.
  - **Bancos de niebla:** niebla espesa solo a lo lejos. Son dos anillos, a 210 y 300 studs de la cámara, fijados a ella para que la niebla nunca se acerque al correr. Con más `Density` en Atmosphere también se empañaba la media distancia.
  - **Cielo:** nubes rotas.
  - **Balizas:** rojas, parpadean.
- Intro: `MapIntroConfig.FrostZero`. Es especular: el equipo B ve las mismas tomas reflejadas oeste-este.
- Consola de hackeo: en la plataforma de perforación, al sur del taladro.
- **Modo hackeo y eventos de mapa (PROVISIONAL, de prueba, solo aquí):** `shared/Config/MapEventsConfig`, `server/Match/HackRound`.
  - Las partidas en FROST//ZERO se juegan a hackear la consola: mantener F 7 s la hackea y gana el equipo de quien lo hizo. Las bajas solo cuentan como marcador.
  - La ronda dura 5 minutos. A 1:30, 3:00 y 4:30 llega la **SUPER VENTISCA**, que dura 25 s: Atmosphere mucho más densa y fría, bancos de nieve cerca de la cámara, más copos y viento (`WeatherConfig.ventisca.storm`, nivel 0.75). Avisa 10 s antes.
  - Si a las 5:00 nadie ha hackeado, entra la **VENTISCA CRÍTICA** (nivel 1) y dura hasta que alguien hackee: es tiempo extra (`OVERTIME`).
  - En entrenamiento hay una tarjeta aparte, `FrostZero_Hack` (slot −5): la misma ronda; tras un hackeo empieza otra a los 8 s. La tarjeta normal de FROST//ZERO no cambia.
  - Los clientes leen el estado de atributos del mapa (`MapEvent`, `HackEndsAt`…); `HUD/MapEventBanner` lo anuncia.

## Estado v5 (2026-12-10): más geometría
Se tomó lo útil de blender-modeler (comprobar con números, perfiles y una sola copia editable de cada prop) y se adaptó a nuestra tubería. Su `forge3d` no se usa: sus motores útiles son servicios de pago de texto a 3D.
- **Comprobación de flotantes** en `frost_hq.py` (ver ESTANDARES_MAPAS §4.1):
  - La v4 tenía 57 piezas sueltas de 6 tipos; todas están corregidas.
  - Los pilotos de la torre se pegaron a la pata en `../../planos/frost_layout.py`. No tienen colisión.
  - Ahora sale `FLOTANTES 0`.
- **Perfiles:**
  - Los tanques son sólidos de revolución: faldón con brida y 8 pernos, cabeza toriesférica, anillos con chaflán y boca superior.
  - También el depósito de combustible A y los depósitos de la estación de bombeo.
  - Chimeneas de la refinería con base, dos juntas y boca hueca. La baliza va sobre el borde.
  - Pilares en H con placa base de pernos y placa de cabeza, y vigas del oleoducto en I.
  - Patas de la torre achaflanadas con zunchos.
  - Edificios con zócalo de vierteaguas inclinado y cornisa con talón y goterón, a inglete.
- **Props clonados:**
  - **Contenedores (22, ~1600 triángulos):** chapa grecada de verdad, largueros, postes y cantoneras, bocas de horquilla, puertas con barras de cierre, guías, levas y manetas, y placa CSC.
  - **Cajas de muestras (20, ~1100 triángulos):** nervios, asas con soportes metidos en el cuerpo, cierres de palanca, junta de tapa, pernos y orejetas.
  - `Build()` clona `FZ_Props` a cada colocación de `Data.Props` (`Visual.Props`, un Model por colocación) y tiñe el cuerpo: los 4 colores de contenedor, y Panel u ocre en las cajas.
  - LOD automático en los clones.
- **Triángulos:** los sectores suman ~130 000. Los props se dibujan ~57 000 veces en total, pero en memoria son solo ~2700, porque los clones comparten la malla.
- **Subido, construido y guardado:**
  - 5 GLB (ids arriba). `ServerStorage.Maps.FrostZero` tiene 343 mallas: 133 de sector y 210 de props en 42 colocaciones.
  - Cada prop coincide con su sólido de colisión (desvío máximo de 0,32 studs: chapa y cantoneras).
  - El place está guardado como versión 240. No está publicado.
- **Pruebas en Play:** 24 suites, 373/373. FROST//ZERO pasa 13/13; hay un caso nuevo de los datos de los props, y el mapa construido comprueba cada colocación, su posición y su tinte.
- Respaldo de la v4 en `hq/_v4`.
- **No verificado:** no hay capturas de Studio. El visor salía negro, y Studio avisa de que se reinicie porque cambió la versión del plugin Assistant. Los renders de Blender (`../../planos/render_*.png`) sí muestran los props colocados.

## Estado v4 (2026-12-10): pasada de detalle y texturas
- **Detalle de geometría (`frost_hq.py`, sección "pasada de detalle"):**
  - Edificios: montantes cada ~3 m, impostas entre plantas, marcos y vierteaguas con nieve en cada ventanal, y un climatizador en la cubierta.
  - HAB y casetas: rejillas de ventilación y apliques de luz.
  - Contenedores: puertas con barras de cierre, manetas y junta.
  - Cajas: asas y orejetas.
  - Tanques: boca de hombre hacia el centro y una toma con brida.
  - Nada de esto tiene colisión ni sobresale más de 6 cm de ella (salvo en las cubiertas). Todo está pegado a su superficie y con la base cerrada, así no se ve a través desde abajo.
  - `MAX_TRIS` baja a 8500 por malla: 141 mallas, unos 130 000 triángulos en total. La colisión no cambia (878 sólidos).
- **UV:** caja anclada al mundo con el tamaño de tesela de cada textura (`uv_box(me, tile_of(mat))`), así la textura tiene la misma escala en todo el mapa.
- **Subido, construido y guardado:**
  - Los 7 GLB v4 (ids arriba) y las 24 texturas (ids en `FZ_texturas.json`) están subidos.
  - `ServerStorage.Maps.FrostZero` tiene 141 mallas, 56 de ellas con SurfaceAppearance (6 texturas).
  - El place está guardado como versión 235. No está publicado.
- **v4.1:** la suciedad de Panel y Tanque bajó a la mitad y la metalicidad de la pintura pasó de 0,3 a 0,05. En Studio los paneles blancos se veían manchados. Se resubieron 4 imágenes.
- **Pruebas en Play:** 24 suites, 371/371. FROST//ZERO pasa 12/12. Hay un caso nuevo de texturas y, en el mapa construido, una comprobación de SurfaceAppearance por malla mediante `AlphaMode`, porque los mapas solo se leen con permisos de plugin.
- **Para cambiar una textura:**
  1. Edita `../frost_materials.py`.
  2. `blender -b --factory-startup --python frost_materials.py`.
  3. Resube solo las PNG que cambien (`git status` lo dice; el horneado es determinista).
  4. Actualiza `FZ_texturas.json`.
  5. `python -I ../make_frost_data.py`.
  6. Reconstruye con copias de los módulos.
- Respaldo de la v3 en `hq/_v3` y `planos/_v3`.

## Estado v3 (2026-12-08)
- **Subido, construido y guardado:** los 7 GLB están subidos (ids arriba). `ServerStorage.Maps.FrostZero` está reconstruido con sectores completos, sin copias `_B`, y tiene 879 sólidos. El place está guardado como versión 198. No está publicado.
- **Pruebas en Play:**
  - 19 suites; FROST//ZERO pasa 11/11.
  - Con rayos comprobé que los barandales de las escaleras y de los puentes, las vallas y las bajantes de la refinería chocan en los dos lados.
  - Los 10 spawns tienen suelo y espacio libre encima.
- **Ojo:** `execute_luau` en Edit guarda en caché los `require`. Para reconstruir, requiere copias de `FrostZero` y `FrostZeroData`, o reinicia Studio. Si no, `Build` usa los datos viejos.
- **Pendiente:** los planos 01–04 (`frost_planos.py`) todavía muestran la v2. Respaldo de la v2 en `hq/_v2` y `planos/_v2`.

## Estado v2 (2026-12-08)
- **Construido y guardado:** el mapa está construido en `ServerStorage.Maps.FrostZero` (180 mallas y 311 sólidos). El place está guardado como versión 194. No está publicado.
- **Pruebas en Play:**
  - 19 suites, 323/323. FROST//ZERO pasa 10/10, también la parte que revisa el mapa construido.
  - Las 18 rampas tienen el lado alto donde corresponde.
  - Los 10 spawns tienen suelo bajo los pies y espacio libre encima.
  - El pathfinding llega a todas las rutas: el punto está a 98 m del spawn A y el spawn B a 203 m.
  - La nieve se activa con la luz polar.
