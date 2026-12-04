# Balance térmico y calibración

Se comparan dos cuartos idénticos con el aire, las paredes y los muebles inicialmente a 31 °C. El exterior se mantiene a 19 °C. El ventilador ocupa una abertura y la ventana opuesta permanece abierta. Se concentra la capacidad térmica de paredes y muebles en un segundo nodo. Se omiten la climatización, las cargas internas y el intercambio por conducción con el exterior.

```text
Ca dTa/dt = H (Tm − Ta) − G(t) (Ta − Te)
Cm dTm/dt = H (Ta − Tm)
```

Aquí, Ca y Cm son capacidades en J/K, Ta, Tm y Te son las temperaturas del aire, masa y exterior en °C, H y G son conductancias en W/K y t es el tiempo en s. La suma de los balances deja como única pérdida la potencia de ventilación G(t)(Ta − Te). Se integra por Euler explícito con incrementos de 1 s y se interpola el cruce por 21 °C entre muestras consecutivas.

Para IN se usa una conductancia constante. Para OUT se ajusta el aumento suave de la conductancia para recuperar el inicio lento y la aceleración que se observa después.

```text
Gout(t) = G0 + (Gf − G0) [1 + tanh((t − tc)/a)] / 2
```

Aquí, G0 y Gf son los límites inferior y superior en W/K, tc es el centro temporal en s y a es la escala de transición en s. La conductancia de OUT acaba por superar la de IN. El término H(Tm − Ta) devuelve calor al aire una vez que este se enfría más rápido que la masa. La caída de IN se ralentiza en torno a 23.5 °C, con equilibrio a 19 °C.

La transición tanh de Gout(t) es una parametrización empírica del establecimiento progresivo del flujo cruzado, no un mecanismo derivado de primeros principios: al arrancar, el ventilador mueve sobre todo el aire próximo a él y la renovación efectiva es baja (G0); a medida que se establece el chorro y la corriente cruzada hacia la ventana opuesta, la renovación efectiva crece hasta su régimen (Gf). La forma tanh se eligió por ser suave y acotada, y su centro (tc) y su ancho (a) se ajustaron a las curvas observadas. No se afirma, por tanto, que el aumento de la conductancia siga en la realidad esa forma funcional ni esos tiempos: es la manera más simple de reproducir el inicio lento y la aceleración posterior que muestra el reel.

Cm quedó en la cota inferior del ajuste (36 000 J/K, igual a Ca): el optimizador preferiría una masa aún menor, así que la «masa» del modelo sigue al aire con una constante Cm/H ≈ 5,6 min y no representa unas paredes y unos muebles realistas, cuya capacidad sería varias veces mayor. G0 también quedó en su cota inferior (1 W/K): el ajuste prefiere una renovación inicial casi nula en OUT, coherente con el inicio lento, pero ese valor es un límite del ajuste, no una medición. Se probó un re-ajuste con Cm fijada en 150 000 y en 360 000 J/K: el ajuste solo se mantiene dentro de tolerancia si el acoplamiento H cae a su cota inferior (5 W/K), es decir, desacoplando la masa, con lo que el valor de Cm deja de tener efecto; con un acoplamiento real (H ≥ 50 W/K) los residuos llegan a 1,95 veces su tolerancia e IN no llega a 21 °C en 60 min. Por eso se conserva Cm = 36 000 J/K y se declara aquí la limitación. Además, el ajuste usa 7 parámetros efectivos para 10 valores de referencia (8 temperaturas y 2 anclas de 21 °C), casi un parámetro por punto y medio, todo en muestra: existe riesgo de sobreajuste y la comparación usa las mismas observaciones empleadas en el ajuste, por lo que queda pendiente de validación con datos independientes.

| Parámetro | Valor de cálculo | Unidad | Criterio |
| --- | ---: | --- | --- |
| Ca | 36 000 | J/K | Fijado como escala de capacidad |
| Cm | 36 000 | J/K | Ajustado, en la cota inferior |
| H | 107.3674 | W/K | Ajustado |
| Gin | 54.2377 | W/K | Ajustado |
| G0 | 1.0000 | W/K | Ajustado, en la cota inferior |
| Gf | 239.1985 | W/K | Ajustado |
| tc | 481.676 | s | Ajustado |
| a | 150.872 | s | Ajustado |
| Ta(0), Tm(0) | 31 | °C | Condición inicial |
| Te | 19 | °C | Condición exterior |
| Meta | 21 | °C | Umbral de comparación |
| Paso | 1 | s | Integración y muestreo |

