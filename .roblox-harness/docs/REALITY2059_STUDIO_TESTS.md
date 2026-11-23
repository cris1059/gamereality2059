# REALITY 2059 — Plan de pruebas en Roblox Studio

Instancia esperada: **REALIDAD 2059**, placeId `120668074102119`, universeId `10778111987`.
Sondas Luau en `.roblox-harness/studio-probes/` (pegar en `execute_luau` con el contexto indicado en su cabecera).
Al terminar, Studio debe quedar en modo **Edit** y sin `save_place`.

## Línea base (2026-11-22, Studio 0.748.0.7481526)

| Área | Prueba | Cómo | Resultado base |
|---|---|---|---|
| Conexión | instancia correcta | `list_roblox_studios` | 1 instancia, placeId correcto |
| Sincronía | disco == Studio | comparar `#Source` de 3 módulos con disco | idéntico (Rojo al día) |
| Scripts | inventario | sonda 01 (Edit) | SSS 1+51, RS 0+34, StarterPlayer 1+50 = 137 (= disco) |
| Scripts | 12 suites al dar Play | `start_stop_play(true)` + `get_console_output` | **260/260** (B 8, C.1 4, C.2 4, C.3.1 163, MorphLab 25, avatar 3, lobby 6, libre 3, inventario 6, grupos 7, vida urbana 4, combate 27) |
| Servidor | arranque | sonda 02 (Server) | ServerReady=true en <1 s tras Play, 26 remotes, PersistenceBackend=Mock |
| RemoteEvents | robustez | sonda 04 (Client) + consola | 80 eventos inválidos, 0 errores de servidor, 0 errores en RemoteFunction |
| Mapas | integridad | sonda 01 | PlazaDesvelo 935 partes / 13 spawns; DistritoNexus (Workspace.MapWorkshop) 75 partes / 13 spawns; 0 sin anclar, 0 scripts |
| Armas | integridad | sonda 01 | 28 armas, 0 scripts dentro |
| Rendimiento | muestra cliente | sonda 03 (Client) | 15 FPS / 66,7 ms **con Studio sin foco: no válido**; 1974 MB, 79 669 instancias |
| Lobby | tiempo de carga | consola | "Lobby listo en 1.0 s"; picos de arranque 807/455/397 ms (TRAZA) |

## Sesión 2 (2026-11-22): playtests de flujo completo

| Área | Prueba | Resultado |
|---|---|---|
| Lobby | 3 arranques | listo en 1,0 s (×2) y 2,5 s; volver desde MODO LIBRE: 0,02 s |
| NPC | sonda 05 dentro de MODO LIBRE (entrada por clics reales) | 19/21 peatones en movimiento, 14/18 autos, 18/18 aeroautos; jugador R15 en estado Running |
| Rendimiento | sonda 03 en MODO LIBRE, ventana con foco | 60 FPS, 16,7 ms medio, p95 17,9 ms, máx. 18,5 ms; 2584 MB; 85 899 instancias |
| Combate | sonda 07 en entrenamiento (DistritoNexus) | 5 disparos → munición 30→25, maniquí 100→0; 5 maniquíes, armería con 28 armas |
| Consola | flujo lobby → libre → lobby → entrenamiento | 260/260 y 0 errores de script |

### Picos de 400–800 ms al entrar (causa medida)
- MicroProfiler (sondas 06a y 06b): cuadro de 578–717 ms ocupado al 100 % por `Replicator ProcessPackets > processPacket` (replicación inicial). Sin scopes de Luau.
- `Workspace.City2059` es `Persistent` e incluye **11 692 partes de colisión invisibles** (de 11 722) que se envían completas al entrar.
- Experimento A/B en Play (11 692 colisiones, sin código del juego). Control: 20 ms de máximo y 0 ms en cuadros lentos.
  - A, `Persistent`: 11 692 partes recibidas, máximo 218 ms, 638 ms en cuadros lentos.
  - B, `Default` (con streaming): 0 partes recibidas en el lobby, máximo 182 ms, 327 ms. Ese resto es costo del servidor, que en Play Solo comparte proceso con el cliente.
  - Diferencia atribuible al cliente: ≈311 ms y ~11 700 instancias menos.
- `CityPreload.collect()` descartado como causa: 15–25 ms.
- Los picos de las transiciones a mitad de partida son de 41–65 ms.

### Sesión 3 (2026-11-22): cambios aplicados y verificados

**1. Colisiones por streaming** (`FreeRoamConfig.StreamCollisions = true`, `CityWorldService`, `FreeRoamController`, prueba nueva en `FreeRoamTests`, que pasa a 4/4).
- En Play, el servidor mueve `City2059/Colisiones` a `Workspace.City2059Colisiones`, un `Model` con streaming `Default`. Un `Model` `Default` anidado dentro de uno `Persistent` se sigue enviando completo (prueba: 200/200).
- Lobby: el cliente recibe **0 de 11 692** colisiones. Workspace del cliente pasa de 15 115 a 3424 instancias y el total de 79 669 a 70 370.
- MODO LIBRE: las colisiones llegan por streaming, con un único cuadro lento de 45 ms. El personaje no cae. La cámara choca con paredes a 10–94 studs.
- NPC: 19/21 peatones, 10/18 autos, 18/18 aeroautos. Rendimiento: 60 FPS, p95 18,0 ms.
- Combate: DistritoNexus y PlazaDesvelo, munición 30→25 y maniquí 100→0.
- **El pico de unos 750 ms al entrar NO cambia.** La replicación no depende de las colisiones, de los 203 MeshParts (23 ms) ni de `City2059Streets` (19 ms). Es un costo fijo de la entrada del cliente en Studio.
- Para volver atrás: `StreamCollisions = false`.

