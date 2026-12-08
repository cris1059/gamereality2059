# El Aliviadero · versión HQ

Arena 5v5 de un punto (192 × 120 m). Base: `../outputs/El_Aliviadero_5v5.blend` y `.rbxlx`, generados por
`reconstruir_aliviadero.py` (fuentes en `../work`).

## Archivos
| Archivo | Qué es |
|---|---|
| `El_Aliviadero_HQ.blend` | Escena final en metros: 289 mallas con texturas PBR, spawns, volumen de captura, cámaras y luces |
| `textures/AL_<Material>_{Color,Normal,Roughness,Metalness}.png` | 14 materiales, 1024 px (el máximo de Roblox), sin costuras. Normal OpenGL (+Y) |
| `textures/tiles.json` | Metros por tesela de cada material |
| `textures/_muestrario.png` | Muestrario: color · normal · rugosidad |
| `roblox/AL_<Sector>.glb` | 8 GLB en studs (1 m = 1/0.28 studs, igual que el `.rbxlx`), Y arriba, norte = −Z |
| `roblox/AL_manifest.json` | Objetos, material de cada uno, texturas, colores neón, luces y reporte |
| `roblox/AL_Colision.rbxmx`, `roblox/AL_ColisionData.luau` | Capa de juego sin equipos ni script, para montarla en un lugar existente (`make_collision_rbxmx.py` y después `make_collision_luau.py`) |
| `../../../../src/server/Maps/ElAliviaderoData.luau` | Los datos del mapa para el juego. Los escribe `make_collision_luau.py` y los lee `Maps/ElAliviadero.Build()` (ver `roblox/LEEME_IMPORTAR.md`) |

## Reglas de la exportación
- Un material por malla: `AL__<Material>__<sector><n>` (sectores OC, PA, GN, CP, SA, SB, PC, CS). Máximo 19 500 triángulos (el mayor tiene 9 370). Total: 198 408.
- Las UV están en metros divididos entre el tamaño de la tesela y anclados al mundo, así que la textura sigue de una pieza a otra.
- Biseles y normales ponderadas ya aplicados (normales propias en el GLB).
- Excepción: `AL_Valvula_*` (material `punto`: disco y placa del punto de captura) no es una tesela. Es una sola imagen sobre el disco de 18.36 m (UV = xy / 18.36 + 0.5) con anillo de pernos, banda de peligro, 24 placas atornilladas con marcas y el rotor torneado.
- `Neon_*` (cian, ámbar, blanco, violeta): `Enum.Material.Neon`, sin texturas.
- Anclas `AL_Ancla_0/X/N` en cada GLB: (0,0,0), (30,0,0) y (0,0,−30) studs.
- **Mallas solo visuales** (CanCollide/CanQuery/CanTouch en false). La colisión la dan las piezas ancladas del `.rbxlx`, ya validadas con las 6 rutas.

## Rótulos
- Blender: Bahnschrift (DIN 1451, el estándar de la señalización vial e industrial alemana) de `C:\Windows\Fonts`, engrosada con `offset = tamaño × 0.012`. Por encima de ~0.015 se cierran los huecos interiores y la A pierde la barra.
- `.rbxlx`: `FontFace` RobotoCondensed Bold, también en el indicador del punto (`arena_server.lua`).
- Los rótulos están a 1 cm de la pared para que su sombra no parezca una letra duplicada.

## Regenerar
`../work` es la fuente de verdad: tiene cambios posteriores (mamparos cerrados, rótulos y fuentes). **No vuelvas a ejecutar `reconstruir_aliviadero.py`**, porque sobrescribiría `../work` con la versión original.
```
cd ../work
python make_arena_place.py ; python arena_plan.py ; ./RasterizePlan.exe arena_planta.svg ../outputs/El_Aliviadero_Plano.png 1.4
blender -b --factory-startup --python make_arena_blend.py
cd ../hq
blender -b --factory-startup --python hq_materials.py -- textures      (≈1 min)
blender -b --factory-startup --python hq_build.py                      (≈10 s)
```

## Fondo (alrededor del mapa)
`fondo_build.py` modela por código el paisaje fuera de los muros: presa en arco al norte (92 m, compuertas, aliviadero
escalonado, torres de toma, central y embalse), planta industrial al este, depuradora al oeste, río canalizado, viaducto y
línea de alta tensión al sur, camino perimetral con farolas, contenedores y cerros redondos hasta 600 m del centro.
```
blender -b --factory-startup --python fondo_build.py                  (≈10 s)
```
Escribe `AL_Fondo.blend` (metros) y `roblox/AL_Fondo.glb` (studs, anclas `AL_Ancla_*_Fondo`, ≈37 000 triángulos,
110 mallas `AL__<Material>__FO<n>` sin texturas). Versión actual: modelo **119195898781041** (v7, 2026-12-07; está en
`ServerStorage.Maps.ElAliviadero.Visual.Fondo`). La presa está a ~240 m del muro norte, con los estribos de la v1.

**Por qué es así (parpadeo):** con calidad gráfica baja o automática, Roblox deja de dibujar una MeshPart cuando la cámara
está lejos del centro de su caja: ~1300–1450 studs en calidad 1 y ~1650 en calidad 2. Además, el LOD abre huecos en las
mallas hechas de parches. Por eso:
- los cerros terminan a 600 m (`EXTENT`);
- el terreno es una sola Roca continua (sin Pasto);
- las teselas son 8 cuñas desde el centro (`sector()`), no cuadros;
- cada malla lleva un triángulo escondido (y = −30 m) que estira su caja hacia el mapa, para que su centro quede a menos
  de 2040 studs de cualquier punto jugable.

Comprobado en Play con calidad 1 y 2 desde los cuatro lados.
Descartadas:
- v1 (95645087445165): presa a ~390 m, casi invisible en la niebla.
- v2 (99588578451427): presa cerca, pero con luces de galería y estribos nuevos que no gustaron.
- v3 a v6 (108029040900654, 70984236036830, 115617508821620, 90707767441656): cerros hasta 850 m, que parpadeaban con
  calidad baja. Las luces `AL__Neon_Rojo__*` parpadean en el cliente
(`client/Weather/Beacons`, `WeatherConfig.tormenta.beacons`); la intro del mapa son tomas cercanas
dentro del mapa (galería, canal, contraplano desde el rival, punto) y al final una toma desde el patio hacia la presa, antes
del giro sobre el jugador (`MapIntroConfig.ElAliviadero`). Para cambiarlo: regenera, sube el GLB
nuevo (o *File > Import 3D*), insértalo en Workspace como `AL_Fondo` y en la Command Bar
`require(game.ServerScriptService.CyberpunkOnlineServer.Maps.ElAliviadero).Build(true)`; después guarda el lugar.
`ElAliviadero.luau` le pone material y color (Roca, Agua, Neon_Rojo además de los del mapa), sin sombras y con LOD
automático. Los cerros llegan a 2143 studs del centro (`ElAliviadero.BackdropExtent`). Las pruebas exigen que
`MatchConfig.SlotSpacing` (7000) sea al menos el doble de esa distancia más 200 studs.

## Studio
Kit listo en `roblox/`: ver `roblox/LEEME_IMPORTAR.md`. Los GLB llevan sus materiales PBR. `MontarAliviadero.luau` se genera desde `MontarAliviadero.template.luau`: alinea con las anclas, aplica materiales y colores de respaldo, y deja el `.rbxlx` como colisión invisible.
