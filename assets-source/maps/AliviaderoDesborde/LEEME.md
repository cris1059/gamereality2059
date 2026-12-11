# EL ALIVIADERO · DESBORDE — demo (2026-12-10)

Esta es la versión frenética de El Aliviadero: un mapa aparte, para probarlo junto al original y decidir con cuál nos quedamos.
Usa el mismo proceso y las mismas texturas que `../ElAliviadero` (las texturas se leen de `../ElAliviadero/hq/textures`).
Cumple `../ESTANDARES_MAPAS.md`: nada flota, ningún tubo acaba al aire, nada parpadea y las rutas están comprobadas.

## Qué cambia respecto a El Aliviadero
| | El Aliviadero | Desborde (demo) |
|---|---|---|
| Tamaño | 192 × 120 m | **128 × 84 m** |
| Del spawn al punto | ~13 s | **~8 s** por el patio (65 m) |
| Cobertura | patio abierto | casetas, contenedores, bombas, separadores y armarios en **tres alturas** |
| Vertical | galería +6 m (solo por rampas) | plataforma de compuertas **+3 m**: se sube de un doble salto o por rampa |
| Peligro | ninguno | **rebosadero** al sur, 14 m de hondo con agua: si caes, mueres |

## Doble salto (ArenaRulesConfig)
- Lo activa el atributo `DoubleJump = true` del mapa. El cliente lo ejecuta en `Combat/DoubleJump`, dentro de `MovementController`.
- Medido en Play con JumpPower 50: un salto sube **2.04 m**; el doble, **3.90 m** (unos 4.1 m si pulsas en la cima).
- Alturas de diseño:
  - **≤ 1.5 m** se salta con un salto: separadores, pantallas, protectores de la válvula y pretiles.
  - **2.6–3.0 m** se alcanza con doble salto: techos de las casetas (2.9), contenedores (2.66), la plataforma (3.0) y, desde ella, los armarios (+2.8).
  - **≥ 4.6 m** queda fuera de alcance: talleres (4.6), muros del spawn (6.5), cerramiento (9–10) y casa de compuertas (10).
- Los techos, las cubiertas y los equipos de techo de las casetas tienen colisión, porque se puede llegar a ellos.

## Zonas mortales (Match/HazardZones)
- Lo activa el atributo `Hazards = true`. Las cajas invisibles de la carpeta `Hazards` salen de `Data.Hazards`, que viene de `HAZARDS` en `work/arena_layout.py`.
- Si la raíz de un personaje vivo entra en una de ellas, muere. Se comprueba 15 veces por segundo por posición, no con Touched.
- El volumen del rebosadero empieza 2 m bajo el borde. Las bocas de desagüe quedan dentro de él, así que no te puedes salvar en ellas.
- Quién se lleva la baja: el último que te dio, si fue hace menos de 6 s. Si no, no es de nadie (atributo `DiedBy = "caida"`).
- Cómo se cruza el rebosadero:
  - pasarela de servicio (x ±48) y puente de compuerta (x ±14), con barandas;
  - tres bloques de disipación (x ±30), separados 1.4–1.85 m, que se cruzan de un salto cada uno.
- Probado en Play: en el puente sigues vivo; al caer mueres en 0.54 s.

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
