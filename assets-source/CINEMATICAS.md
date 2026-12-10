# Cinemáticas en REALITY 2059: lo útil de la skill roblox-cutscene

Resumen de la skill `roblox-cutscene` (SyphoDev-yt/roblox-ai-skills, revisada el 2026-12-10). Solo incluye lo que sirve en este juego. **Léelo antes de tocar las intros de mapa (`client/Intro/MapIntro`, `shared/Config/MapIntroConfig`) o de crear una cinemática nueva.**

Lo que **no** se adopta:
- **Su motor de poses R6 por `Motor6D.C0`.** Nuestros personajes son R15 y Roblox está sustituyendo los Motor6D por `AnimationConstraint` (*Avatar Joint Upgrade*).
- **Su kit de efectos anime.** `roblox-vfx` queda como opción pendiente de decisión.

## 1. Actores
- **R15 siempre**, el mismo rig que el jugador y MorphLab. R6 no tiene codos ni rodillas, así que los gestos salen rígidos, y en pantalla se notaría el cambio de estilo.
- Mueve a los actores con `Animator:LoadAnimation` y pistas de animación. No escribas `C0`/`C1` a mano. Antes de animar, lee las trampas de R15 en `TRAMPAS_ROBLOX.md`.
- **Altura de un R15:** ~5,5 studs a escala 1. Un avatar de jugador puede medir del 90 al 105 % de alto y del 70 al 100 % de ancho. Las manos R15 son bloques sin dedos: no planifiques gestos de dedos.
- **Separación entre actores:** con menos de ~3,3 studs se atraviesan al dar una patada.

## 2. Lente → FOV
`Camera.FieldOfView` es vertical. Para pasar de una lente de focal `f` (mm) a FOV: `2·atan(20.25 / (2·f))`. Para que un objeto de `h` studs llene el encuadre en vertical, la distancia es `d = h / (2·tan(FOV/2))`.

| Lente | FOV | Uso |
|---|---|---|
| 14 mm | 72 | La cámara por defecto de Roblox (70): **aspecto de juego, no de cine** |
| 18 | 59 | Gran establecimiento, contrapicado extremo |
| 24 | 46 | Acción cercana con energía |
| 35 | 32 | Cuerpo entero, la mayoría de los intercambios |
| 50 | 23 | Planos medios, diálogo |
| 85 | 14 | Primeros planos |

El aspecto de cine vive entre FOV 6 y 46. Nuestras intros usan entre 60 y 72, que es aspecto de juego (ver §8).

## 3. Tamaños de plano (R15, ~5,5 studs)
| Plano | Encuadre (studs de alto) | Lente | Distancia | Para qué |
|---|---|---|---|---|
| Gran general | 60 | 18 | ~53 | Lugar, escala; abrir o cerrar una escena |
| General | 15 | 24 | ~18 | Quién está dónde; fija la línea de 180° |
| Entero | 7 | 35 | ~12 | Cuerpo y movimiento completos |
| Medio | 3 | 50 | ~7,5 | Conversación |
| Primer plano | 1,4 | 85 | ~6 | Emoción |

**Primeros planos de ojos y de cara:** encuádralos en el espacio local de la cabeza (`Head.CFrame * offset`). Un offset en coordenadas del mundo acaba en la boca en cuanto la cabeza se inclina.

**Por encima del hombro:** pon la cámara a 5–6 studs detrás y al menos 1,5 sobre el hombro. Más cerca, el pelo llena el cuadro.

## 4. Ángulos y movimientos que sirven aquí
- **Por ángulo:**
  - *Contrapicado* (1–2 studs del suelo, 15–35° hacia arriba): da poder.
  - *Picado*: debilidad.
  - *Holandés* (alabeo de 10–25°): inquietud. Úsalo un momento, no toda una escena.
  - *A través de primer término* (barandas o cajas a 1–2 studs de la lente): se siente que alguien observa.
- **Por movimiento:**
  - *Acercarse o alejarse con la misma mirada*: más intensidad o el después de algo.
  - *Travelling siguiendo*: un desplazamiento.
  - *Órbita*: espectáculo; es la única forma limpia de cruzar la línea de 180°.
  - *Grúa de alto a bajo*: cambio de poder.
  - *Crash zoom* (FOV de 45 a 15 en 0,1–0,25 s): impacto.
- La altura de cámara sigue al poder: abajo en quien manda, arriba en quien pierde.

## 5. Montaje
- **Línea de 180°:** quédate de un lado de la línea entre los sujetos. Crúzala solo con una órbita, un plano frontal neutro o un inserto.
- **30°:** dos planos seguidos del mismo sujeto deben diferir en 30° o en un tamaño de plano completo; si no, parece un salto.
- **Corta en la acción:** el movimiento que empieza en un plano termina en el siguiente.
- **Duración de cada plano:**
  - Acción: 1,0–1,8 s.
  - Establecimiento o pausa: 2–5 s.
  - Menos de ~0,25 s se lee como un fallo, salvo dentro de una ráfaga de 4–10 fragmentos de una misma acción.
- **El sonido va delante de la imagen:** silencio o un golpe unos fotogramas antes del corte.
- **Continuidad (lo que evita que "se teletransporten"):**
  - El sujeto del plano entrante debe aparecer donde estaba el del saliente en pantalla y luego deslizarse a su encuadre (~0,5 s). Usa la misma parte del cuerpo como ancla en los dos lados.
  - Un salto de más de ~0,2 anchos de pantalla entre cortes se nota.
  - Si el cambio de ángulo es grande, usa un barrido (*whip pan*) en la misma dirección a la entrada y a la salida, con el corte dentro del desenfoque. También sirve un fundido a negro, que es lo que ya hace nuestra intro.