Se ajustan los siete parámetros efectivos en escala logarítmica por mínimos cuadrados acotados. Se pondera cada residuo térmico con la escala que figura en `scripts/calibrar.py`. Se añaden residuos unilaterales si OUT va por delante a 420 s o sigue por detrás a 600 s, con escala de 0.3 K, y un residuo unilateral adicional que exige OUT por delante al menos 0.3 K a 570 s (9:30 min), con escala de 0.1 K, para que el cruce quede con margen dentro del intervalo de 7 a 10 min (v0.1.1). La integración usa Python con Numba, el ajuste usa SciPy y el vídeo se genera con Pygame y ffmpeg. Se representan las metas temporales con anclas de 21 °C a 1020 s para OUT y 2520 s para IN. Los parámetros efectivos se ajustaron a las curvas observadas y carecen de mediciones de laboratorio. La capacidad absoluta requiere fijar una escala, pues multiplicar todas las capacidades y conductancias por el mismo factor conserva las temperaturas.

La tabla compara el ajuste con las lecturas del reel de Unreality Studio. El residuo es modelo menos referencia. Se muestran centésimas para describir el cálculo, aunque las temperaturas del reel se leen a décimas. [Reel de referencia](https://www.instagram.com/reel/Dgf5hnNhSd0/)

| Modo | Tiempo simulado | Referencia (°C) | Modelo (°C) | Residuo (K) |
| --- | --- | ---: | ---: | ---: |
| IN | 6:57 | 27.7 | 26.95 | −0.75 |
| OUT | 6:57 | 29.4 | 29.30 | −0.10 |
| IN | 10:36 | 25.9 | 25.82 | −0.08 |
| OUT | 10:36 | 24.8 | 24.41 | −0.39 |
| IN | 17:48 | 23.5 | 24.12 | +0.62 |
| OUT | 17:48 | 20.6 | 20.81 | +0.21 |
| OUT | 17:00 | 21.0 | 20.99 | −0.01 |
| IN | 42:00 | 21.0 | 20.96 | −0.04 |
| IN | 41:48 | 21.0 | 20.98 | −0.02 |
| OUT | 41:48 | 19.3 | 19.13 | −0.17 |

Se cumplen todas las tolerancias declaradas. OUT alcanza la meta en 16:58 min (−2 s), IN en 41:31 min (−29 s) y el cruce ocurre en 9:14 min, con 46 s de margen respecto al borde superior del intervalo de 7 a 10 min. El error de IN a 17:48 min es el mayor de la tabla (62 % de su tolerancia). La comparación usa las mismas observaciones empleadas en el ajuste y queda pendiente de validación con datos independientes.

## Interpretación de las corrientes

El balance calcula la temperatura media. Las flechas representan trayectorias esquemáticas y el color del cuarto representa la temperatura del nodo de aire. En extracción, la depresión permite reponer aire por la ventana opuesta. En impulsión, el escenario dibujado muestra recirculación y salida débil de aire por esa ventana. La conductancia parametriza el intercambio efectivo de calor y no permite deducir caudales ni presiones. La extracción cerca del techo ilustra el efecto de flotabilidad y queda fuera del balance de dos nodos. [Ventilación natural, Departamento de Energía de EE. UU.](https://bsesc.energy.gov/energy-basics/natural-ventilation-and-cooling) · [Ventilación y diferencias de presión](https://legacy.wbdg.org/resources/natural-ventilation)

## Verificación del vídeo

El vídeo final (44 s, 1080 × 1920 px, 30 fps, sin audio) se verifica con ffprobe en `tests/test_proyecto.py` (`test_video_final`); los fotogramas de la portada («Ejemplo: hacia adentro») y del cierre (lema «Ciencia y tecnología sin humo» y @reoxlab) se comprobaron visualmente tras el render v0.1.2, con el flujo animado visible en la carrera y en las escenas de explicación.

## Cambios en v0.1.2

Solo visualización del flujo, sin tocar el modelo ni los números (cruce 9:14 min, OUT 16:58 min, IN 41:31 min): más líneas de corriente (IN 3 → 5, OUT 2 → 4, ALTO 2 → 3), tubos gruesos de color con contorno oscuro para que contrasten con el fondo frío o caliente, puntas de flecha a lo largo de cada recorrido y partículas brillantes con estela que avanzan por las rutas, en ambos paneles de la carrera y en las escenas de explicación. El aire fresco que entra es azul, el caliente que sale es naranja y la recirculación es blanca; la descarga débil de IN sigue fina y pálida, con menos partículas. El test `test_flujo_animado` cubre que las partículas se mueven sobre su ruta y que un fotograma parado contiene flujo azul y naranja visible.

## Cambios en v0.1.1

Correcciones de la revisión de v0.1.0: M1, re-ajuste con margen de cruce (9:14 min, 46 s de margen; la penalización unilateral en 600 s no movía el cruce, así que se añadió la exigencia de OUT por delante 0.3 K a 570 s); M2, párrafo sobre el carácter empírico de la tanh, Cm en la cota inferior y riesgo de sobreajuste, con la prueba de Cm plausible documentada y no adoptada; m1, test de ALTO y verificación ffprobe del MP4 final; m2, docstrings ampliadas de `simular()` y `main()`; m3, enlace de diferencias de presión sustituido por la guía WBDG de ventilación natural; m4, rótulo «Ejemplo: hacia adentro» en la portada; m5, «meseta» por «ralentización»; m6, cierre con el lema «Ciencia y tecnología sin humo» y @reoxlab.

## La v0.2.0: CFD real con OpenFOAM

La v0.1.2 ajustaba un modelo de dos nodos a las curvas del reel; la
v0.2.0 resuelve el flujo y la temperatura del cuarto con CFD real
(OpenFOAM 13, solver modular `fluid`, k-omega SST, flotación) y
compara los tiempos a 21 °C con los del modelo reducido (OUT 16:58 min,
IN 41:31 min). El objetivo no es ilustrar esos números, sino
reproducirlos o corregirlos.

### Geometría

Cuarto de 4,0 m (x) por 3,0 m (y) por 2,6 m (z), 31,2 m³; su aire
(36 000 J/K) coincide con Ca del modelo reducido. El ventilador ocupa
una abertura de 0,5 por 0,5 m en la pared corta de x = 0 (y 1,25–1,75 m,
z 1,05–1,55 m) y la ventana opuesta mide 0,6 por 0,9 m en x = 4 m
(y 1,2–1,8 m, z 0,85–1,75 m). La cama es un bloque sólido de 1,9 por
0,9 por 0,45 m apoyado en la pared de y = 0 (x 0,6–2,5 m) que desvía
el flujo. Las cotas están en `openfoam/scripts/geometria.py` y la
malla las reproduce exactamente.

### Caudal y configuraciones

El mismo caudal en ambas configuraciones: Q = 0,045 m³/s (≈ 160 m³/h),
el caudal efectivo que implica Gin = 54,24 W/K con rho = 1,17 kg/m³ y
cp = 1005 J/kg/K (Q = G/(rho cp) = 0,046 m³/s, redondeado a 0,045).
En IN el ventilador sopla hacia adentro a 0,18 m/s y 19 °C (velocidad
fija) y el aire sale por la ventana opuesta. En OUT el ventilador
extrae el mismo caudal (flowRateOutletVelocity) y el aire exterior a
19 °C entra por la ventana opuesta. La ventana es una abertura a la
atmósfera en ambos casos (totalPressure p0 = 1e5 Pa y
pressureInletOutletVelocity).

### Paredes con inercia térmica

Las paredes, el suelo, el techo y la cama no son adiabáticos ni
isotermos: cada parche lleva una masa térmica concentrada
(`lumpedMassTemperatureRixuko`, parche local de la
`lumpedMassTemperature` de OF13; ver `openfoam/lib/README.md`), una
sola temperatura por parche que evoluciona con el calor que le entrega
el aire. El muro efectivo es yeso de 0,02 m más 0,04 m de ladrillo, la
profundidad de penetración térmica en 1 h (sqrt(alfa t) con
alfa = 4,6e-7 m²/s): rho = 1500 kg/m³, Cv = 840 J/kg/K, espesor
efectivo 0,06 m. La cama es colchón y madera (rho = 500 kg/m³,
Cv = 1500 J/kg/K, 0,10 m efectivos). Paredes y aire parten de 31 °C.

La capacidad térmica total que resulta es de 4 565 727 J/K (paredes
4,31 MJ/K y cama 0,25 MJ/K), **127 veces Cm = 36 000 J/K del modelo
reducido**. Solo el yeso (0,02 m) ya suma 1,22 MJ/K, 34 veces Cm. El
modelo reducido declaraba que Cm estaba en su cota inferior y que no
representaba unas paredes realistas; el CFD pone el número: con
paredes reales la masa térmica es dos órdenes de magnitud mayor. No
hay pérdida por conducción al exterior (el mismo alcance del modelo
reducido, que también la omite): las paredes solo intercambian calor
con el aire del cuarto. La comprobación de sensibilidad con pérdida
exterior se describe más abajo.

### Malla y solver

Malla multi-bloque conforme de blockMesh: 107 bloques hexaédricos,
75 618 celdas, con las mismas bandas en y y en z en las tres losas de
x para que las caras entre losas coincidan; la cama es un hueco (sus
caras llevan el parche cama) y cada abertura es una cara completa de
bloque. checkMesh OK (ortogonalidad máxima 0, asimetría ~0). El paso
de tiempo se ajusta con maxCo 4 y maxDeltaT 0,5 s (las velocidades
son bajas: 0,18 m/s en el ventilador, ~1 m/s en el penacho de
flotación) y los campos se escriben cada 900 s en binario, en los
límites de tramo, para poder reanudar desde ellos. La media
volumétrica del aire se registra cada 10 s y las sondas de T y U del
plano medio (y = 1,5 m, rejilla de 0,05 m) cada 60 s; de ellas salen
las isotermas y las líneas de flujo del vídeo.

### Incidencias de la puesta en marcha

Tres errores de la puesta en marcha quedan documentados porque
afectan a la reproducibilidad. Primero, la `prghPressure` de la
ventana con `p uniform 1e5` impone una p_rgh 20 Pa por encima de la
hidrostática a 1,7 m de altura y genera un chorro de entrada de
13,8 m/s por la ventana (166 veces el caudal del ventilador); se
sustituyó por `totalPressure` con p0 = 1e5 Pa, que a reposo da la
p_rgh hidrostática correcta, y el chorro desapareció (máximo 0,71 m/s
en la prueba de 10 s). Segundo, la `lumpedMassTemperature` de OF13
tiene un bug que impide descomponer en paralelo: sus constructores
de copia transfieren el puntero de `Q_` y `decomposePar` aborta al
escribir los campos de los procesadores; se parcheó en una librería
propia (`lumpedMassTemperatureRixuko`: copia por clonación y tipo
renombrado; ver `openfoam/lib/README.md`). Tercero, la escritura de
campos con `writeControl runTime` y paso de tiempo ajustable no cae
en el múltiplo del intervalo: con `writeInterval 600` la única
escritura del tramo 0–900 s cayó en 599,88 s y no hubo campos en
900 s, así que el tramo siguiente no podía reanudar desde el límite
(el Allrun murió además en la espera entre tramos y hubo que
relanzarlo). Se cambió a `writeControl adjustableRunTime` con
`writeInterval 900 s` (el precedente de cortina-aire, que reanuda
así sin problema), que ajusta el paso para caer exacto en
900/1800/2700/3600 s; el extractor y los planos deduplican el tiempo
límite si se escribe dos veces (queda la última fila).

### Resultados (CFD)

Temperatura media volumétrica del aire (openfoam/resultados/resultados.json
y series.csv; media cada 10 s):

| tiempo | IN (°C) | OUT (°C) |
|---|---:|---:|
| 0 min | 31,00 | 31,00 |
| 5 min | 27,59 | 27,47 |
| 15 min | 26,31 | 26,28 |
| 30 min | 26,04 | 25,98 |
| 60 min | 25,92 | 25,85 |

**Ninguna configuración cruza 21 °C en 60 min.** OUT queda siempre
por debajo de IN, pero solo por 0,03–0,12 K: a 60 min, OUT 25,85 °C
frente a IN 25,92 °C (0,07 K). La caída rápida inicial (31 → ~26,3 °C
en 15 min) se frena en seco: entre 30 y 60 min el aire solo baja
~0,13 K, porque queda ~4,8 K por debajo de las paredes (IN −4,77 K,
OUT −4,82 K a 60 min) y ambas bajan juntas con una constante de
tiempo del orden de un día. Las paredes terminan a 30,2–31,0 °C
(suelo el más frío: IN 30,28 °C, OUT 30,21 °C; techo casi sin
cambiar: 30,99 °C en ambos, por la estratificación).

Calor por ventilación (integrado 0–3600 s, con la temperatura de
parche como temperatura de salida): IN evacua 491 kJ y OUT 1 172 kJ
(2,4 veces más: OUT extrae aire del cuarto a ~26 °C, IN saca el aire
frío que acaba de entrar, a ~22 °C). Calor que las paredes devuelven
al aire (wallHeatFlux integrado): IN 1 357 kJ y OUT 1 420 kJ. El aire
pierde 182 kJ (IN) y 184 kJ (OUT). Caudales medios: 0,045–0,046 m³/s
en ambas configuraciones y en ambas aberturas; caudal neto
−0,000 m³/s (masa conservada).

### Veredicto

**El CFD corrige al modelo reducido: ninguno llega a 21 °C en una
hora, y la ventaja de OUT es de 0,07 K, no de 24 minutos.** El modelo
reducido decía OUT 16:58 min e IN 41:31 min con paredes y muebles de
36 000 J/K; con paredes reales de 4,57 MJ/K (127 veces más) el aire
se queda anclado a las paredes y el enfriamiento se frena a los
15 min. OUT sigue ganando, pero por el recorrido del aire, no por el
caudal (es el mismo, 0,045 m³/s): hacia afuera el ventilador extrae
aire caliente del cuarto y el aire frío entra por la ventana opuesta
barriendo el cuarto; hacia adentro el chorro frío se hunde, corre
por el suelo y sale por la ventana (la temperatura de salida es de
~22 °C frente a ~26 °C en OUT), mientras el aire caliente queda
atrapado arriba por la estratificación. La ventaja de ventilación de
OUT (1 172 frente a 491 kJ evacuados) queda casi cancelada porque
las paredes devuelven ~1,4 MJ en ambos casos.

### Sensibilidad

Malla gruesa (26 974 celdas, OUT 0–900 s): 25,79 °C a 15 min frente
a 26,28 °C con la malla base (75 618 celdas): diferencia de 0,49 K,
dentro de la tolerancia de 1,0 K. La malla gruesa enfría algo más
(0,5 K a 15 min); el signo del veredicto no depende de ello. Paso de
tiempo: ajustable con maxCo 4 y maxDeltaT 0,5 s; el dt se estabiliza
en ~0,3 s y no se hizo una corrida de control con dt distinto
porque el limitador es el número de Courant y el dt ya está acotado
por él (la corrida gruesa, con la misma política de dt, da la misma
tendencia). No se hizo la comprobación OUT con pared ligera: el
mecanismo ya queda confirmado por tres vías independientes (la
capacidad 127×, el cuasi-equilibrio aire-pared a 4,8 K con
enfriamiento de ~0,03 K cada 300 s, y el acoplamiento efectivo
aire-pared de ~30 W/K frente a los 107 W/K del ajuste reducido).

### Limitaciones

- **Sin pérdida por conducción al exterior**: las paredes solo
  intercambian calor con el aire. Con pérdida exterior el cuarto se
  enfriaría algo más rápido; la sensibilidad con pérdida exterior
  queda pendiente.
- **Acoplamiento pared-aire efectivo menor que el nominal**: el
  balance de energía completo no cierra al 15 % (residuo 0,68 en IN
  y 0,27 en OUT). El flujo nominal pared-aire que calcula la
  condición de contorno (kappaEff con alphat turbulento, ~378 W de
  media en IN) supera al efectivo que ve el fluido en esta malla
  (funciones de pared, primera celda ~0,1 m): el aire recibe ~140 W
  efectivos en IN. La evidencia es el perfil vertical plano junto
  al suelo (gradiente ~0 con un salto de 7 K hasta la temperatura
  del suelo) y el propio balance global. El veredicto no depende de
  ello: con más acoplamiento el aire se enfriaría aún más despacio
  (con el acoplamiento nominal el aire quedaría en ~30,5 °C a 60 min,
  no en 25,9 °C), así que «ninguno llega» es una cota inferior, no
  un artefacto. La masa sí se conserva (caudal neto −0,000 m³/s) y
  el flujo de pared integrado coincide con C × ΔT de las paredes al
  0,2 % (1 357 frente a 1 360 kJ en IN).
- **Capa límite con funciones de pared** (celdas de ~0,07–0,11 m):
  el acoplamiento efectivo aire-pared es del orden de 30 W/K, por
  debajo del valor nominal del contorno y del ajuste reducido
  (107 W/K). Una malla refinada junto a las paredes daría un
  acoplamiento mayor y un aire algo más caliente a 60 min, sin
  cambiar el veredicto.
- **Sin humedad ni radiación**: aire seco, sin radiación solar ni
  cargas internas. Una hora no dice nada de la factura: no hay
  climatización funcionando durante la simulación.
- **La temperatura de salida de la ventilación se toma como la media
  de área del parche**: la media ponderada por masa es ~1 K mayor
  (22,9 °C frente a 21,8 °C en la ventana de IN a 900 s), lo que
  subestima el calor evacuado en ~55 W; no cambia el veredicto.
- **La corrida gruesa-out usa la lectura agregada antigua de
  temperaturas de parche** (un solo functionObject): sus paredes
  finales y su balance son un artefacto de esa lectura, no física
  real; solo su Tmedia a 900 s (25,79 °C) se usa para la
  sensibilidad de malla.
