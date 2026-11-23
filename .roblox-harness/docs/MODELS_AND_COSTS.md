# Modelos, rutas, facturación y límites

La cuenta Claude Team del propietario aparece como `claude auth status` autenticada; `hermes auth status anthropic` mostró `anthropic: logged in`. Ninguno de esos comandos, por sí solo, determina si **la ruta elegida por Hermes** está cubierta por los límites Team o requiere créditos independientes.

## Tres capas distintas

1. **Clasificador local**: `.\Harness.ps1 route "tarea"` devuelve `fast/balanced/deep`. No llama modelos.
2. **Selección modelo/proveedor al ejecutar una tarea**: `.\Harness.ps1 models set ...` define exactamente lo que el wrapper pasa a Hermes con `--provider/--model`; rutas vacías heredan la configuración de Hermes.
3. **Delegación nativa Hermes**: plugin `advanced-delegation`, `hermes delegation config`, modo `model_map`; el agente decide si usar subagentes dentro de sus sesiones. No confundir con el punto 1.

## Ejemplo de distribución con un solo proveedor

- FAST: Sonnet en esfuerzo bajo o medio, sin subagentes.
- BALANCED: Sonnet en esfuerzo medio o high, sin subagentes.
- DEEP: Sonnet high para diagnóstico, delegación en hasta dos roles solo si hay independencia real.

El esfuerzo de razonamiento configurado en `hermes model` aplica a Hermes, no se cambia automáticamente con el clasificador local. Configúralo manualmente según el caso.

Con varios proveedores autorizados, asigna IDs reales obtenidos en `hermes model`; no uses un modelo no disponible. Evita MoA por defecto: pedir respuestas a cuatro modelos puede **multiplicar** el uso en vez de ahorrarlo.

## Barreras

- Las operaciones locales no necesitan API.
- `task --execute` sin `--ack-billing` devuelve error; ni siquiera inicia Hermes.
- `task --execute --ack-billing` inicia una sesión real y **puede tener costos**.
- `max_turns` limita iteraciones de herramientas, pero no tokens ni precio.
- El log local no incluye uso real. Para gastos reales revisa controles del proveedor y de la organización.
- Para pruebas con costo cero desde este paquete, ejecuta solo `doctor`, `index`, `context`, `route`, `check`, `models`, `metrics` y `test`.

## Avanzado: evitar gastos inesperados

No actives modelos extra ni API Keys para "repartir" carga sin confirmar precios. Si Anthropic Team bloquea una modalidad, no intentes eludir sus términos mediante tokens de sesión. Puedes utilizar Claude Code autorizado de forma independiente y conectar su MCP oficial desde Studio; usarlo dentro del harness depende de lo que permitan el proveedor y Hermes.
