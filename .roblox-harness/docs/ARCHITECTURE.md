# Arquitectura técnica

```text
             Usuario / PowerShell
                     |
          Harness.ps1 / harness.py
             /       |        \
     index/cache  route      check/metrics
          \       |        /
        contexto local compacto
                     |
       task --execute --ack-billing
                     |
            hermes chat --oneshot
                     |
            Hermes Agent (LLM)
              /          \
    delegación opcional   Roblox_Studio MCP (stdio)
    (plugin externo)           |
                          Roblox Studio
                          /        \
                     Edit/Read     Playtest
```

Todo lo que no sea una consulta `task --execute` funciona localmente sin credenciales de modelos. El MCP oficial es una conexión real a Studio cuando está activa; no es una simulación.

## Archivos

- `Install-Harness.ps1`: copia en el proyecto, no instala nada global.
- `Harness.ps1`: wrapper PowerShell.
- `.hermes.md`: instrucciones persistentes por proyecto.
- `.roblox-harness/harness.py`: herramientas offline y enlace explícito a Hermes.
- `.roblox-harness/config.json`: rutas de modelos, límites de lectura y ciclos de herramientas.
- `.roblox-harness/Setup-StudioMCP.ps1`: registra conexión oficial Studio MCP.
- `.roblox-harness/Setup-Delegation.ps1`: plugin de delegación opcional.
- `.roblox-harness/tests/`: tests unitarios offline.
- `.hermes-roblox/index.json`: índice efímero del proyecto, actualizado incrementalmente.
- `.hermes-roblox/last-check.json`: última auditoría local.
- `.hermes-roblox/performance.csv`: métricas manuales.
- `.hermes-roblox/runs.jsonl`: intentos de tarea con estado; no son facturas.

## Diseño incremental

El índice incluye tamaño, mtime_ns, SHA-256, símbolos de funciones y señales estáticas. Si mtime_ns/tamaño son iguales se reutiliza; `index --force` revalida todo. No detecta cambios que falsifiquen simultáneamente tamaño y marca temporal salvo con `--force`. No lee binarios ni `.rbxl`. El contexto es pequeño por defecto: rutas, nombres de funciones y señales. Las evidencias requieren lectura directa posterior.

## Amenazas y límites

- Un agente con permisos de escritura puede dañar Studio. Respalda, limita herramientas, revisa diffs, selecciona `studio_id` y confirma operaciones destructivas.
- El clasificador heurístico no estima calidad ni costo real de un modelo; los IDs se configuran explícitamente.
- El sistema evita invocar modelos por omisión, pero no puede imponer límites en sesiones de Hermes iniciadas directamente ni saber si Anthropic cobra tokens extras.
- Un informe offline con señales de `Heartbeat` no demuestra degradación de rendimiento.
- No permite probar render real fuera de Roblox Studio, y los tests unitarios son pruebas del harness, no del juego.
