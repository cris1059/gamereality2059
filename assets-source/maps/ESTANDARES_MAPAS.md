# Estándares de mapas de REALITY 2059

La referencia es **FROST//ZERO v3** (`assets-source/maps/FrostZero`, 2026-12-08).
Todo mapa nuevo, y toda revisión de uno existente, debe cumplir esto. Solo se cambia si el usuario lo pide.

## 1. Flujo de trabajo: una sola fuente de medidas
| Paso | Archivo (FROST//ZERO) | Qué hace |
|---|---|---|
| Trazado | `planos/frost_layout.py` | Es la fuente única de medidas, en metros (x al este, y al norte, z hacia arriba). Cada elemento tiene rol, colisión y lado (A, B o C).<br>Los contornos orgánicos son polígonos suavizados con Chaikin, con puntos duros donde apoyan rampas, escaleras y puentes. La colisión del terreno se genera aquí mismo. |
| Comprobación | `planos/frost_check.py` | Rejilla de 0,25 m con pasos de hasta 0,6 m. Comprueba:<br>• todo el mapa es alcanzable<br>• las rutas están libres (también por debajo de los puentes)<br>• hay **0 visuales entre spawns**<br>• informa de las visuales de más de 80 m y de más de 120 m.<br>Tiene que terminar en `OK`. |
| HQ en Blender | `hq/frost_hq.py` | `blender -b --factory-startup --python frost_hq.py -- [--render]` genera:<br>• la escena<br>• los renders de revisión<br>• un GLB por sector, en studs (**1 stud = 0,28 m**), con menos de unos 9000 triángulos por malla<br>• el `manifest`. |
| Datos | `hq/make_frost_data.py` | Genera `src/server/Maps/<Mapa>Data.luau` con sólidos, anillo, luces, spawns y entrenamiento. Se ejecuta con `python -I`. |
| Juego | `src/server/Maps/<Mapa>.luau` | `Build(true)`:<br>• adopta los modelos `<XX>_*` por sus anclas<br>• crea la colisión invisible, el techo invisible, los spawns, la zona y las luces<br>• pinta los neones de equipo. |
| Montaje | `hq/roblox/Montar<Mapa>.luau`, `LEEME_IMPORTAR.md` | Guardan los ids de los assets subidos, el estado y las pruebas hechas. |

Nunca edites el GLB ni el `.blend` a mano: el cambio se hace en el trazado o en el generador, y se regenera todo.
Antes de rehacer una versión, respalda la anterior en `_vN/`.

## 2. Formato
- Control de zona, 5 contra 5. Huella de unos 192 × 120 m, a la escala de El Aliviadero, con techo invisible a 64 studs.
- Cinco spawns por equipo, dentro de su base y mirando al centro. Cada spawn tiene suelo y espacio libre encima.
- Varias cotas de juego, por ejemplo −3, 0, +1,75 y +3,5 m, unidas por rampas y escaleras.

## 3. Diseño
- **Simetría especular:** la colisión de B es la de A reflejada (x → −x). Cada mitad tiene **su propio aspecto**: edificios, colores, vehículos y rótulos distintos. B no debe sentirse una copia de A.
- **Mitades conectadas de forma orgánica**, como en El Aliviadero: elementos continuos que cruzan el mapa (meseta, grieta, canal), no dos mitades pegadas.
- Tres rutas (alta, central y baja) más rutas alternativas, y un centro memorable (la torre).
- Coberturas para cortar las visuales largas. Ninguna línea de visión entre spawns.

## 4. Coherencia: reglas permanentes
1. **Nada flota.**
   - Tuberías, respiraderos, pasamanos, rótulos, vigas, antenas y escalerillas se conectan físicamente al suelo, a una pared, a la cubierta o a un poste.
   - Los soportes llegan al suelo.
   - Los rótulos van sobre un panel o bastidor pegado a su superficie.
2. **Barandales, vallas y pasamanos:**
   - Tienen postes hasta el suelo o los peldaños, y **colisión**.
   - También tiene colisión cualquier pieza delgada con la que un jugador pueda chocar.
3. **Nada se ve a través:**
   - sin caras faltantes ni rendijas
   - las paredes del terreno coinciden con el suelo y con la parte de arriba
   - el borde del mapa se une al fondo sin huecos ni escalones abiertos
   - los edificios están cerrados por todos sus lados.

## 5. Acabado visual
- **Superficies:**
  - Nieve, hielo, roca y neón usan los materiales de Roblox (Snow, Glacier, Ice, Slate y Neon), sin textura.
  - Metales y pintura llevan, desde FROST//ZERO v4, texturas PBR procedurales de 1024 px:
    - Se hornean con nuestra tubería: `hq/frost_materials.py`, sobre la de El Aliviadero (`hq_materials.py`).
    - Se suben como **Image**.
    - Las monta `Build()` como SurfaceAppearance; los GLB no llevan texturas embebidas.
    - Las UV son de caja anclada al mundo, con la tesela de cada textura.
    - Si una misma textura sirve para varios colores, usa *overlay*: el alfa del color deja ver `Part.Color`.
  - Pintura: metalicidad cercana a 0 y suciedad suave. En Studio, una suciedad oscura por encima de ~0,1 de alfa mancha los paneles blancos.
  - Los demás mapas siguen sin texturas hasta que el usuario lo decida.
- Aristas achaflanadas en cajas, contenedores y edificios.
- Relieve y estratos en las paredes del terreno; acumulación según el clima (nieve en los bordes, montones de nieve, carámbanos).
- Neón de equipo: `Neon_Equipo` en cian para A y `Neon_EquipoB` en magenta para B.
- Fondo que llega lejos (hasta unos 560 m) y empieza justo en el borde del mapa, a su misma altura.

## 6. Integración en el juego
- `MapsConfig` (orden y descripción), `MatchConfig.Maps` y el hueco de entrenamiento.
- `MapPicker`: la miniatura `ART.<Mapa>` dibuja el trazado real.
- `MapIntroConfig`: tomas dentro del mapa. B ve las mismas tomas reflejadas (con simetría especular no se usa `pointSymmetric`).
- Preset de luz, clima (`WeatherConfig`) y consola de hackeo en el punto.
- La suite `src/server/Tests/<Mapa>Tests.luau` se registra en `init.server.luau` y cubre:
  - medidas y escala, y conteos de los datos
  - sólidos dentro de la huella
  - gemelo especular de cada sólido
  - spawns y zona de captura
  - materiales
  - que el mapa aparezca en partidas y entrenamiento
  - la intro
  - colisión de barandales y vallas
  - el mapa construido: sectores completos y neones de los dos equipos.

## 7. Entrega
1. `frost_check.py` en `OK`.
2. Revisión en Blender con cámaras cercanas: extremos de las paredes, bajo los puentes, esquinas del borde, escaleras, rótulos y tuberías.
   Además, pasa cada GLB por `scripts/review_renders.py`, que da triángulos por malla contra el límite del mapa, bordes abiertos y vistas alrededor del modelo. Usa `--motor workbench` para ver las caras faltantes y `--objeto` para un edificio o prop concreto.
3. Subir los GLB con Open Cloud (`/assets/v1/assets`, tipo Model) e insertarlos.
4. `Build(true)` con **módulos recién copiados**: `execute_luau` en Edit guarda en caché los `require`, y si no se copian, `Build` usa los datos viejos.
5. En Play:
   - todas las suites pasan
   - lanzar rayos contra barandales, vallas y bajantes, en los dos lados
   - los spawns tienen suelo y espacio libre encima.
6. Guardar el place, actualizar `LEEME_IMPORTAR.md` (ids, versión y pruebas) y hacer commit.

## 8. Estado de los mapas (2026-12-08)
| Mapa | Estado | Detalle |
|---|---|---|
| FROST//ZERO v3 | Cumple (es la referencia) | `FrostZero/hq/roblox/LEEME_IMPORTAR.md` |
| El Aliviadero v8 | Cumple | Revisado y corregido: barandales con colisión desde el suelo, marcas pegadas a su pared, bomba de B reflejada y equipo B en magenta. Su flujo es `work/arena_layout.py`, `make_arena_*`, `hq_build.py` y `make_collision_*`. Ver `ElAliviadero/hq/roblox/LEEME_IMPORTAR.md`. |
| PLAZA DESVELO | Cumple (salvo el formato, por decisión) | Es para otro modo de juego, más rápido y frenético. Por eso es más pequeña (96 × 64 m, 3 studs/m, una cota), y su tamaño y escala no se tocan. Todo lo demás cumple:<br>• simetría especular, salvo los muebles de los vestíbulos de spawn<br>• comprobador `plaza_check.py`<br>• coherencia<br>• colores de equipo<br>• suite de pruebas.<br>Ver `PlazaDesvelo/README.md`. |
