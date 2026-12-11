# Trampas de Roblox para assets (lo aprovechable de `roblox-ai-skills`)

Resumen de las trampas medidas en el paquete público `SyphoDev-yt/roblox-ai-skills` (diciembre de 2026),
solo las que aplican a REALITY 2059. No se instaló el paquete: choca con nuestra arquitectura
(Knit, agentes en paralelo) y con la skill `roblox-ui` del proyecto.
Las marcadas con ✅ ya las cumple el proyecto.

## Subir mallas y texturas
- Un `.glb`/`.fbx` se sube como **Model**, nunca como `Mesh`: el error parece de permisos, no de tipo. ✅ (ESTANDARES §7.3)
- **Las texturas se suben como `Image`, nunca como `Decal`.** Un id de Decal en `TextureID` o en un `SurfaceAppearance` se ve gris y no da ningún error; las dos subidas dicen "Approved".
  En la consola aparece como `Asset type does not match requested type`.
- Un `SurfaceAppearance` hijo **anula** `TextureID`: escribir `TextureID` debajo de uno no cambia nada visible.
- Una textura recién subida tarda en pasar moderación: si se ve gris al principio, esperar antes de volver a subirla.

## Mallas
- **20 000 triángulos por MeshPart es el tope duro** (Roblox rechaza la subida). El presupuesto de trabajo es menos de 10 000, porque la mayoría juega en móvil. ✅ `scripts/review_renders.py` marca ambos.
- `CollisionFidelity` es `Precise` por defecto: en mallas grandes es un coste de física que aparece tarde. Usar `Box` o `Hull`, o colisión aparte. ✅ Los mapas usan colisión invisible aparte y `Box`.
- La colisión queda **activada** salvo lo que se declare atravesable (hierba, charcos, calcomanías). Quitarla en bloque deja atravesar edificios sin que ninguna prueba lo note. ✅ (ESTANDARES §4.2)
- **Roblox dibuja una sola cara**: cualquier borde abierto en un sólido es una ventana a través del mundo. Causas típicas: caras traseras borradas, tubos sin tapa, cerramientos más estrechos que el tejado.
  Solo las tarjetas con alfa y las láminas superpuestas pueden quedar abiertas; un terreno abierto, solo si todas sus caras miran hacia arriba.
  ✅ `review_renders.py` cuenta los bordes abiertos y `--motor workbench` los enseña.
- Escala: 1 unidad de Blender = 1 stud al importar, y lo que mira a **−Y** en Blender llega mirando a **−Z** local en Roblox.
  Ellos dimensionan los objetos reales a escala de personaje: R15 = 5,458 studs ≈ 1,65 m, o sea 1 stud ≈ 0,30 m.
  Nosotros usamos 0,28 m para los mapas: es correcto para los mapas, pero un vehículo o un mueble hecho a 0,28 puede verse grande junto al personaje.
- Las medidas se leen del archivo exportado, nunca de los parámetros escritos a mano en el generador.

## Moderación (riesgo de strike en la cuenta)
- Roblox juzga cada malla subida **por separado**, no el conjunto. Una pieza alargada con extremos redondeados (brazo, tubo, tentáculo) puede leerse como obscena por sí sola.
  Si una pieza no es claramente inocente sola, se une al modelo en una sola malla. Ya nos pasó con los cuerpos FBX (ver memoria "Moderated character meshes").
- Nunca pintar **tres o cuatro brazos curvos o en gancho alrededor de un centro** (forma de esvástica). Los patrones hechos con IA (camuflaje, remolinos, emblemas) pueden generarla sin pedirla.
  Revisar los seis lados de cualquier textura nueva y regenerar con "no swirls, no pinwheels".

## Texturas generadas con el MCP de Studio (para cuando texturicemos)
- `generate_texture` **reemplaza en el sitio**: antes, clonar el objetivo a `ServerStorage` como respaldo.
- `generate_material` devuelve un `BaseMaterial` y un nombre de MaterialVariant. **Hay que poner los dos** (`Material` y `MaterialVariant`) o no se ve.
- En el prompt, el encuadre va **primero** y se describe la superficie, nunca un objeto:
  `seamless tiling material swatch, macro surface, flat orthographic, no objects, no scene: <material>`.
  Con "muro de piedra de castillo" salió la foto de un castillo.
- `upload_image` recibe URLs http, no rutas de archivo. `store_image` **no** sube nada: su resultado solo sirve como referencia de estilo para otras herramientas del MCP.
- Juzgar el resultado con una captura a tamaño real, a la distancia del jugador.

