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

Aquí, G0 y Gf son los límites inferior y superior en W/K, tc es el centro temporal en s y a es la escala de transición en s. La conductancia de OUT acaba por superar la de IN. El término H(Tm − Ta) devuelve calor al aire una vez que este se enfría más rápido que la masa. La meseta de IN representa una caída más lenta en torno a 23.5 °C, con equilibrio a 19 °C.

| Parámetro | Valor de cálculo | Unidad | Criterio |
| --- | ---: | --- | --- |
| Ca | 36 000 | J/K | Fijado como escala de capacidad |
| Cm | 36 000 | J/K | Ajustado, en la cota inferior |
| H | 84.9503 | W/K | Ajustado |
| Gin | 54.4001 | W/K | Ajustado |
| G0 | 16.1249 | W/K | Ajustado |
| Gf | 235.3180 | W/K | Ajustado |
| tc | 530.414 | s | Ajustado |
| a | 77.262 | s | Ajustado |
| Ta(0), Tm(0) | 31 | °C | Condición inicial |
| Te | 19 | °C | Condición exterior |
| Meta | 21 | °C | Umbral de comparación |
| Paso | 1 | s | Integración y muestreo |

Se ajustan los siete parámetros efectivos en escala logarítmica por mínimos cuadrados acotados. Se pondera cada residuo térmico con la escala que figura en `scripts/calibrar.py`. Se añaden residuos unilaterales si OUT va por delante a 420 s o sigue por detrás a 600 s, con escala de 0.3 K. Se representan las metas temporales con anclas de 21 °C a 1020 s para OUT y 2520 s para IN. Los parámetros efectivos se ajustaron a las curvas observadas y carecen de mediciones de laboratorio. La capacidad absoluta requiere fijar una escala, pues multiplicar todas las capacidades y conductancias por el mismo factor conserva las temperaturas.

La tabla compara el ajuste con las lecturas del reel de Unreality Studio. El residuo es modelo menos referencia. Se muestran centésimas para describir el cálculo, aunque las temperaturas del reel se leen a décimas. [Reel de referencia](https://www.instagram.com/reel/Dgf5hnNhSd0/)

| Modo | Tiempo simulado | Referencia (°C) | Modelo (°C) | Residuo (K) |
| --- | --- | ---: | ---: | ---: |
| IN | 6:57 | 27.7 | 26.78 | −0.92 |
| OUT | 6:57 | 29.4 | 29.39 | −0.01 |
| IN | 10:36 | 25.9 | 25.65 | −0.25 |
| OUT | 10:36 | 24.8 | 24.79 | −0.01 |
| IN | 17:48 | 23.5 | 24.01 | +0.51 |
| OUT | 17:48 | 20.6 | 20.81 | +0.21 |
| OUT | 17:00 | 21.0 | 20.97 | −0.03 |
| IN | 42:00 | 21.0 | 20.98 | −0.02 |
| IN | 41:48 | 21.0 | 21.00 | ≈0.00 |
| OUT | 41:48 | 19.3 | 19.18 | −0.12 |

Se cumplen todas las tolerancias declaradas. OUT alcanza la meta en 16:52 min (−8 s), IN en 41:45 min (−15 s) y el cruce ocurre en 9:59 min, cerca del borde superior del intervalo de 7 a 10 min. El error de IN a 6:57 min es el mayor de la tabla. La comparación usa las mismas observaciones empleadas en el ajuste y queda pendiente de validación con datos independientes.

## Interpretación de las corrientes

El balance calcula la temperatura media. Las flechas representan trayectorias esquemáticas y el color del cuarto representa la temperatura del nodo de aire. En extracción, la depresión permite reponer aire por la ventana opuesta. En impulsión, el escenario dibujado muestra recirculación y salida débil de aire por esa ventana. La conductancia parametriza el intercambio efectivo de calor y no permite deducir caudales ni presiones. La extracción cerca del techo ilustra el efecto de flotabilidad y queda fuera del balance de dos nodos. [Ventilación natural, Departamento de Energía de EE. UU.](https://bsesc.energy.gov/energy-basics/natural-ventilation-and-cooling) · [Ventilación y diferencias de presión](https://www.energy.gov/cmei/buildings/articles/building-america-best-practices-series-volume-12-energy-renovations#page=98)
