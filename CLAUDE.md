# REALITY 2059 — instrucciones para Claude Code

Juego Roblox (shooter cyberpunk con ciudad de modo libre, lobby, MorphLab, partidas). Idioma de trabajo: español.

## Fuentes de contexto (no las copies aquí; léelas por secciones)
- `CONTEXTO.md` — qué es el juego, arquitectura, fase actual, reglas del proyecto. Busca el encabezado con Grep (`^## `) y lee solo esa sección.
- `.hermes.md` — reglas compartidas con Hermes (seguridad de Studio, calidad Luau, tokens). Aplican igual aquí.
- `assets-source/maps/ESTANDARES_MAPAS.md` — **obligatorio para cualquier mapa** (nuevo o revisión): flujo trazado → comprobación → Blender → datos → Build, diseño, reglas de coherencia (nada flota, barandales con colisión, nada se ve a través) y entrega. Referencia: FROST//ZERO v3.
- `VALIDACION.md` — última validación manual y límites conocidos. `README.md` es largo (45 KB): no lo leas completo.

## Fuente de verdad del código
- Rojo 7.7.1 (`default.project.json`, puerto 34872): `src/shared` → `ReplicatedStorage.CyberpunkOnline`, `src/server` → `ServerScriptService.CyberpunkOnlineServer`, `src/client` → `StarterPlayerScripts.CyberpunkOnlineClient`.
- **Edita los scripts en disco**, nunca con `multi_edit` de Studio MCP (Rojo los sobrescribiría). Usa MCP para leer el DataModel, ejecutar Luau de prueba y playtests.
- `src/server/World/City2059Data.luau` (≈600 KB) es datos generados: no lo leas; se regenera con `scripts/build_city2059_data.py`.
- Antes de editar: `git status --short`. No revertir, forzar ni borrar cambios ajenos.

## Studio MCP (seguridad)
- Primero `list_roblox_studios` y confirma **REALIDAD 2059, placeId 120668074102119**. Si hay otra instancia o duda, pregunta.
- Sin permiso explícito: no `save_place`, no publicar, no `open_cloud_invoke`, no DataStores reales, no `insert_asset`/`generate_*`/`upload_image`, no borrar instancias del lugar. (`.claude/settings.json` exige confirmación para esas herramientas.)
- Todo `execute_luau` en `Edit` debe ser de solo lectura salvo tarea aprobada. Las pruebas que mutan van en Play (Server/Client) y se detienen al terminar.

## Pruebas
- Al pulsar Play en Studio corren 13 suites (`src/server/Tests`). Línea base 2026-11-22: **264/264** (`... tests passed: N/N` en consola). Persistencia en Play = Mock si Studio no tiene acceso a APIs.
- Flujo QA: `start_stop_play(true)` → `get_console_output` → comprobaciones con `execute_luau` (Server/Client) → `start_stop_play(false)`.
- Plan de pruebas Studio (scripts, RemoteEvents, NPC, animación, mapas, rendimiento): `.roblox-harness/docs/REALITY2059_STUDIO_TESTS.md`.
- Cada fase nueva agrega su suite en `src/server/Tests` y la registra en `src/server/init.server.luau`.
- Los FPS medidos con Studio sin foco salen fijos en ~15 (66 ms): no son válidos. Rendimiento real = MicroProfiler con la ventana en primer plano.

## Política de tokens
1. Busca antes de leer: `Grep`/`Glob` en disco, o `script_grep`/`script_search` en Studio. Lee rangos de líneas, no archivos enteros grandes.
2. Para orientarte en una tarea: `.\Harness.ps1 context "tarea"` (índice incremental offline, ≤6000 caracteres).
3. No vuelvas a leer lo que ya está en la conversación; no repitas diagnósticos establecidos.
4. Respuestas breves: qué cambió, validación real ejecutada, riesgos, siguiente paso. Diffs y rutas, no código completo.
5. **Cero subagentes por defecto.** Ver roles abajo.

## Roles (subagentes en `.claude/agents/`)
`roblox-architect`, `luau-dev`, `roblox-perf`, `roblox-debug`, `roblox-qa`. Úsalos solo cuando la tarea sea grande **y** separable (p. ej. QA en Studio mientras se revisa otro sistema), máximo 2 a la vez, nunca dos agentes editando mapa y scripts a la vez. Tareas localizadas: hazlas tú directamente.

## Harness (offline, no llama a modelos)
`.\Harness.ps1 doctor | index | context "..." | route "..." | check | test | metrics add/summary`.
`task ... --execute --ack-billing` lanza Hermes y **puede facturar**: solo con autorización del usuario.
