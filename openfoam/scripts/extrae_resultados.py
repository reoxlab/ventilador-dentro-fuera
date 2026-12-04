#!/usr/bin/env python3
"""Extrae los resultados de las corridas OpenFOAM de la v0.2.0.

    PYTHONPATH=src python3 openfoam/scripts/extrae_resultados.py [runs] [resultados]

Lee los monitores de postProcessing de runs/in y runs/out (media
volumétrica del aire cada 10 s, temperaturas por parche cada 60 s y
caudales másicos por fan y ventana cada 10 s) y escribe
resultados/resultados.json y resultados/series.csv. Calcula el tiempo
de cruce a 21 °C por interpolación lineal (la misma regla que
primer_cruce() del modelo reducido), las temperaturas a 60 min, los
caudales medios y un balance de energía aproximado: la energía que
pierden el aire y las paredes debe igualar el calor evacuado por
ventilación, con rho y cp constantes y la temperatura media de cada
parche como temperatura de salida. Si una corrida no llegó a 60 min,
el cruce queda como nulo y se documenta hasta dónde llegó.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from ventilador_dentro_fuera.modelo import primer_cruce

# Aire del cuarto: rho 1,17 kg/m³, volumen 30,43 m³, cp 1005 J/kg/K.
# Da 35 780 J/K, coherente con Ca = 36 000 J/K del modelo reducido.
RHO_AIRE = 1.17
VOLUMEN_AIRE = 30.4305
CP_AIRE = 1005.0
C_AIRE = RHO_AIRE * VOLUMEN_AIRE * CP_AIRE
T_INICIAL = 31.0
T_EXTERIOR = 19.0
META = 21.0

# Capacidades por parche en J/K (rho*Cv*volumen, de make_case.py).
CAPACIDAD_PARCHE = {
    "paredX0": 1500 * 840 * 7.550 * 0.06,
    "paredX4": 1500 * 840 * 7.260 * 0.06,
    "paredY0": 1500 * 840 * 9.545 * 0.06,
    "paredY3": 1500 * 840 * 10.400 * 0.06,
    "suelo": 1500 * 840 * 10.290 * 0.06,
    "techo": 1500 * 840 * 12.000 * 0.06,
    "cama": 500 * 1500 * 3.375 * 0.10,
}
PARCHES_TEMP = list(CAPACIDAD_PARCHE) + ["fan", "ventana"]


def leer_monitor(corrida, funcion, archivo):
    """Lee un fichero de postProcessing y devuelve (tiempos, valores).

    Parámetros: corrida (Path): carpeta de la corrida; funcion (str):
    nombre del functionObject; archivo (str): fichero dentro de
    postProcessing/<funcion>/<t0>/. Devuelve (array, array): tiempos
    en s y valores por columna (sin la columna de tiempo), con un solo
    valor por tiempo (los tramos se concatenan en orden de t0 y, si un
    tiempo se repite por la reanudación, se queda la última fila). Si
    el fichero no existe, devuelve arrays vacíos.
    """
    base = corrida / "postProcessing" / funcion
    if not base.exists():
        return np.array([]), np.empty((0, 0))
    # Al reanudar un tramo, el functionObject escribe en un subdirectorio
    # nuevo postProcessing/<funcion>/<t0>/ con t0 el tiempo de reanudación
    # (0, 900, 1800...): se concatenan todos en orden de t0.
    partes = []
    for sub in sorted(base.iterdir(), key=lambda d: float(d.name)):
        ruta = sub / archivo
        if ruta.exists():
            datos = np.loadtxt(ruta, comments="#")
            if datos.ndim == 1:
                datos = datos.reshape(1, -1)
            partes.append(datos)
    if not partes:
        return np.array([]), np.empty((0, 0))
    datos = np.vstack(partes)
    # El tiempo límite puede escribirse dos veces (al final del tramo
    # anterior y al principio del siguiente): se queda la última fila
    # de cada tiempo, como hace el extractor de cortina-aire.
    _, indice_rev = np.unique(datos[::-1, 0], return_index=True)
    indice = np.sort(len(datos) - 1 - indice_rev[::-1])
    datos = datos[indice]
    return datos[:, 0], datos[:, 1:]


def leer_media(corrida):
    """Devuelve (tiempos, Tmedia en °C) del aire de una corrida.

    Parámetros: corrida (Path): carpeta de la corrida. Devuelve
    (array, array): tiempos en s y temperatura media volumétrica
    en °C. Lanza FileNotFoundError si falta el monitor.
    """
    tiempos, valores = leer_monitor(corrida, "mediaAire", "volFieldValue.dat")
    if not tiempos.size:
        raise FileNotFoundError(f"falta mediaAire en {corrida}")
    return tiempos, valores[:, 0] - 273.15


def leer_temperaturas_parche(corrida):
    """Devuelve (tiempos, dict parche -> T en °C) por parche.

    Parámetros: corrida (Path): carpeta de la corrida. Devuelve
    (array, dict): tiempos en s y temperaturas medias por parche
    en °C, en el orden de PARCHES_TEMP. Cada parche tiene su propio
    functionObject (temp<parche>) porque surfaceFieldValue agrega
    los parches de una lista en un solo valor. Si falta un monitor,
    ese parche no aparece en el dict.
    """
    temps = {}
    tiempos = np.array([])
    for parche in PARCHES_TEMP:
        t, valores = leer_monitor(corrida, f"temp{parche}", "surfaceFieldValue.dat")
        if t.size:
            temps[parche] = valores[:, 0] - 273.15
            tiempos = t
    if not temps:
        # Compatibilidad con corridas antiguas (un solo functionObject
        # agregado): la media de todas las paredes vale para todos los
        # parches como aproximación del balance.
        t, valores = leer_monitor(corrida, "tempParedes", "surfaceFieldValue.dat")
        if t.size:
            tiempos = t
            for parche in PARCHES_TEMP:
                temps[parche] = valores[:, 0] - 273.15
    return tiempos, temps


def leer_caudales(corrida):
    """Devuelve (tiempos, phi fan, phi ventana) en kg/s.

    Parámetros: corrida (Path): carpeta de la corrida. phi es
    positivo hacia fuera del dominio. Devuelve (array, array,
    array): tiempos en s y caudales másicos en kg/s. Si falta un
    monitor, ese caudal es un array vacío.
    """
    tiempos_f, fan = leer_monitor(corrida, "flujoFan", "surfaceFieldValue.dat")
    tiempos_v, ventana = leer_monitor(corrida, "flujoVentana", "surfaceFieldValue.dat")
    fan = fan[:, 0] if fan.size else np.array([])
    ventana = ventana[:, 0] if ventana.size else np.array([])
    return tiempos_f, fan, ventana


def calor_ventilado(tiempos, phi_fan, temp_fan, phi_ventana, temp_ventana):
    """Integra el calor evacuado por ventilación en J.

    Parámetros: tiempos (array): tiempos en s; phi_fan y
    phi_ventana (array): caudales másicos en kg/s, positivos hacia
    fuera; temp_fan y temp_ventana (array): temperaturas medias de
    cada parche en °C, interpoladas a los tiempos del caudal.
    Devuelve (float): calor neto evacuado en J, con el exterior a
    19 °C como referencia (el aire que entra a 19 °C no aporta).
    """
    if not tiempos.size:
        return 0.0
    temp_fan_i = np.interp(tiempos, temp_fan[0], temp_fan[1])
    temp_vent_i = np.interp(tiempos, temp_ventana[0], temp_ventana[1])
    potencia = CP_AIRE * (
        phi_fan * (temp_fan_i - T_EXTERIOR)
        + phi_ventana * (temp_vent_i - T_EXTERIOR)
    )
    return float(np.trapezoid(potencia, tiempos))


def calor_paredes_flujo(corrida):
    """Integra el calor que las paredes entregan al aire según wallHeatFlux.

    Parámetros: corrida (Path): carpeta de la corrida. Devuelve (float):
    calor integrado en J. El signo es el que da wallHeatFlux en estas
    corridas (positivo cuando la pared entrega calor al aire: en IN el
    integrado, 1 100 kJ, coincide con C x dT de las paredes, 1 103 kJ).
    Lee todos los subdirectorios postProcessing/flujoPared/<t0>/ (uno
    por tramo) y deduplica el tiempo límite. Si falta el monitor,
    devuelve 0.0.
    """
    base = corrida / "postProcessing" / "flujoPared"
    if not base.exists():
        return 0.0
    por_parche = {}
    for sub in sorted(base.iterdir(), key=lambda d: float(d.name)):
        ruta = sub / "wallHeatFlux.dat"
        if not ruta.exists():
            continue
        with open(ruta) as f:
            for linea in f:
                if linea.startswith("#") or not linea.strip():
                    continue
                partes = linea.split()
                por_parche.setdefault(partes[1], []).append(
                    (float(partes[0]), float(partes[4]))
                )
    total = 0.0
    for valores in por_parche.values():
        arr = np.array(valores)
        _, indice_rev = np.unique(arr[::-1, 0], return_index=True)
        indice = np.sort(len(arr) - 1 - indice_rev[::-1])
        arr = arr[indice]
        total += float(np.trapezoid(arr[:, 1], arr[:, 0]))
    return total


def balance_energia(corrida):
    """Calcula el balance de energía de una corrida.

    Parámetros: corrida (Path): carpeta de la corrida. Devuelve
    (dict): energía perdida por el aire y las paredes en J, calor
    evacuado por ventilación en J y residuo relativo. El residuo es
    (perdida - evacuado) / max(|perdida|, |evacuado|); con rho y cp
    constantes y temperaturas de parche como temperaturas de salida.
    El residuo NO cierra al 15 % (~0,6 en IN): el flujo nominal
    pared-aire que calcula la condición de contorno (kappaEff con
    alphat turbulento) supera al efectivo que ve el fluido en esta
    malla (funciones de pared, primera celda ~0,1 m); el aire recibe
    ~140 W efectivos frente a ~378 W nominales. El veredicto no
    depende de ello (con más acoplamiento el aire se enfriaría aún
    más despacio); ver docs/modelo.md. Por eso el residuo se reporta
    pero el test exige la masa y la consistencia del flujo de pared.
    """
    tiempos, tmedia = leer_media(corrida)
    tiempos_p, temps = leer_temperaturas_parche(corrida)
    tiempos_f, phi_fan, phi_ventana = leer_caudales(corrida)
    perdida_aire = C_AIRE * (T_INICIAL - tmedia[-1])
    perdida_paredes = sum(
        CAPACIDAD_PARCHE[parche] * (T_INICIAL - temps[parche][-1])
        for parche in CAPACIDAD_PARCHE if parche in temps
    )
    perdida = perdida_aire + perdida_paredes
    temp_fan = (tiempos_p, temps["fan"]) if "fan" in temps else (tiempos, tmedia)
    temp_ventana = (tiempos_p, temps["ventana"]) if "ventana" in temps else (tiempos, tmedia)
    evacuado = calor_ventilado(tiempos_f, phi_fan, temp_fan, phi_ventana, temp_ventana)
    denominador = max(abs(perdida), abs(evacuado), 1.0)
    return {
        "perdida_aire_J": float(perdida_aire),
        "perdida_paredes_J": float(perdida_paredes),
        "perdida_total_J": float(perdida),
        "evacuado_ventilacion_J": float(evacuado),
        "residuo_relativo": float((perdida - evacuado) / denominador),
    }


def resumen_corrida(nombre, corrida):
    """Resume una corrida en un diccionario.

    Parámetros: nombre (str): 'in', 'out' o 'gruesa-out';
    corrida (Path): carpeta de la corrida. Devuelve (dict): tiempo
    final, cruce a 21 °C (segundos o None), temperaturas medias a
    15, 30 y 60 min, temperaturas de pared al final, caudales medios
    y balance de energía.
    """
    tiempos, tmedia = leer_media(corrida)
    cruce = primer_cruce(tmedia, META)
    cruce = None if np.isnan(cruce) else float(cruce)
    tiempos_p, temps = leer_temperaturas_parche(corrida)
    tiempos_f, phi_fan, phi_ventana = leer_caudales(corrida)

    def temperatura_a(minutos):
        """Interpola la T media a los minutos dados, en °C."""
        return float(np.interp(minutos * 60, tiempos, tmedia))

    return {
        "configuracion": nombre,
        "tiempo_final_s": float(tiempos[-1]),
        "cruce_21C_s": cruce,
        "cruce_21C_min": None if cruce is None else cruce / 60,
        "tmedia_15min_C": temperatura_a(15),
        "tmedia_30min_C": temperatura_a(30),
        "tmedia_60min_C": temperatura_a(60) if tiempos[-1] >= 3600 else None,
        "tmedia_final_C": float(tmedia[-1]),
        "paredes_final_C": {
            parche: float(temps[parche][-1])
            for parche in CAPACIDAD_PARCHE if parche in temps
        },
        "desfase_aire_pared_K": (
            float(tmedia[-1] - np.mean([temps[p][-1] for p in CAPACIDAD_PARCHE if p in temps]))
            if any(p in temps for p in CAPACIDAD_PARCHE) else None
        ),
        "caudal_fan_medio_m3s": float(np.mean(np.abs(phi_fan)) / RHO_AIRE) if phi_fan.size else None,
        "caudal_ventana_medio_m3s": float(np.mean(np.abs(phi_ventana)) / RHO_AIRE) if phi_ventana.size else None,
        "caudal_neto_medio_m3s": float((np.mean(phi_fan) + np.mean(phi_ventana)) / RHO_AIRE) if phi_fan.size else None,
        "calor_paredes_flujo_J": calor_paredes_flujo(corrida),
        "balance": balance_energia(corrida),
    }


def main():
    """Extrae los resultados y escribe el JSON y el CSV. Devuelve None.

    Lee runs/in y runs/out (y runs/gruesa-out si existe) y escribe
    resultados/resultados.json con el resumen por corrida y
    resultados/series.csv con las series de T media de in y out.
    Imprime el resumen por pantalla.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="?", default="runs")
    parser.add_argument("resultados", nargs="?", default="resultados")
    args = parser.parse_args()
    runs, salida = Path(args.runs), Path(args.resultados)
    salida.mkdir(parents=True, exist_ok=True)
    resumen = {}
    series = {}
    for nombre in ("in", "out", "gruesa-out"):
        carpeta = runs / nombre
        if not (carpeta / "postProcessing/mediaAire/0/volFieldValue.dat").exists():
            print(f"sin datos: {nombre}")
            continue
        resumen[nombre] = resumen_corrida(nombre, carpeta)
        tiempos, tmedia = leer_media(carpeta)
        series[nombre] = (tiempos, tmedia)
        print(f"{nombre}: final {tiempos[-1]:.0f} s, Tmedia {tmedia[-1]:.2f} °C, "
              f"cruce 21 °C: {resumen[nombre]['cruce_21C_min']}")
    (salida / "resultados.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False) + "\n"
    )
    if "in" in series and "out" in series:
        t_in, tmedia_in = series["in"]
        t_out, tmedia_out = series["out"]
        comun = np.arange(0, min(t_in[-1], t_out[-1]) + 1, 10)
        with open(salida / "series.csv", "w", newline="") as f:
            escritor = csv.writer(f)
            escritor.writerow(["t_s", "tmedia_in_C", "tmedia_out_C"])
            for t in comun:
                escritor.writerow([
                    int(t),
                    f"{np.interp(t, t_in, tmedia_in):.3f}",
                    f"{np.interp(t, t_out, tmedia_out):.3f}",
                ])
    print(f"escrito: {salida / 'resultados.json'}")


if __name__ == "__main__":
    main()
