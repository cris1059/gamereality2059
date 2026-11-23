# PLAZA DESVELO — pasada de pulido (2026-11-22)

El diseño no cambia. `PlazaDesveloData.luau` (colisiones, spawns, zona de captura y luces) es idéntico byte a byte. Las rutas se comprobaron con PathfindingService: original y nuevo dan el mismo resultado en 12 tramos.

## Fuente y flujo
- **Generador:** `Modelos/Plaza Desvelo/build_plaza.py`.
  - Respaldo previo: `gamereality2059_backups/build_plaza-pre-traduccion-*.py`.
  - Una reconstrucción con el generador anterior reproducía exactamente el `.blend` (comprobado por huella de cada colección).
- **Export:** se reexportaron `PD_Suelo`, `PD_Fachadas`, `PD_Anuncios` y `PD_Props` a `Modelos/Plaza Desvelo/roblox/`. `PD_Fondo` no cambia.
  - Respaldo de los GLB anteriores: `gamereality2059_backups/PlazaDesvelo_GLB_pre_v2_*`.
- **Escena reconstruida:** `Modelos/Plaza Desvelo/Plaza Desvelo (EN pulido).blend`. El `.blend` original no se tocó.
- **Assets subidos a la cuenta 562540972** (Model, aprobados):

  | GLB | Asset en uso |
  |---|---|
  | PD_Suelo | 137198072004115 |
  | PD_Anuncios | 108912802950273 |
  | PD_Props | **70565487342476 (v3)** |
  | PD_Fachadas | **81062895221199 (v3)** |

  Assets intermedios que quedaron sin uso (se pueden archivar en el Creator Dashboard): PD_Props v2 88102469399777 y PD_Fachadas v2 118568749813902.

- **Studio:** importados e integrados con `PlazaDesvelo.Build(true)` en `ServerStorage.Maps.PlazaDesvelo`.
  - Mantiene 563 mallas. Las que no cambiaron coinciden en posición y tamaño.
  - Respaldo dentro del lugar: `ServerStorage.PlazaDesvelo_Respaldo_20261122`; bórralo cuando lo des por bueno.
  - **El lugar no se guardó: guarda en Studio (Ctrl+S).**

## Texto 3D del mapa (letras modeladas, inglés)
Se mantienen los nombres propios inventados: Desvelo, Lumen, Prisma, Arcadia, Nácar-9 y Nácar Óptima. Los identificadores internos (claves de `SHOPS`, elecciones del generador) siguen en español, así que el diseño no se mueve.

| Antes | Ahora |
|---|---|
| HOTEL / INSOMNIO (torre) · HOTEL INSOMNIO (recepción) | HOTEL / INSOMNIA · HOTEL INSOMNIA |
| CINE / LUMEN (torre) · CINE LUMEN (vestíbulo) | CINEMA / LUMEN · CINEMA LUMEN |
| VIVE DESPIERTO / NÁCAR-9 NUNCA DUERME | STAY AWAKE / NÁCAR-9 NEVER SLEEPS |
| AVISO DE DESALOJO / UNIDAD 38 · PLAZO 30 DÍAS | EVICTION NOTICE / UNIT 38 · 30 DAYS TO VACATE |
| AVISO DE DESALOJO (16 carteles de papel) | EVICTION NOTICE |
| HOY 21:00 · BARRIO SIN SUEÑO | TONIGHT 9 PM · SLEEPLESS BLOCK |
| EL GATO DEL NOVENO | THE NINTH-FLOOR CAT |
| LA ÓRBITA DE ELISA | ELISA'S ORBIT |
| ESTRENO · DESVELO | PREMIERE · DESVELO |
| CICLO CINE INSÓLITO | CULT CINEMA SEASON |
| FIDEOS NOCTURNOS / FIDEOS DEL CENTRO / FIDEOS 24 H / TALLARINES | NIGHT NOODLES / DOWNTOWN NOODLES / 24H NOODLES / NOODLE BAR |
| ELECTRÓNICA · REPARACIÓN TOUCHPHONE · MÓVILES | ELECTRONICS · TOUCHPHONE REPAIR · PHONES |
| RAMEN NÁCAR-9 · LIBROS · CÓMICS · LIBROS | NÁCAR-9 RAMEN · BOOKS · COMICS · BOOKS |
| CINE DESVELO · TAQUILLA · VINILOS · PALOMITAS · ESTRENOS | CINEMA DESVELO · TICKETS · VINYL · POPCORN · PREMIERES |
| CLÍNICA BARRIAL · CÓCTELES · ÓPTICA · LAVANDERÍA · FARMACIA | COMMUNITY CLINIC · COCKTAILS · OPTICIAN · LAUNDROMAT · PHARMACY |
| DPTOS EN RENTA · CONSULTORIO · TINTORERÍA | APTS FOR RENT · DOCTOR'S OFFICE · DRY CLEANERS |

