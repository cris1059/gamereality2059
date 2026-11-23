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