## Animación R15 (para los peatones y los giros pendientes)
- Una animación de Roblox **son rotaciones por articulación** (FK). Hornear desde IK deja el giro libre, y las piezas cambian de cara de un fotograma a otro: en un avatar texturizado parece que cambian de color.
- Los ángulos FK hijos **se suman** al del padre: hombro 50° + codo 70° = antebrazo a 120°.
- Inclinar o girar `Torso` arrastra las piernas; el giro va en la parte superior del torso. Para que el pie de apoyo quede plano, contrarrotar el tobillo: tobillo ≈ −(muslo + pierna).
- El tiempo es el de Roblox, no el real: 30 FPS, y una acción de combate dura 0,3 a 0,7 s en cinco poses (reposo, anticipación, contacto, seguimiento, recuperación).
- Revisar las poses sobre un maniquí gris sin ropa.
- Nuestras animaciones de combate son procedurales (`ShooterAnimation`, `ReloadAnimation`): esto aplica solo a animaciones nuevas subidas como asset.
- Capas procedurales en `client/Combat`, en este orden sobre el Animator (PreSimulation): CrouchPose → RunPose → SlidePose → **AirPose** (aterrizaje con IK que deja los pies quietos; mortal del doble salto del CORREDOR, leído de la velocidad, así que lo ven todos sin red) → torso y brazos de ShooterAnimation. Una capa nueva se multiplica sobre `joint.Transform` o hace `Lerp` hacia su pose; nunca escribe C0/C1 (de Motor6D a AnimationConstraint, 18-feb-2027). Matemática pura en `shared/Combat` (RunGait, AirGait) con su suite.
- Signos R15 medidos: `Angles(+x)` en cadera y hombro lleva el miembro **adelante**; rodilla −x la dobla; codo +x lo dobla; Root `Angles(−x)` inclina adelante.

### generate_animation (MCP de Studio)
- Cada generación **publica un asset nuevo** (cuenta del creador): una por vez, y solo las que se van a usar.
- Sirve para gestos en el sitio (celebración: `Clips.Victory` = 121482009738202). **No sirve para mortales**: dos pruebas giraron 95° y 53° en vez de 360° (87846828539846 y 82736829413971, sin usar). Los giros se hacen procedurales (AirPose).
- El clip llega en bucle y con prioridad Action, y suele quedarse quieto al final: medir los fotogramas y cortar en `AnimationConfig.Clips.<n>.length` (ClipPlayer lo para con fundido).

### Animation Graph de locomoción (pendiente: lo construye el usuario)
`AnimationConfig.LocomotionGraph.assetId = ""` → se usa el Animate por defecto. Para activarlo:
1. Studio ⟩ pestaña **Avatar** ⟩ **Graph Editor** ⟩ nuevo grafo sobre un rig R15.
2. **Parameters**: crea exactamente estos (tipo): `Speed`, `ForwardSpeed`, `StrafeSpeed`, `VerticalSpeed` (número, studs/s); `Grounded`, `Sprinting`, `Crouching`, `Sliding`, `Aiming`, `Armed` (booleano).
3. Nodos: un **State Machine** con estados `Locomotion` (Blend1D sobre `Speed`: idle 0, walk 16, run 24), `Fall` (Clip, Play Mode *OnceAndHold*) y `Land` (Clip *OnceAndHold*). Transiciones: Locomotion→Fall `not Grounded` (0,2 s); Fall→Land `Grounded` (0,1 s); Land→Locomotion *Finished / BeforeFinished* (0,2 s). Curva Linear o CubicV2. Salida a **Graph Output ⟩ Pose**.
4. Agachado y deslizamiento ya los posa el código (CrouchPose, SlidePose): no hacen falta en el grafo.
5. Publica el grafo, copia el id a `assetId = "rbxassetid://<id>"` y pulsa Play: el cliente apaga Animate, carga el grafo (prioridad Core) y avisa en consola si falta algún parámetro. Si no carga, vuelve solo al Animate.

## Efectos visuales en multijugador
| Efecto | Quién lo crea |
|---|---|
| Persistente en un personaje (aura, estela) | El servidor, dentro del modelo del personaje |
| Puntual de juego (impacto, explosión) | Cada cliente, a partir de un `FireAllClients(nombre, posición, semilla)` del servidor |
| La acción del propio jugador | Su cliente al instante; ignora el eco del servidor de su propia acción |
| Retroalimentación local (destello del HUD, sacudida) | Solo ese cliente |

- El remoto lleva el nombre del efecto y una posición, **nunca propiedades del efecto**. Los clientes limitan cuántos efectos reproducen.
- Rendimiento:
  - Preferir `:Emit(n)` a `Rate` continuo.
  - `LightInfluence = 0` en lo que brilla, y `LightEmission` antes que `PointLight` (máximo una luz por impacto, unos 0,3 s).
  - Mantener cortas las partículas grandes y suaves, que causan mucho sobredibujado.
- Las `NumberSequence` y `ColorSequence` deben empezar en 0, terminar en 1 y no retroceder.

## Audio
- El campo de duración del catálogo a menudo está mal: un sonido se acepta cuando, en Studio, `IsLoaded` es verdadero y `TimeLength` es mayor que 0.
- Auditoría del 2026-12-10, en Play desde el cliente: los **24** sonidos de `CombatAudioConfig`, `AbilityConfig`, `WeatherConfig` y `ModeHUD` cargan y tienen duración real (de 0,26 a 53,5 s).
  El aviso `rbxassetid://203785492` es el ya conocido de `VALIDACION.md`: no es nuestro.

## Cinemáticas
Ver `CINEMATICAS.md`: actores R15 con animaciones (no `Motor6D.C0`), lente→FOV, montaje y trampas de cámara.
