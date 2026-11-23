# Plan de pruebas Roblox Studio — REALITY 2059

## Condiciones iniciales

- Respaldar el `.rbxl/.rbxlx` o crear punto de restauración válido de Roblox Studio antes de modificaciones relevantes.
- `git status --short` revisado, sin sobrescribir cambios de otras personas.
- Studio MCP activo y `hermes mcp test Roblox_Studio` exitoso; `studio_id` correcto verificado.
- Si se usa Script Sync, comprobar el diálogo de resolución; nunca aceptar cambios masivos por accidente.

## Pruebas de conectividad (sin modificar)

1. `hermes mcp list`: debe mostrar `Roblox_Studio` registrado.
2. `hermes mcp test Roblox_Studio`: debe conectar y listar herramientas cuando Studio está abierto.
3. Desde Hermes: `list_roblox_studios`; elegir el ID correcto.
4. `get_studio_state`: comprobar modo Edit; `search_game_tree` con profundidad limitada; `script_search` para un script conocido.
5. `script_read` de 20-40 líneas y reportar nombres; ninguna edición ni guardado.

## Prueba de implementación mínima (con aprobación)

1. Escoger un ModuleScript temporal o respaldado.
2. Editar una línea no destructiva por `multi_edit` o un archivo Script Sync.
3. Comparar el diff con versión anterior.
4. Ejecutar `Harness.ps1 check --lint` (si los linters están instalados).
5. Iniciar Play Solo con `start_stop_play`.
6. Inspeccionar `get_console_output` (Client/Server); corregir solo si hay errores reales.
7. Revertir el cambio temporal si se usó únicamente como prueba; comprobar reversión.

## Rendimiento: protocolo reproducible

Usa el mismo dispositivo, nivel gráfico, resolución, punto de aparición, cuenta, escena y ruta de desplazamiento antes/después. Captura 2-3 minutos de calentamiento y por lo menos tres muestras comparables por escenario. No mezcles FPS del editor con FPS del juego publicado sin indicarlo.

| Escenario | Qué medir | Objetivo |
|---|---|---|
| Lobby al entrar | tiempo de carga, FPS, memoria, picos de frames | determinar cuello de botella inicial |
| Zona densa del mapa | FPS, frame time, uso GPU/CPU, streaming | diferenciar render vs scripts |
| 10 NPC visibles | CPU de scripts, pathfinding, FPS | medir costo por NPC |
| Vehículos en movimiento | física, network, frame time, jitter | evaluar replicación/colisiones |
| Cliente de gama baja | estabilidad FPS, memoria, draw calls | evitar regresiones en móvil |

Herramientas recomendadas: **MicroProfiler**, panel de estadísticas, Developer Console y logs de Studio. La indexación local solo marca señales estáticas; no mide GPU/FPS ni demuestra una causa.

## Registro de métricas reales

Ejemplo (valores sustituidos por mediciones tuyas):

```powershell
.\Harness.ps1 metrics add --scenario "Lobby PC antes" --fps 55 --frame-ms 18.2 --memory-mb 680 --ping-ms 38 --notes "lugar y hardware documentados"
.\Harness.ps1 metrics add --scenario "Lobby PC despues" --fps 60 --frame-ms 16.7 --memory-mb 650 --ping-ms 40 --notes "misma ruta, mismo hardware"
.\Harness.ps1 metrics summary
```

El promedio mostrado es solo descriptivo y no incluye intervalos de confianza ni normalización del dispositivo.

## Criterios de aprobación

- No aparecen nuevos errores en consola durante pruebas equivalentes.
- El gameplay anterior sigue funcionando (lobby, NPC, vehículos, guardado, interacciones).
- Los cambios de scripts fueron inspeccionados y no se editó código no relacionado.
- Las métricas reales no empeoran de forma significativa respecto a una base comparable.
- No se publicó ni se modificaron datos de producción sin autorización explícita.
