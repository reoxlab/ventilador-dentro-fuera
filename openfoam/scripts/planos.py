#!/usr/bin/env python3
"""Convierte las sondas del plano medio en imágenes para el vídeo.

    python3 openfoam/scripts/planos.py [runs] [planos]

Lee las sondas de T y U del plano medio y = 1,5 m de runs/in y runs/out
(un punto cada 0,05 m, cada 60 s) y dibuja para cada tiempo una imagen
con el campo de temperaturas, las isotermas y las líneas de flujo
(streamplot de la U real del CFD, no flechas esquemáticas). Las
imágenes guardan la proporción real del cuarto (4,0 por 2,6 m), sin
deformar el ángulo del chorro. Además escribe perfiles.json con la
temperatura media por bandas de altura, para la escena de
estratificación del vídeo y para docs/modelo.md.
"""

import argparse
import json
import re
from pathlib import Path

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

# Rejilla de sondas: 80 puntos en x por 52 en z, paso 0,05 m.
NX, NZ = 80, 52
PASO = 0.05

# Escala de color del cuarto: frío azul, templado claro, caliente rojo.
COLORES_T = ["#174D83", "#7FB3D5", "#F8F3EA", "#E8A87C", "#A32F3F"]
TMIN, TMAX = 19.0, 31.0

# Geometría del cuarto en el plano (m): cama, ventilador y ventana.
CAMA_X = (0.6, 2.5)
CAMA_Z = (0.0, 0.45)
FAN_Z = (1.05, 1.55)
VENTANA_Z = (0.85, 1.75)


def leer_sondas(corrida):
    """Lee las sondas de T y U del plano medio de una corrida.

    Parámetros: corrida (Path): carpeta de la corrida. Devuelve
    (tiempos, T, U): tiempos en s, T en °C con forma (nt, NX, NZ) y
    U en m/s con forma (nt, NX, NZ, 3). Las sondas se listan con x
    en el bucle exterior y z en el interior, como en make_case.py.
    """
    base = Path(corrida) / "postProcessing/sondasPlano"

    def leer_archivo(nombre):
        """Lee un fichero de sondas y devuelve (tiempos, valores).

        Parámetros: nombre (str): 'T' o 'U'. Devuelve (array,
        array): tiempos en s y valores por sonda (escalares para T,
        vectores para U). Las cabeceras '# Probe i (x y z)' se
        ignoran; los paréntesis de los vectores se eliminan. Al
        reanudar un tramo, las sondas se escriben en un subdirectorio
        nuevo postProcessing/sondasPlano/<t0>/: se concatenan todos
        en orden de t0.
        """
        filas = []
        for sub in sorted(base.iterdir(), key=lambda d: float(d.name)):
            ruta = sub / nombre
            if not ruta.exists():
                continue
            with open(ruta) as f:
                for linea in f:
                    if linea.startswith("#") or not linea.strip():
                        continue
                    filas.append([float(v) for v in
                                  linea.replace("(", " ").replace(")", " ").split()])
        datos = np.array(filas)
        return datos[:, 0], datos[:, 1:]

    tiempos, temp = leer_archivo("T")
    _, vel = leer_archivo("U")
    # Al reanudar un tramo, el tiempo límite puede escribirse dos veces:
    # se queda la última fila de cada tiempo, igual que en
    # extrae_resultados.py.
    _, indice_rev = np.unique(tiempos[::-1], return_index=True)
    indice = np.sort(len(tiempos) - 1 - indice_rev[::-1])
    tiempos, temp, vel = tiempos[indice], temp[indice], vel[indice]
    temp = temp.reshape(len(tiempos), NX, NZ) - 273.15
    vel = vel.reshape(len(tiempos), NX, NZ, 3)
    return tiempos, temp, vel


def rejilla():
    """Devuelve las coordenadas x y z de la rejilla de sondas, en m.

    Son 80 valores en x (0,025 a 3,975 m) y 52 en z (0,025 a
    2,575 m), con paso de 0,05 m. Devuelve (array, array).
    """
    xs = (np.arange(NX) + 0.5) * PASO
    zs = (np.arange(NZ) + 0.5) * PASO
    return xs, zs


