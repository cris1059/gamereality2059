# Prompts de aceptación listos para pegar en Hermes

## 1. Inventario inicial — lectura solamente

> Conecta con el MCP oficial de Roblox Studio, lista instancias y elige solo REALITY 2059. Confirma su studio_id. Explora ServerScriptService, ReplicatedStorage, StarterPlayer, Workspace a profundidad máxima 2. Devuelve nombres, funciones de cada área y scripts candidatos a optimizar; no edites ni guardes.

## 2. Rendimiento del mapa — diagnóstico

> En la instancia correcta de Roblox Studio, inspecciona de manera selectiva las zonas con lag. No escanees todo Workspace sin límite. Analiza streaming, conteo y densidad de instancias, meshes, luces, transparencias y scripts de carga. Correlaciona señales con herramientas de perfilado si hay mediciones disponibles; de lo contrario, entrega protocolo reproducible y no asegures mejora de FPS. No hagas cambios todavía.

## 3. Luau — localizar error y corregir

> Busca la función relacionada con [SISTEMA], lee solo sus rangos y dependencias, identifica la causa raíz y propone diff mínimo. Si el cambio es pequeño, impleméntalo sin subagentes; valida código y errores de consola con un playtest, si Studio está conectado. Protege cambios locales y no publiques.

## 4. NPC y pathfinding — dos roles solo si hace falta

> Examina NPC: detecta actualizaciones constantes, PathfindingService, físicas, event connections y distancia de activación. Divide en análisis de ruta y comportamiento SOLO si hay dos tareas independientes: performance engineer y Luau engineer. No permitas ediciones simultáneas sobre el mismo script. Presenta plan, modifica mínimo y prueba con un número fijo de NPC.

## 5. Vehículos y replicación

> Revisa la autoridad de red, eventos remotos, validación del servidor, ownership de vehículos y llamadas por frame en el código relevante. Ejecuta pruebas en Client/Server cuando estén disponibles. No introduzcas cambios especulativos sin medir y sin validar el gameplay.

## 6. Revisión de PR/cambios

> Consulta `git diff --stat` y `git diff --check`; lee solo diffs modificados y sus dependencias críticas. Verifica patrones inseguros en RemoteEvents, loops costosos y limpieza de conexiones. No hagas refactorizaciones externas a los archivos afectados. Entrega errores concretos y archivo/línea.

## 7. Prueba completa sin publicar

> Lista instancias Studio, elige la del proyecto, confirma modo Edit. Ejecuta un playtest controlado, recoge errores de consola de Client y Server, mide lo que Studio exponga y detén el playtest. No utilices save_place ni publiques. Indica qué verificaste y qué todavía requiere intervención humana.