- **Ritmo:** alterna planos rápidos y lentos. Pon como máximo unos 3 rápidos seguidos, y cada golpe final con una pausa antes o después. Compón con cuidado los fotogramas de las poses clave; los intermedios pueden quedar sueltos.
- **Composición en la pose clave:** pon al sujeto en un tercio o en el centro exacto; un poco descentrado parece un error. El espacio vacío debe ser intencionado. Prueba de silueta: con los personajes en negro, la acción se sigue entendiendo.

## 6. Reglas de una cinemática dentro del juego
- **Saltable siempre.** Como referencia, en Mass Effect 2 se saltaba el 15 % de las conversaciones; si se salta el 80–90 %, hay que replantearla.
- Se reproduce en el **cliente**, con la cámara en `Scriptable`.
- Antes de empezar, precarga imágenes y sonidos con un tope de tiempo (`ContentProvider:PreloadAsync`, máximo ~6 s). Una imagen superpuesta solo se descarga cuando se muestra: caliéntala en una etiqueta oculta.
- Oculta el personaje propio y desactiva los controles y el `CoreGui`. Al terminar o al saltarla, **restaura** la cámara, los controles, la iluminación y todo lo que hayas movido.
- **Streaming:** pide `RequestStreamAroundAsync` en lo que se filma. La física del cliente solo se simula cerca de su personaje, así que la skill aparca el personaje oculto sobre la cámara.
- Nunca uses `WaitForChild` sin tiempo límite dentro de `play()`: puede bloquear la cinemática para siempre.
- **Línea de tiempo como función pura de `t`:** cámara, actores y gradación se calculan para cualquier instante. Así se previsualiza exacta en Edit (`evaluate(t)` y `screen_capture`), sin ejecutar Play.
- Curvas de interpolación útiles:
  - `in`: acelera hacia un golpe.
  - `out`: asienta.
  - `inout`: por defecto.
  - `pop`: expo out, para zooms y reacciones.
  - `const`: mantiene y salta.
- **Datos en ModuleScript:** el `Source` tiene un tope de 200 000 caracteres. Referencia las poses por nombre y no repitas claves iguales.

## 7. Antes de construir: storyboard
1. **Tabla de planos**, una fila por plano con todas las columnas llenas: `# | tiempo | cámara (tamaño, ángulo, movimiento) | acción (quién mira a quién; qué golpea cada cosa) | efectos | sonido`. Debajo, las reglas que valen en todos los planos, cada una con su motivo.
2. **Comprobación previa:**
   - El rig real: R15, sin dedos.
   - La dirección de las miradas, plano por plano.
   - Qué planos exigen algo que todavía no existe.
   - El plano con más efectos, que es el que hay que medir en móvil.
   - Qué se reutiliza si es una plantilla.
3. El usuario la aprueba y solo entonces se construye.

## 8. Trampas medidas
- **Lados de pantalla:** mirando hacia +Z, el +X del mundo queda a la **izquierda** de la pantalla. Decide los lados con `Camera.CFrame.RightVector`, no a ojo. Pon el gesto importante en la extremidad del lado de la cámara.
- **Luz en la mano:** con brillo 6 quema el brazo a blanco. Usa ~1,6, con alcance 7.
- **Tinte:** un tinte sobre una textura casi blanca conserva la luminancia, así que (120,190,255) sigue viéndose blanco. Usa colores saturados, como (40,120,255).
- **Destellos:** un destello blanco encima de un fotograma de impacto lo lava. Pon el impacto por encima (`ZIndex` mayor).
- **Studio sin foco:** limita la velocidad del playtest, así que las grabaciones y los FPS salen mal (ver `CLAUDE.md`). `screen_capture` no puede alabear la cámara y usa el FOV de la cámara de Edit.
- **`Lighting.Technology`:** no se puede cambiar desde un plugin ni desde MCP.

## 9. Cómo aplica a nuestras intros de mapa
`MapIntro` ya cumple:
- reproducción en el cliente;
- entrada bloqueada;
- restauración al final;
- cortes ocultos con fundido a negro;
- duración de establecimiento (2,5–3 s por plano).

Estado (2026-12-10):
1. **FOV de cine — APLICADO.**
   - Planos con autor (`MapIntroConfig`): 44–48 en FROST//ZERO y El Aliviadero, 52–55 en Plaza Desvelo (calles estrechas: con un teleobjetivo solo se ve pared).
   - Planos procedurales (`MapIntroShots.build`): aéreo 45, barrido 50, órbitas 45, casa 55. La cámara se aleja en proporción `tan(FOV_viejo/2)/tan(FOV_nuevo/2)` para mantener el encuadre.
   - El `reveal` sigue en 60 porque entrega a la cámara de juego.
   - Cada plano se revisó en Studio con capturas; los que entraban en geometría al alejarse se recolocaron.
   - `MapIntroTests` caso 11 exige FOV 40–56. El techo de cámara es 40 en Plaza y la tapa − 8 en los mapas con tapa.
2. **Saltar la intro — NO aplicar** (decisión del usuario): solo el panel de admin puede saltarla.
3. **Continuidad entre planos:** con el fundido a negro no se nota ahora. Si algún día se quita, habría que aplicar §5.
