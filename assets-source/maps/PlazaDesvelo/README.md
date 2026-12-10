# Plaza Desvelo — fuentes del mapa

Copia versionada de `C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo` (2026-11-22, versión en inglés y pulida). Desde el 2026-12-08 la fuente es esta carpeta.

| Archivo | Qué es |
|---|---|
| `build_plaza.py` | Generador de la escena en Blender (semilla 2059, determinista). Textos en inglés (`EN`, `EN_FLAG`); los nombres de `SHOPS` en español siguen siendo identificadores del diseño. |
| `export_roblox.py` | Exporta `roblox/PD_*.glb` y `src/server/Maps/PlazaDesveloData.luau`. |
| `plaza_check.py` | Comprobación sin conexión de los datos del juego (ver abajo). |
| `roblox/PD_*.glb` | Los 5 GLB que están en el juego (Suelo, Fachadas, Anuncios, Props, Fondo). |
| `Plaza Desvelo (EN pulido).blend` | Escena reconstruida con el generador actual. |
| `Plaza Desvelo.blend` | Escena anterior (textos en español), para referencia. |
| `Bocetos/`, `Conceptos/` | Planta, geometría métrica (`04_Geometria_metrica.json`) y arte conceptual. |

## Flujo de cambio
Los scripts trabajan en esta carpeta (`ROOT` es la del script) y escriben `src/server/Maps/PlazaDesveloData.luau`. La regeneración tarda unos 10 s:
```
blender -b --factory-startup --python build_plaza.py --python-expr "import bpy,os; bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('Plaza Desvelo (EN pulido).blend'), compress=True)" --python export_roblox.py
python -I plaza_check.py            (tiene que terminar en OK; --detalle lista las celdas de cada fallo)
```
- Guarda el `.blend` antes de exportar: la exportación deja en la escena sus copias en studs.
- `PD_Fondo.glb` sale con unos bytes distintos aunque la geometría sea la misma. Si no cambió nada, no lo subas.

Después:
1. Sube los GLB que cambien con Open Cloud e insértalos.
2. Ejecuta `PlazaDesvelo.Build(true)` con los módulos recién copiados.
3. Prueba en Play y guarda el place.

Detalle de la traducción y los defectos corregidos: `.roblox-harness/docs/PLAZA_DESVELO_PULIDO.md`.

## Tamaño: por decisión
PLAZA DESVELO es para otro modo de juego, más rápido y frenético. Por eso es más pequeña que los demás mapas: 96 × 64 m, 3 studs/m y una sola cota. Su tamaño y su escala no se cambian. El resto de `assets-source/maps/ESTANDARES_MAPAS.md` sí se aplica.

## Revisión con los estándares (2026-12-08)
- **Colores de equipo:** los anillos de spawn eran naranja al oeste (equipo A) y cian al este (equipo B, el magenta), y en Roblox se exportaban como plástico apagado. Ahora son neón cian (A) y magenta (B) de `MatchConfig.Teams`:
  - los pinta `PlazaDesvelo.luau` (`TeamColors`, `PaintTeams`)
  - `build_plaza.py` ya emite esos colores.
- **Simetría:** el trazado (`Bocetos/04_Geometria_metrica.json`) es especular respecto a x = 48 m.
  - Las cajas de colisión no coinciden una a una, porque el exportador las fusiona de oeste a este, pero ocupan lo mismo.
  - La única diferencia fuera de los vestíbulos era el banco de la jardinera alta: al oeste estaba en la cara exterior y al este en la que mira al centro. Ahora va en la cara exterior en los dos lados: 0 m² distintos.
  - Los vestíbulos (hotel y cine) conservan sus muebles propios: 16 m² distintos.
- **Comprobador `plaza_check.py`:** da OK. Mide:
  - la simetría por ocupación
  - que todo el suelo se alcance desde los dos spawns (solo queda un rincón de 0,2 m² detrás de un mueble del hotel, donde no cabe nadie)
  - 0 visuales entre spawns
  - las visuales largas (la más larga mide 60 m).
- **Nada flota:** la luna de HOTEL estaba a 10 cm de su panel, y la estrella y las letras de HOTEL/INSOMNIA y CINE/LUMEN a 3–6 cm. Ahora tocan el panel. En el `.blend` no queda ninguna pieza aislada.
- **Barandales:** los de balcones y escaleras de incendio están por encima del techo invisible (4,2 m), así que no los alcanza nadie.
- **Suite `src/server/Tests/PlazaDesveloTests.luau`:** cubre:
  - datos y huella
  - simetría por ocupación
  - spawns y zona
  - colores de equipo
  - partidas y entrenamiento
  - intro
  - mapa construido.
- **Subidos y montados:** PD_Anuncios `78287276042840` y PD_Props `130092826557950`. Suelo, Fachadas y Fondo no cambiaron.
  - `Build(true)` con módulos recién copiados: 563 mallas.
  - En Play pasan las 20 suites (PLAZA DESVELO 9/9).
  - Place guardado (versión 205).
- **Geometría v5 (2026-12-10, place v245):** reglas de FROST//ZERO v5 (`ESTANDARES_MAPAS.md` §4.1, §5 y §9). Copia de las fuentes anteriores en `_antes_v5/`.
  - **Flotantes:** `build_plaza.py` termina con `scripts/blend_floatcheck.py`. Parte cada malla en islas y exige que todas lleguen al suelo por contactos. Escribe `roblox/_revision/flotantes.json`. Daba 32 grupos sueltos y ahora da `FLOTANTES 0` (44 423 piezas):
    - los 22 banderines de las puertas colgaban 5 cm bajo su brazo: ahora llevan dos tirantes;
    - el rótulo CINE LUMEN del vestíbulo estaba 15 cm delante de su pared;
    - las antenas parabólicas de las azoteas flotaban 7,5 cm sobre su mástil.
  - **Perfiles:** las 114 cornisas son un prisma con perfil (friso, bocel, gola y goterón; `CORNICE_PROFILE`) en vez de dos cajas. Usa `scripts/mapgeo.py`.
  - **Props clonados:** balcones (32) y aires acondicionados (25, en dos tipos: `Aire` y `AireSoporte`, con ménsulas) se dibujan una vez, en el origen, con losa con goterón, pasamanos tubular y bases torneadas. Salen en `roblox/PD_Clones.glb`, con sus posiciones en `Data.Clones`. `Build()` los clona a `Visual.Clones`, con un Model por copia y RenderFidelity Automatic. Cada clon se comprueba también por dentro (0 flotantes). La ropa, las plantas y la gente de los balcones siguen en sus acumuladores. La secuencia del RNG no cambia.
  - **Subidos:**
    - PD_Clones `84383717917377`;
    - PD_Anuncios `83651047267420`;
    - PD_Fachadas `102571238465225` (286 879 → 277 020 triángulos).
    - Suelo, Props y Fondo no cambiaron.
  - **Validación:**
    - `plaza_check.py`: OK.
    - Renders: `review_renders.py` de cada clon.
    - Ningún clon entra en un muro (máximo 0,03 studs).
    - Play: 24 suites, 375/375 (PLAZA DESVELO 10/10, con el caso nuevo de clones).
  - **Sin texturas PBR** hasta que el usuario lo decida.
- **Diferencia con el estándar:** la colisión sale de una rejilla de 0,2 m sobre las zonas caminables del trazado (`export_roblox.py`), no de un trazado con roles como en FROST//ZERO.
