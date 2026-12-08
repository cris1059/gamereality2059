# Plaza Desvelo — fuentes del mapa

Copia versionada de `C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo` (2026-11-22, versión en inglés y pulida).

| Archivo | Qué es |
|---|---|
| `build_plaza.py` | Generador de la escena en Blender (semilla 2059, determinista). Textos en inglés (`EN`, `EN_FLAG`); los nombres de `SHOPS` en español siguen siendo identificadores del diseño. |
| `export_roblox.py` | Exporta `roblox/PD_*.glb` y `src/server/Maps/PlazaDesveloData.luau`. |
| `roblox/PD_*.glb` | Los 5 GLB que están en el juego (Suelo, Fachadas, Anuncios, Props, Fondo). |
| `Plaza Desvelo (EN pulido).blend` | Escena reconstruida con el generador actual. |
| `Plaza Desvelo.blend` | Escena anterior (textos en español), para referencia. |
| `Bocetos/`, `Conceptos/` | Planta, geometría métrica (`04_Geometria_metrica.json`) y arte conceptual. |

Los scripts usan `ROOT = C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo`. Para trabajar desde aquí, cambia `ROOT` (y `DATA_OUT` en `export_roblox.py`).

Flujo de cambio: `build_plaza.py` en Blender, luego `export_roblox.py`, luego subir los GLB que cambien (Open Cloud o File > Import 3D), y por último `PlazaDesvelo.Build(true)` en Studio. Hay que guardar el lugar.

Detalle de la traducción y los defectos corregidos: `.roblox-harness/docs/PLAZA_DESVELO_PULIDO.md`.

## Revisión con los estándares (2026-12-08)
Revisado contra `assets-source/maps/ESTANDARES_MAPAS.md`.

**Corregido:**
- **Anillos de spawn en los colores de equipo.** En Blender eran naranja al oeste (equipo A) y cian al este (equipo B, el magenta), y en Roblox se exportaban como plástico apagado. Ahora son neón cian (A) y magenta (B) de `MatchConfig.Teams`:
  - los pinta `PlazaDesvelo.luau` (`TeamColors`, `PaintTeams`)
  - `build_plaza.py` ya emite esos colores.
- **Suite de pruebas nueva:** `src/server/Tests/PlazaDesveloTests.luau` (8 casos).

**Cumple:**
- 5 spawns por lado, mirando al centro, sin visual entre spawns
- zona en el centro
- consola de hackeo
- intro dentro del mapa
- mallas sin colisión.

Los barandales de balcones y escaleras de incendio están por encima del techo invisible (4,2 m), así que no los alcanza nadie. En el `.blend` solo hay una pieza aislada: una placa de rótulo a 10 cm de su panel, a 22 m de altura.

**No cumple (habría que hacer una v2 con el flujo estándar):**
- **Escala y huella:** 3 studs/m y 96 × 64 m, frente a 1 stud = 0,28 m y unos 192 × 120 m.
- **Alturas:** una sola cota de juego, sin rampas ni escaleras.
- **Simetría:** no es especular. Solo 38 de 195 sólidos tienen gemelo x → −x, y cada equipo juega un mapa distinto.
- **Colisión:** sale de una rejilla de 1 m sobre zonas caminables (`export_roblox.py`), no de un trazado con roles.
- **Comprobación:** no tiene comprobador de rutas ni de visuales.
