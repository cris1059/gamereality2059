# EL ALIVIADERO · DESBORDE — demo v2 (2026-12-11)

Esta es la versión frenética de El Aliviadero: un mapa aparte, para probarlo junto al original y decidir con cuál nos quedamos.
La v2 recupera el tamaño y las rutas de El Aliviadero (192 × 120 m) y le añade estructuras, cambios de altura, atajos de doble salto y pozos mortales repartidos por todo el mapa.
Usa el mismo proceso y las mismas texturas que `../ElAliviadero` (las texturas se leen de `../ElAliviadero/hq/textures`).
Cumple `../ESTANDARES_MAPAS.md`: nada flota, ningún tubo acaba al aire, nada parpadea y las rutas están comprobadas.
Todo lo añadido está marcado `DESBORDE` en `work/arena_layout.py`.

## Qué cambia respecto a El Aliviadero
| | El Aliviadero | Desborde v2 |
|---|---|---|
| Tamaño y rutas | 192 × 120 m; patio, galería y canal | **iguales** |
| Cobertura del patio | casetas sueltas, mucho hueco | + plataforma de bombas (+3 m), 3 contenedores, muro de válvulas, caseta de compresores y depósito, por lado |
| Vertical | galería +6 m por rampas | techos de casetas, contenedores, plataforma y banquetas del canal, **todos con escaleras o escalón** |
| Peligro | ninguno | **10 pozos mortales**: galería, patio, compuertas y canal, en los dos lados |

## Doble salto: ventaja, nunca obligatorio
- Solo lo tiene la clase **CORREDOR** (`ArenaRulesConfig.DoubleJump.classes = { "runner" }`, atributo `ClassId` del personaje) y solo en mapas con `DoubleJump = true`.
- Medido en Play (JumpPower 50, sprint 24): un salto sube **2.04 m** y cruza **3.56 m**; el doble sube **3.90 m** y cruza **6.2–7.1 m**.
- Reglas de diseño:
  - **≤ 1.5 m** se sube con un salto; huecos **≤ 2.5 m** los cruza cualquiera.
  - **2.4–3.4 m** de altura o huecos de **4.5–5.5 m**: solo con doble salto, y siempre hay escalera, rampa o rodeo cerca.
- Atajos del CORREDOR (por lado):
  - **Hueco de la galería** (x ±44–49): 5 m sobre un pozo. Los demás lo rodean por la pasarela trasera.
  - **Contenedor bajo la galería** (x ±31): escalón 1.2 → contenedor 2.66 → tablero +6 (3.34 m). Los demás suben por la rampa del patio.
  - **Plataforma de bombas** (+3 m, escalera al sur) → techo de la sala de derivación (5.45) de un doble salto.
  - **Banquetas del canal** (2.4 m sobre el lecho, 1.6 m bajo el patio): salir del canal sin ir a las rampas.
  - Muros de válvulas (2.4 m), techos de casetas (2.9–4.6 m) y contenedores: posiciones altas de tiro.

## Pozos mortales (Match/HazardZones)
- Lo activa el atributo `Hazards = true`. Las cajas invisibles de la carpeta `Hazards` salen de `Data.Hazards`, que viene de `HAZARDS` (lista `PITS`) en `work/arena_layout.py`.
- Si la raíz de un personaje vivo entra en una de ellas, muere. Se comprueba 15 veces por segundo por posición, no con Touched.
- Cada volumen empieza 2 m bajo el borde del pozo. Los pozos tienen borde ocre y balizas ámbar.
- Quién se lleva la baja: el último que te dio, si fue hace menos de 6 s. Si no, no es de nadie (atributo `DiedBy = "caida"`).
- Los 10 pozos, en espejo:
  - **pozo de la galería** bajo el hueco del tablero;
  - **pozo de bombeo** abierto en el patio norte;
  - **cámara de compuerta** delante de las compuertas a x ±30;
  - **dos sumideros** en el lecho del canal, fuera de la ruta baja.

## Cómo probarla
- Selector de mapas → **EL ALIVIADERO · DESBORDE**. Hay entrenamiento libre y dos partidas reales para el escuadrón: **DUELO · DEMO** y **CONTROL · DEMO**.
- También entra en la rotación (`MatchConfig.Maps`, la última), porque las tarjetas de modo lo necesitan. Si no se queda, se quita de ahí.

## Regenerar
```
cd work;  python make_arena_place.py
          blender -b --factory-startup --python make_arena_blend.py     # FLOTANTES 0, EXTREMOS 0, ARENA_GEOMETRY_OK
cd ../hq; blender -b --factory-startup --python hq_build.py             # ZFIGHT ... quedan 0, HQ_OK
          python make_collision_rbxmx.py
          python make_collision_luau.py                                 # -> src/server/Maps/AliviaderoDesbordeData.luau
```
Después, en Studio:
1. Inserta los `AD_<Sector>` (ids en `hq/roblox/LEEME_IMPORTAR.md`) como `Workspace.AD_<Sector>`.
2. Ejecuta `require(...Maps.AliviaderoDesborde).Build(true)`.
3. Guarda el place.

Si no encuentra las mallas `AD_*`, el mapa se construye en **BLOCKOUT** (la colisión dibujada en materiales lisos) y se puede jugar igual.
El fondo se clona de `ServerStorage.Maps.ElAliviadero`.
