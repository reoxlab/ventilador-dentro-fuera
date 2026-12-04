"""Balance de energía del aire y la masa térmica del cuarto."""

from dataclasses import dataclass

import numpy as np
from numba import njit

T_INICIAL = 31.0
T_EXTERIOR = 19.0
C_AIRE = 36_000.0


@dataclass(frozen=True)
class Parametros:
    """Capacidad de la masa en J/K, conductancias en W/K y transición en s."""

    capacidad_masa: float
    acoplamiento: float
    ventilacion_in: float
    ventilacion_out_inicial: float
    ventilacion_out_final: float
    centro: float
    ancho: float


@njit(cache=True)
def integrar(segundos, capacidad_masa, acoplamiento, g_base, g_final, centro, ancho):
    """Integra aire, masa y calor exportado con Euler explícito a 1 s.

    segundos es la duración entera. capacidad_masa se expresa en J/K,
    acoplamiento, g_base y g_final en W/K, centro y ancho positivo en s.
    Devuelve una matriz con aire y masa en °C y calor exportado en J.
    Se emplea la misma potencia de intercambio en ambos balances.
    """
    serie = np.zeros((segundos + 1, 3))
    serie[0, :2] = T_INICIAL
    for segundo in range(segundos):
        aire, masa, exportado = serie[segundo]
        fraccion = (1 + np.tanh((segundo - centro) / ancho)) / 2
        g = g_base + (g_final - g_base) * fraccion
        intercambio = acoplamiento * (masa - aire)
        evacuacion = g * (aire - T_EXTERIOR)
        serie[segundo + 1, 0] = aire + (intercambio - evacuacion) / C_AIRE
        serie[segundo + 1, 1] = masa - intercambio / capacidad_masa
        serie[segundo + 1, 2] = exportado + evacuacion
    return serie


def simular(parametros, segundos=3600):
    """Devuelve las series IN y OUT para los parámetros y la duración en s.

    parametros es un Parametros y segundos es la duración entera en s
    (3600 por defecto). Devuelve dos matrices de (segundos + 1) filas y
    3 columnas: temperatura del aire en °C, temperatura de la masa en °C
    y calor exportado acumulado en J, muestreadas cada 1 s. IN se integra
    con conductancia de ventilación constante (ventilacion_in) y OUT con
    la transición tanh de ventilacion_out_inicial a ventilacion_out_final.
    """
    p = parametros
    inflow = integrar(segundos, p.capacidad_masa, p.acoplamiento,
                       p.ventilacion_in, p.ventilacion_in, p.centro, p.ancho)
    outflow = integrar(segundos, p.capacidad_masa, p.acoplamiento,
                        p.ventilacion_out_inicial, p.ventilacion_out_final,
                        p.centro, p.ancho)
    return inflow, outflow


def primer_cruce(serie, umbral):
    """Interpola el primer cruce descendente de serie por umbral, en s.

    La muestra inicial se excluye al buscar el cambio de lado. Si no
    existe un cruce descendente entre muestras, se devuelve NaN.
    """
    indices = np.flatnonzero((serie[:-1] > umbral) & (serie[1:] <= umbral))
    if not indices.size:
        return float("nan")
    i = indices[0]
    return i + (serie[i] - umbral) / (serie[i] - serie[i + 1])


AJUSTE = Parametros(36_000, 107.3674, 54.2377, 1.0, 239.1985, 481.6764, 150.872)
