# FROST//ZERO · DESHIELO: rework de prueba (2026-12-12)

FROST//ZERO sigue siendo el mapa predeterminado y no se ha tocado. DESHIELO es un mapa aparte (`FrostDeshielo`), hecho al estilo de DESBORDE:

- **Pozos mortales en las rutas.** Hay 7 por mitad, 14 en total, y todos se pueden rodear a pie:
  - molino del patio;
  - grieta del glaciar;
  - sumidero de la grieta;
  - 4 alrededor de la torre de perforación, que queda como una isla. Se entra por vigas de 0,6 m o por las esquinas.

  Son pozos de hielo con paredes de 0,3 m. El volumen mortal empieza 2 m bajo el borde.
- **Más estructuras, y todos pueden subir.**
  - Plataforma de sondeo de +3 m, con escalera y barandales.
  - Caseta de compresores de +2,6 m, con un escalón de 1,2 m.
- **Atajos de doble salto, solo para el CORREDOR.**
  - Cruzar los pozos.
  - Pasar de la plataforma al techo del HAB.
  - Salir de la grieta.
  - Subir del patio a la meseta.
- **Nadie sale del mapa.** Los límites llegan al techo de juego. Los 9 edificios del borde llevan una tapa invisible: para los cuerpos, no los disparos.

## Flujo (ESTANDARES_MAPAS.md)
1. `planos/deshielo_layout.py` importa `FrostZero/planos/frost_layout.py`, que no se cambia, y le aplica los cambios.
2. `planos/deshielo_check.py` imprime **OK**.
3. `hq/deshielo_hq.py` (Blender 5.2) termina con FLOTANTES 0, zfight 0 y HQ OK, y escribe `hq/roblox/FD_*.glb`.
4. `hq/make_deshielo_data.py` genera `src/server/Maps/FrostDeshieloData.luau`:
   - 1032 sólidos;
   - 14 pozos;
   - 9 tapas.
5. `src/server/Maps/FrostDeshielo.luau` → `Build(true)`. Pasos en `hq/roblox/LEEME_IMPORTAR.md`.

## En el juego
- MapsConfig: «FROST//ZERO · DESHIELO», «ZONE CONTROL · TEST». Va el último en el selector.
- MatchConfig.Maps: va el último.
- Entrenamiento: slot −6, más dos cartas (DESHIELO · DUELO y DESHIELO · CONTROL).
- Usa la intro de FROST//ZERO sin cambios. Las piezas nuevas miden menos de 3 m y quedan por debajo de los planos.
- Pruebas: `src/server/Tests/FrostDeshieloTests.luau`, 6/6. El conjunto completo da 396/396.

## Estado (2026-12-12, place v275)
Los 7 GLB están subidos (ids en `hq/roblox/LEEME_IMPORTAR.md`) y el mapa está montado en `ServerStorage.Maps.FrostDeshielo`:
- 347 mallas, 420 piezas de props y el fondo clonado de FROST//ZERO;
- 1042 colisiones (1032 sólidos, el techo y 9 tapas);
- 14 volúmenes mortales.

QA en Play, sobre una copia en el slot -6:
- **Spawns:** los 10 tienen suelo y despeje.
- **Pozos:** los rayos llegan al fondo en los 14, a -14 o -16 m.
- **Caída:** junto al pozo y sobre la viga no pasa nada. Al entrar, se muere en 0,58 s con `DiedBy = caida`.
- **Barandales y atajo:** los barandales de la plataforma y de la escalera paran los disparos a ambos lados. El techo del HAB queda a 6,2 m.
- **Capturas:** con la luz `tarde_polar`.

Suites: 396/396.

## v2 (2026-12-12, place v278)

- La torre de la consola es una isla redonda: foso de 4 m (r 11,2 a 15,2, fondo a −14 m, 24 volúmenes mortales girados).
  A pie solo se entra por 4 pasarelas mecánicas en las diagonales (tablero a +0,1 m, celosías de 1 m con colisión,
  grupos hidráulicos y andamio hasta el fondo); el CORREDOR, de un doble salto desde cualquier punto del borde.
- Estructuras de doble salto (solo CORREDOR): torre de vigía sur (+3,6 m) y norte (+3,8 m) por mitad, andamios forrados
  de lona; puente grúa sobre la grieta (+3 m sobre las orillas) con barandales.
- Se quitaron las cuatro zanjas de la fractura; la caja de núcleos que tapaba la pasarela noroeste pasó a (−25,2, −3).
- QA: comprobador OK (la isla se alcanza por las pasarelas y sin ellas queda aislada); Blender FLOTANTES 0, ZFIGHT 0;
  Play 396/396 (DESHIELO 6/6); se cruza la pasarela suroeste vivo; en el borde vivo; al foso muere en 0,86 s (caída).