- **Banderines** (0,48 m de ancho): una palabra corta (DOCTOR, CLEANERS, LAUNDRY, NOODLES, CINEMA, CLINIC, REPAIR, RENT).
- **Ajuste al espacio:** donde el generador fija un ancho máximo se usa ese ancho real; donde no, el texto conserva la huella del original y solo puede encogerse. Los letreros verticales mantienen la altura de su caja.
- **Imágenes con texto:** no hay. Todo el texto del mapa es geometría y los materiales son colores lisos, así que no hace falta ningún archivo original.

## Texto de scripts que ve el jugador en este mapa
- `MapsConfig` (tarjeta del mapa): DESVELO PLAZA · ZONE CONTROL · NÁCAR-9 · NIGHT DISTRICT, más la descripción. Lo mismo para NEXUS DISTRICT.
- `MapPicker`: TRAINING MODE · CHOOSE A MAP · NIGHT/DAY · TRAIN HERE · BACK.
- **Objetivo** (`MatchController`): NEUTRAL POINT / CAPTURING · CYAN TEAM / CYAN TEAM HOLDS THE POINT / POINT CONTESTED. Verificado en partida real con captura.
- **HUD de partida:** ZONE CONTROL · DESVELO PLAZA · FIRST TO 100 %, YOUR TEAM, CYAN/MAGENTA TEAM, IN COMBAT, GET READY, MATCH STARTS IN, HOLD P TO LEAVE THE MATCH, resultados (VICTORY/DEFEAT/DRAW, PLAYER KILLS DEATHS), munición, recarga, estado de vida, killfeed y marcas de impacto.
- **Entrenamiento:** DAMAGE ZONE (−20 HP / SEC · CRITICAL TEST), MED STATION (+25 HP / SEC), avisos [F] PICK UP / SWAP · arma, y la ayuda F PICK UP WEAPON · Q / E LEAN · R RELOAD · ALT + MENU TO LEAVE.
- **Arreglo de saltos de línea:** la línea de modo de `MatchBar` no cabía en 230 px (ya pasaba en español). Ahora usa todo el ancho de la barra (560 px).
- **Identificadores sin tocar:** claves de mapa, `id`, `ZonaDano`, `EstacionMedica`, nombres de Tool y códigos de error.

## Defectos corregidos (cambio mínimo, la secuencia aleatoria del generador intacta)
| Defecto | Causa | Arreglo |
|---|---|---|
| Parpadeo en Calle Prisma y Pasaje del Cine | El medio adoquín del aparejo trabado se añadía dentro del bucle: dibujado dos veces con colores distintos | Se dibuja una vez (se sigue consumiendo el número aleatorio) |
| Parpadeo en la estrella del punto de captura | Puntas diagonales en el mismo plano que la estrella | 3 mm por debajo |
| Parpadeo en el fondo de los locales (a través de escaparates) | Habitaciones 5 cm más anchas: paredes de fondo de vecinos coplanares en dos colores | Pared de fondo 4 u 8 mm más profunda (alternando); luces y planificación sin cambios |
| Parpadeo en la máquina de palomitas y en los sofás del hotel | Caras coincidentes | 5 mm de separación; respaldo del sofá en x = 12,975 (fuera del plano del marco y de los paneles) |
| Parpadeo de marcos de carteles en el cine-local | Cara trasera del marco en el plano de una pared | 3 mm hacia el interior |
| 87 balizas de antena flotando (hasta 3,3 m) y barras sobre mástiles cortos | Altura fija h+3 / h+4,5 con mástil aleatorio de 2,5–4,5 m | Siguen la altura real del mástil |
| 4 pasamanos de escaleras de incendios flotando | Sin postes | Postes en ambos extremos |
| 2 impostas flotando en el aire (y = 54,5 m) | Solar de 1 m sin masa propia | No se dibujan por encima del edificio que tienen detrás |
| 6 expositores de golosinas invisibles en el cine | 15 cm dentro del mostrador | En el frente del mostrador |

Revisados y descartados:
- **Huecos en fachadas (0) y en el suelo (0):** las juntas dejan ver la losa base, que es intencional.
- **Juntas desalineadas:** 0.
- **Texturas estiradas:** los GLB no tienen UVs, pero Roblox aplica bien las texturas (se comprobó la chapa estriada en las coberturas). El hormigón se ve liso, sin estiramiento; es una mejora posible, no un defecto.

## Pendiente fuera del alcance del mapa
- Menús del lobby y MorphLab siguen en español.
- Clase del personaje en el HUD ("CORREDOR"): viene del catálogo que comparte MorphLab.
- Arsenal de entrenamiento: 28 "armas" importadas con nombres de piezas (`Handle`, `Mag`, `Scope`, `MeshPart`, `Union`, `Toilet just a Thumbnail`) y la errata "FUTRISTIC".
- Quedan pequeños solapes visibles (< 0,4 m² cada uno) en detalles a altura: maceta/letrero y barandilla/letrero.