**2. Interfaz móvil del lobby** (`HubUI:Show`).
- El mínimo de `UIScale` pasa de 0,6 a 0,4. En teléfonos (alto < 500 px), el hub respeta la barra de Roblox.
- iPhone 17 Pro (750×381, escala 0,449) e iPhone 7 (666×374, escala 0,439): 0 elementos fuera y 0 textos cortados. El título ya no queda bajo los botones de Roblox. NEO-EDEN ya no se corta y "MODO LIBRE · SOLO" ya no tapa la tarjeta MULTIJUGADOR.
- Escritorio (1553×753) sin cambios: escala 1,046 e `IgnoreGuiInset = true`.
- Sigue pendiente: las pestañas miden menos de 44 px de alto en táctil (decisión de diseño).

**3. Hermes:** 17 herramientas peligrosas o con costo excluidas en `config.yaml` (respaldo `config.yaml.backup-20261122-175648`). `hermes tools list` lo confirma.

**Límite de la herramienta:** en Play, `screen_capture` no captura el mundo 3D, solo la interfaz. Comprobado con A/B: con el comportamiento original sale igual. La revisión visual de los NPC sigue siendo manual.

### Sesión 4 (2026-11-22): input lag
Pulsaciones simuladas, con el medidor propio y la traza `[TRAZA]` de `InputTrace`. Sonda 09 para la entrada a MODO LIBRE.

| Acción | Respuesta |
|---|---|
| MODO LIBRE: WASD → empieza a moverse | 14–18 ms (1 cuadro), 8/8 pulsaciones |
| Soltar → se detiene | 15–33 ms |
| Salto | 16 ms; sprint: velocidad 16 → 28 en el mismo cuadro |
| Entrenamiento con VK-7: WASD | 15–18 ms; agacharse 17–33 ms |
| Disparo | fogonazo, animación, sonido y munición predicha en el mismo cuadro; confirmación del servidor 64–67 ms |
| Trazador | 0 `RETRASO`, 0 `ATASCADO`, 0 `RÁFAGA` |

- El input lag que queda está en los **cuadros lentos de carga**: entrada al juego (~750 ms, con la ventana sin foco hasta 1–2 s) y entrada a MODO LIBRE.
- **`StreamCollisions` desactivado:** entrar a MODO LIBRE con la opción activa dio 1–7 cuadros lentos (peor 158–304 ms) frente a 1 cuadro de 58–68 ms sin ella.
- Sin medir: hardware real (teclado, pantalla, cliente de Roblox fuera de Studio), móviles y ping real.

### rbxassetid://203785492
No lo referencia el proyecto. Sin coincidencias en:
- el código de `src`;
- el DataModel completo del servidor (25 604 instancias: propiedades de contenido y atributos);
- el cliente (22 242 instancias: Players, Workspace, ReplicatedStorage, CoreGui y PluginGuiService, incluidos IDs numéricos, `HumanoidDescription` y accesorios);
- los emotes del avatar real del jugador;
- los plugins de Studio en disco.

Aparece en los primeros 0,1 s del cliente. Origen externo (CoreScripts de Roblox o un plugin) e inofensivo.

Avisos conocidos (no son fallos nuevos): `rbxassetid://203785492` tipo incorrecto (ver VALIDACION.md); `StudioAccessToApisNotAllowed` → Mock.

## Procedimiento automatizable (Claude Code / Hermes con MCP)

1. `list_roblox_studios` → confirmar placeId. `get_studio_state` → modo Edit.
2. Sonda 01 (Edit, solo lectura).
3. `start_stop_play(true)`; sonda 02 (Server); `get_console_output` → buscar `tests passed: N/N` y `warn`/`error`.
4. Sonda 03 y 04 (Client); `get_console_output` otra vez.
5. `start_stop_play(false)`; `get_studio_state` → Edit.
6. En disco: `.\Harness.ps1 check`.

Criterio de aprobación: 260/260 (o más si se añadieron suites), ningún error nuevo en consola, 0 errores de servidor en la sonda 04, mapas con 0 partes sin anclar.

## Requieren intervención manual

| Área | Por qué | Paso |
|---|---|---|
| NPC de la ciudad (peatones/tráfico) | Automatizable: `user_mouse_input` sobre `HubUI.Content.play.MultiplayerLanding.FreeRoam` y luego `HubUI.Action.Primary`; después la sonda 05. Pendiente manual: mirar que no se atasquen | Sonda 05 solo con `CityLife` presente (aborta si no está) |
| Animaciones (sensación) | La sonda solo confirma pistas activas | Caminar, correr, agacharse, deslizar, recargar y disparar con VK-7 y Pm-8 en primera persona |
| Combate entre clientes | Necesita 2+ clientes | Studio → Test → Clients and Servers (2 jugadores), partida privada en DistritoNexus/PlazaDesvelo: disparo, daño, muerte, reaparición |
| Rendimiento real | Studio sin foco limita FPS | Ventana en primer plano, F3, misma ruta 5 min; MicroProfiler (Ctrl+F6). Registrar con `.\Harness.ps1 metrics add` |
| Móvil | Device Simulator / dispositivo real | Skill `rbx-device-simulator-lua` + prueba en teléfono |
| DataStores reales | Desactivado en Studio (Mock) | Solo con autorización: Game Settings → Security → Enable Studio Access to API Services |
| Audio | Calidad subjetiva | Escucha humana |
