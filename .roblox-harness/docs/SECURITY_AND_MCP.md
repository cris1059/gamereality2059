# Seguridad, permisos y ahorro de tokens con Roblox Studio MCP

El servidor MCP oficial de Roblox Studio puede **modificar scripts, crear objetos, ejecutar Luau y guardar el lugar**. La conexión no sustituye respaldo ni autorización. Es recomendable crear una versión de respaldo del juego antes de activarlo.

## Exposición mínima de herramientas

Hermes permite reducir las herramientas expuestas por cada servidor MCP. Tras registrar el MCP, ejecuta:

```powershell
hermes mcp configure Roblox_Studio
```

Para inspección de solo lectura, las herramientas útiles son:

- `list_roblox_studios`, `get_studio_state`
- `search_game_tree`, `inspect_instance`
- `script_search`, `script_grep`, `script_read`
- `get_console_output`, `http_get`

En modo de modificación/pruebas, agrega **solo temporalmente** `multi_edit`, `execute_luau`, `start_stop_play`, `screen_capture` y herramientas necesarias para el caso. Reserva `save_place`, `insert_asset`, generadores de contenido y recursos Cloud para tareas expresamente aprobadas. Esta reducción limita riesgos y puede disminuir las descripciones de herramientas incluidas en el contexto de los modelos.

**Nota:** el filtrado depende de que hayas configurado correctamente el MCP en Hermes; el instalador por sí solo no activa una política de solo lectura.

## Presupuesto responsable

- Consulta primero los metadatos de un script, después el rango de líneas adecuado; evita `script_read` del archivo completo sin necesidad.
- Nunca obtengas el árbol completo de Workspace cuando una búsqueda localizada resuelva la tarea.
- Evita duplicar llamadas entre MCP, terminal y Script Sync.
- Usa `multi_edit` para agrupar cambios relacionados y validados, pero no para cambios masivos no revisados.
- Desactiva modelos innecesarios y evita MoA por defecto.
- No permitas delegar cambios sobre el mismo archivo a más de un subagente a la vez.

## Costo y autenticación

La autenticación `hermes auth status anthropic` no demuestra ausencia de cargos con Claude Team. El script bloquea llamadas involuntarias con `--ack-billing`, pero **no controla cobros hechos por Hermes interactivo o proveedores externos**. El usuario debe revisar sus controles oficiales antes de ejecutar cualquier modelo.

## Datos sensibles

No permitas que herramientas de IA lean `.env`, tokens, ficheros de credenciales de la organización ni DataStores reales de producción. El índice local ignora directorios de caché y solo toma `.lua`/`.luau`, pero cualquier modelo con acceso a una terminal puede leer otros archivos si le das permisos amplios. Revisa permisos y rutas de acceso.
