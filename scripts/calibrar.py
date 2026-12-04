"""Ajusta los parámetros efectivos a temperaturas y metas del reel."""

import numpy as np
from scipy.optimize import least_squares

from ventilador_dentro_fuera.modelo import Parametros, primer_cruce, simular

# Panel (0 IN, 1 OUT), instante en s, temperatura en °C y escala en K.
REFERENCIAS = (
    (0, 417, 27.7, 1.5), (1, 417, 29.4, 1.5),
    (0, 636, 25.9, 1.5), (1, 636, 24.8, 1.5),
    (0, 1068, 23.5, 1), (1, 1068, 20.6, 1),
    (0, 2520, 21.0, 0.5), (1, 1020, 21.0, 0.5),
    (0, 2508, 21.0, 0.5), (1, 2508, 19.3, 0.5),
)


def residuos(log_parametros):
    """Devuelve residuos en unidades de escala para parámetros en log natural.

    El cruce entre 420 y 600 s se impone mediante una penalización
    unilateral en cada extremo, expresada en unidades de 0.3 K. Un tercer
    residuo unilateral exige que OUT vaya por delante al menos 0.3 K a
    570 s (9:30 min), con escala de 0.1 K, para que el cruce quede con
    margen dentro del intervalo de 7 a 10 min (corrección M1, v0.1.1).
    """
    temperaturas = [serie[:, 0] for serie in simular(Parametros(*np.exp(log_parametros)))]
    errores = [(temperaturas[i][t] - objetivo) / escala
               for i, t, objetivo, escala in REFERENCIAS]
    diferencia = temperaturas[1] - temperaturas[0]
    errores.extend((min(0, diferencia[420]) / 0.3, max(0, diferencia[600]) / 0.3,
                    max(0, diferencia[570] + 0.3) / 0.1))
    return errores


def main():
    """Ajusta por mínimos cuadrados con cotas y muestra parámetros y resultados.

    Sin argumentos ni archivos de salida. Los tiempos impresos están en s.
    """
    inicial = [150_000, 80, 50, 15, 260, 490, 80]
    minimo = [36_000, 5, 10, 1, 100, 300, 30]
    maximo = [360_000, 300, 95, 40, 600, 650, 250]
    ajuste = least_squares(residuos, np.log(inicial),
                          bounds=(np.log(minimo), np.log(maximo)))
    parametros = Parametros(*np.exp(ajuste.x))
    series = [serie[:, 0] for serie in simular(parametros)]
    print(parametros)
    for i, t, objetivo, _ in REFERENCIAS:
        print(i, t, round(series[i][t], 3), round(series[i][t] - objetivo, 3))
    print(*(primer_cruce(serie, 21) for serie in series),
          primer_cruce(series[1] - series[0], 0))


if __name__ == "__main__":
    main()