def dibujar_plano(temp, vel, salida, ancho_px=796, alto_px=517):
    """Dibuja un plano medio con temperaturas, isotermas y flujo.

    Parámetros: temp (array NZ x NX): temperaturas en °C;
    vel (array NZ x NX x 3): velocidades en m/s; salida (Path):
    PNG de salida; ancho_px y alto_px (int): tamaño en píxeles.
    El fondo es el campo T con pcolormesh, las isotermas son
    contornos oscuros cada 2 K y las líneas de flujo son el
    streamplot de (Ux, Uz) con flechas. La cama se dibuja como
    rectángulo oscuro y las aberturas como huecos en los bordes.
    Devuelve None.
    """
    xs, zs = rejilla()
    mapa = LinearSegmentedColormap.from_list("reox", COLORES_T)
    figura, ejes = plt.subplots(
        figsize=(ancho_px / 100, alto_px / 100), dpi=100
    )
    figura.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ejes.set_xlim(0, 4.0)
    ejes.set_ylim(0, 2.6)
    ejes.set_aspect("equal")
    ejes.axis("off")
    ejes.pcolormesh(xs, zs, temp, cmap=mapa, vmin=TMIN, vmax=TMAX,
                    shading="nearest")
    niveles = np.arange(21, 31.1, 2.0)
    ejes.contour(xs, zs, temp, levels=niveles, colors="#131315",
                 linewidths=0.8, alpha=0.55)
    ejes.streamplot(xs, zs, vel[:, :, 0], vel[:, :, 2],
                    color="#F8F3EA", linewidth=1.1, density=1.3,
                    arrowsize=1.1, arrowstyle="->")
    ejes.add_patch(plt.Rectangle(
        (CAMA_X[0], CAMA_Z[0]), CAMA_X[1] - CAMA_X[0], CAMA_Z[1] - CAMA_Z[0],
        facecolor="#35283F", edgecolor="#131315", linewidth=1.5,
    ))
    for x, (z0, z1) in ((0.0, FAN_Z), (4.0, VENTANA_Z)):
        ejes.add_patch(plt.Rectangle(
            (x - 0.03, z0), 0.06, z1 - z0,
            facecolor="#F8F3EA", edgecolor="#131315", linewidth=1.5,
        ))
    figura.savefig(salida, dpi=100)
    plt.close(figura)


def perfil_vertical(temp):
    """Devuelve la temperatura media por bandas de altura, en °C.

    Parámetros: temp (array NZ x NX): temperaturas en °C.
    Devuelve (list): 13 valores, uno por banda de 0,2 m de altura,
    de suelo a techo. Se usa en la escena de estratificación.
    """
    _, zs = rejilla()
    bandas = []
    for z0 in np.arange(0.0, 2.6, 0.2):
        mascara = (zs >= z0) & (zs < z0 + 0.2)
        bandas.append(float(temp[mascara, :].mean()))
    return bandas


def main():
    """Dibuja los planos de in y out y escribe perfiles.json.

    Lee runs/in y runs/out, dibuja un PNG por tiempo de sonda en
    planos/<config>/<t>.png y escribe planos/perfiles.json con la
    temperatura media por bandas de altura en t = 900 y 3600 s (o en
    el último tiempo disponible). Devuelve None.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="?", default="runs")
    parser.add_argument("planos", nargs="?", default="planos")
    parser.add_argument("--ancho", type=int, default=796)
    parser.add_argument("--alto", type=int, default=517)
    args = parser.parse_args()
    runs, destino = Path(args.runs), Path(args.planos)
    destino.mkdir(parents=True, exist_ok=True)
    perfiles = {}
    for configuracion in ("in", "out"):
        carpeta = runs / configuracion
        sondas = carpeta / "postProcessing/sondasPlano/0/T"
        if not sondas.exists():
            print(f"sin sondas: {configuracion}")
            continue
        tiempos, temp, vel = leer_sondas(carpeta)
        carpeta_salida = destino / configuracion
        carpeta_salida.mkdir(parents=True, exist_ok=True)
        for i, t in enumerate(tiempos):
            dibujar_plano(temp[i].T, vel[i].transpose(1, 0, 2),
                          carpeta_salida / f"{t:.0f}.png",
                          args.ancho, args.alto)
        perfiles[configuracion] = {
            f"{t:.0f}": perfil_vertical(temp[i].T)
            for i, t in enumerate(tiempos)
            if t in (900, 3600) or i == len(tiempos) - 1
        }
        print(f"{configuracion}: {len(tiempos)} planos, último t = {tiempos[-1]:.0f} s")
    (destino / "perfiles.json").write_text(
        json.dumps(perfiles, indent=2) + "\n"
    )
    print(f"escrito: {destino / 'perfiles.json'}")


if __name__ == "__main__":
    main()
