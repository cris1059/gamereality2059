# Estándares de mapas de REALITY 2059

La referencia es **FROST//ZERO v3** (`assets-source/maps/FrostZero`, 2026-12-08).
Todo mapa nuevo, y toda revisión de uno existente, debe cumplir esto. Solo se cambia si el usuario lo pide.

## 1. Flujo de trabajo: una sola fuente de medidas
| Paso | Archivo (FROST//ZERO) | Qué hace |
|---|---|---|
| Trazado | `planos/frost_layout.py` | Es la fuente única de medidas, en metros (x al este, y al norte, z hacia arriba). Cada elemento tiene rol, colisión y lado (A, B o C).<br>Los contornos orgánicos son polígonos suavizados con Chaikin, con puntos duros donde apoyan rampas, escaleras y puentes. La colisión del terreno se genera aquí mismo. |
| Comprobación | `planos/frost_check.py` | Rejilla de 0,25 m con pasos de hasta 0,6 m. Comprueba:<br>• todo el mapa es alcanzable<br>• las rutas están libres (también por debajo de los puentes)<br>• hay **0 visuales entre spawns**<br>• informa de las visuales de más de 80 m y de más de 120 m.<br>Tiene que terminar en `OK`. |
| HQ en Blender | `hq/frost_hq.py` | `blender -b --factory-startup --python frost_hq.py -- [--render]` genera:<br>• la escena<br>• los renders de revisión<br>• un GLB por sector, en studs (**1 stud = 0,28 m**), con menos de unos 9000 triángulos por malla<br>• desde la v5, `FZ_Props.glb` (una copia de cada prop clonado) y `FZ_props.json` (sus colocaciones)<br>• el `manifest`<br>• `_revision/flotantes.json`: las piezas que no tocan nada (§4.1). Tiene que salir `FLOTANTES 0`. |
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
- **Caídas mortales con sentido (2026-12-11):** un pozo va sobre una ruta y obliga a elegir: rodearlo, un paso estrecho (viga de 0.6 m, pasillo de 2.5–3 m) o el doble salto. Un pozo en un rincón que nadie pisa no aporta.

## 4. Coherencia: reglas permanentes
1. **Nada flota.** Desde FROST//ZERO v5 se **mide**, no se mira:
   - `frost_hq.py` apunta la caja envolvente de cada llamada a un constructor (`@part`: `box`, `cyl`, `tube`, `lathe`...).
   - Las piezas que se tocan (tolerancia 4 cm) se unen, y todo lo que no llega al terreno por una cadena de contactos sale en `_revision/flotantes.json`.
   - Es la idea de `check_geometry` de blender-modeler, adaptada a mallas de sector con miles de piezas (rejilla espacial en lugar de comparar todas con todas).
   - Al estrenarlo encontró en la v4 57 piezas sueltas, de 6 tipos de fallo: asas de cajas, generador y tolva a 6 cm de su cuerpo; la tira de neón del generador a 5 cm; la nieve de las barreras de hielo de B 5 cm por encima del hielo; el rótulo CORE STORE a 9 cm de la fachada; la antena alta de la torre B por encima del mástil; y los pilotos de la torre a 5 cm de la pata.
   - Limitación: compara cajas envolventes, así que puede dar por buena una barra diagonal que no toca. Nunca acusa algo que sí toca.
   - Limitación 2: **un contacto lateral basta**. Un tubo que roza una pared pasa aunque cuelgue a 1 m del suelo o acabe cortado en el aire. Por eso, desde El Aliviadero v9.1, hay una segunda comprobación: cada extremo de un tubo largo debe entrar en otra pieza (otro tubo, un macizo, un muro o el suelo). Tiene que dar `EXTREMOS DE TUBO AL AIRE 0` (`make_arena_blend.py`). La encontró el usuario jugando: líneas de impulsión colgando y colector cortado en los pasos del canal.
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
4. **Nada parpadea (z-fighting, 2026-12-10):**
   - Dos caras en el mismo plano, mirando al mismo lado y de materiales distintos, parpadean en Roblox.
     Ejemplo: la tapa de una caja que coincide con la tapa de su banda de acero (FROST, cajas vistas desde arriba).
   - El build HQ de cada mapa llama a `scripts/blend_zfight.py` (`resolve`) antes de exportar.
     Ese paso separa 4 mm la pieza más pequeña, hacia fuera, y el build se detiene si queda algún par.
   - Los props clonados se agrupan por tipo, porque todos están dibujados en el origen.
   - Lo usan FROST//ZERO (`frost_hq.py`) y El Aliviadero · DESBORDE (`hq_build.py`).
     Pendiente en El Aliviadero y Plaza Desvelo.
5. **Nadie se sale del mapa ni sube por encima del juego (2026-12-11):**
   - Encadenando saltos, ningún jugador debe pisar un muro perimetral ni salir del mapa.
     Lo encontró el usuario con el doble salto: barandas → armarios → cámara de válvulas → compuertas → muro de 12 m, y el muro sur de 6.8 m.
   - Se comprueba con `python scripts/map_reach.py <carpeta work> 4.1`: análisis de alcance sobre la colisión (subir ≤ 3.9 m dentro de 6.2 m; con el doble salto pulsado en la cima, 4.1 m).
   - Los muros perimetrales llevan una **tapa invisible hasta el techo del mapa**, solapada con él. Paran cuerpos, no disparos (`Combat/ShotPassThrough`).
   - **Solo en el borde:** tapar también las cimas interiores resultó demasiado agresivo (usuario, 2026-12-11). Por dentro se puede subir.
   - En DESBORDE las genera `arena_layout.py` (`BLOCKERS`) y llegan como `Data.Blockers`; su prueba comprueba que cada muro del borde tiene tapa y que no hay tapas dentro.
   - Pendiente en los demás mapas si reciben el doble salto.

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
- **Geometría con perfiles (desde FROST//ZERO v5)**, en vez de solo cajas y cilindros. Son funciones de `frost_hq.py` (ideas de blender-modeler):
  - `lathe`: sólido de revolución a partir de un perfil (radio, altura). Se usa en tanques con faldón y cabeza toriesférica, anillos con chaflán, bocas de hombre y chimeneas con juntas y boca hueca.
  - `prism`: extrusión de un perfil 2D, aunque sea cóncavo. Se usa en vigas y pilares en I (`i_profile`), patas achaflanadas (`chamfer_profile`) y chapa grecada (`corrugated`).
  - `molding`: moldura a inglete alrededor de un contorno. Se usa en cornisas con talón y goterón y en zócalos con vierteaguas.
- **Props clonados (desde FROST//ZERO v5)**: lo que se repite (contenedores, cajas) se modela **una vez** con mucho más detalle.
  - Se exporta en `<XX>_Props.glb`, y `Build()` lo clona a cada colocación de `Data.Props`, tiñendo el cuerpo de cada copia.
  - Roblox comparte la malla entre los clones, así el detalle no multiplica la memoria.
  - Presupuesto orientativo: ≤ ~2000 triángulos por prop. Los triángulos sí se dibujan en cada copia; los clones usan LOD automático.
  - No pongas texto extruido (`text_mesh`) en un prop: un rótulo corto son ~4700 triángulos.
  - La copia del prop debe coincidir con su sólido de colisión: la prueba del mapa construido lo comprueba.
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
1. `frost_check.py` en `OK` y `frost_hq.py` con `FLOTANTES 0`.
2. Revisión en Blender con cámaras cercanas: extremos de las paredes, bajo los puentes, esquinas del borde, escaleras, rótulos y tuberías.
   Además, pasa cada GLB por `scripts/review_renders.py`, que da triángulos por malla contra el límite del mapa, bordes abiertos y vistas alrededor del modelo. Usa `--motor workbench` para ver las caras faltantes y `--objeto` para un edificio o prop concreto.
3. Subir los GLB con Open Cloud (`/assets/v1/assets`, tipo Model) e insertarlos.
4. `Build(true)` con **módulos recién copiados**: `execute_luau` en Edit guarda en caché los `require`, y si no se copian, `Build` usa los datos viejos.
5. En Play:
   - todas las suites pasan
   - lanzar rayos contra barandales, vallas y bajantes, en los dos lados
   - los spawns tienen suelo y espacio libre encima.
6. Guardar el place, actualizar `LEEME_IMPORTAR.md` (ids, versión y pruebas) y hacer commit.

## 8. Estado de los mapas (2026-12-10)
| Mapa | Estado | Detalle |
|---|---|---|
| FROST//ZERO v5 | Cumple (es la referencia) | v4: detalle y texturas PBR. v5: perfiles, props clonados y comprobación de flotantes. Ver `FrostZero/hq/roblox/LEEME_IMPORTAR.md`. |
| El Aliviadero v9 | Cumple, con la geometría v5 | v8: barandales con colisión desde el suelo, marcas pegadas a su pared, bomba de B reflejada y equipo B en magenta. v9: `FLOTANTES 0`, perfiles (vigas en I, cornisas y zócalos de las naves, albardillas, silos y bombas torneados) y props clonados (Pila 12, Poste 6, Silo 4). Su flujo es `work/arena_layout.py`, `make_arena_*`, `hq_build.py` y `make_collision_*`. Ver `ElAliviadero/hq/roblox/LEEME_IMPORTAR.md`. |
| PLAZA DESVELO | Cumple (salvo el formato, por decisión) | Es para otro modo de juego, más rápido y frenético. Por eso es más pequeña (96 × 64 m, 3 studs/m, una cota), y su tamaño y escala no se tocan. Todo lo demás cumple:<br>• simetría especular, salvo los muebles de los vestíbulos de spawn<br>• comprobador `plaza_check.py`<br>• coherencia<br>• colores de equipo<br>• suite de pruebas<br>• geometría v5: `FLOTANTES 0`, cornisas con perfil y clones (Balcon 32, Aire 12, AireSoporte 13).<br>Sigue sin texturas PBR hasta que el usuario lo decida. Ver `PlazaDesvelo/README.md`. |

## 9. Pendiente en los demás mapas: geometría v5 (anotado 2026-12-10)
Lo de FROST//ZERO v5 que falta llevar a los otros mapas. Se hace mapa por mapa y solo cuando el usuario lo pida, como con las texturas.
**Hecho (2026-12-10):** El Aliviadero v9 y PLAZA DESVELO. Distrito Nexus se borró del juego. Las piezas comunes ya están en `scripts/`: `mapgeo.py` (perfiles y `FloatCheck`, Python puro) y `blend_floatcheck.py` (flotantes por islas de malla, para constructores que no apuntan cada pieza, como el de Plaza). Sube los GLB grandes de uno en uno: en paralelo Open Cloud devolvió "Unknown Error".

**Para todos:**
1. **Comprobación de flotantes.**
   - Lleva al constructor del mapa el registro de piezas de `frost_hq.py`: `GROUPS`, `@part`, `CUR`/`SEED` y `check_floating()`.
   - Exige `FLOTANTES 0`.
   - Es lo más barato y lo que más fallos encuentra. Hazlo primero.
2. **Perfiles.** Copia `lathe`, `prism`, `molding`, `i_profile`, `chamfer_profile` y `corrugated`, y úsalos donde hoy hay cajas o cilindros lisos:
   - tanques
   - pilares y vigas
   - cornisas y zócalos
   - chapa grecada.
3. **Props clonados.** Busca en el trazado lo que se repite con las mismas medidas y pásalo a `<XX>_Props.glb` más `Data.Props`.
   - Copia `buildProps` de `FrostZero.luau` al `.luau` del mapa.
   - Añade su prueba (datos y mapa construido).
4. Pasa el GLB de props por `scripts/review_renders.py` (triángulos por malla) y mira los renders con las copias colocadas (`props_preview`).

**Por mapa:**
| Mapa | Constructor | Qué hacer |
|---|---|---|
| El Aliviadero v9 | Hecho. | Nada pendiente de geometría v5. Texturas PBR: cuando el usuario lo decida. |
| PLAZA DESVELO | Hecho. `build_plaza.py` llama a `blend_floatcheck` al final; los clones salen en `PD_Clones.glb` y `Data.Clones` (su `Data.Props` ya eran los mostradores de colisión). | Quedan como candidatos `fire_escape` (5) y las jardineras y farolas. Las 324 ventanas no se clonan: cuestan más instancias de las que ahorran. Texturas PBR: cuando el usuario lo decida. |
| Nexus Data Vault | `src/server/Maps/NexusDataVault.luau`: *blockout* del modo Táctico, en desarrollo por otra persona. | Nada mientras sea *blockout*. Cuando pase al arte, se hace con esta tubería desde el principio. |
