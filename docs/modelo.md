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
