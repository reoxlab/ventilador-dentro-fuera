#!/usr/bin/env python3
"""Genera la malla del cuarto con blockMesh y la comprueba.

    python3 scripts/make_mesh.py [destino] [--escala 0.7]

Escribe system/blockMeshDict y patch_areas.json en la carpeta destino
(por defecto openfoam/mesh), corre blockMesh y checkMesh, y exige Mesh OK
y entre 60 000 y 120 000 celdas en la malla base. Con --escala se
genera una malla más gruesa o más fina con la misma geometría (la de
sensibilidad usa 0,7, unas 26 000 celdas).
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import geometria

# Nombre del ejecutable de OpenFOAM 13 (se corre con el entorno cargado).
BLOCKMESH = "blockMesh"
CHECKMESH = "checkMesh"


def aplicar_escala(escala):
    """Escala el número de celdas por banda en las tres direcciones.

    Parámetros: escala (float): factor (1 es la malla base, 0,7 es la
    malla gruesa de sensibilidad). Cada conteo se redondea con mínimo
    1 celda, así que las bandas finas de 1 celda se conservan. Los
    cortes no cambian: la geometría y los parches son los mismos.
    Devuelve None; modifica las constantes de geometria.
    """
    geometria.LOSAS_X = tuple(
        (a, b, max(1, round(n * escala))) for a, b, n in geometria.LOSAS_X
    )
    geometria.CELDAS_Y = tuple(max(1, round(n * escala)) for n in geometria.CELDAS_Y)
    geometria.CELDAS_Z = tuple(max(1, round(n * escala)) for n in geometria.CELDAS_Z)


def texto_blockmesh(bloques, caras):
    """Devuelve el texto del blockMeshDict para los bloques y caras dados.

    Parámetros: bloques (lista): (vértices, (nx, ny, nz)) por bloque;
    caras (dict): parche -> lista de caras, cada una con 4 índices.
    Devuelve (str): el diccionario completo, con convertToMeters 1,
    simpleGrading (1 1 1) en todos los bloques y los parches en el
    orden de geometria.PARCHES. Las caras internas no se listan: son
    internas por construcción.
    """
    lineas = [
        "FoamFile { version 2.0; format ascii; class dictionary; object blockMeshDict; }",
        "",
        "convertToMeters 1;", "", "vertices", "(",
    ]
    for x, y, z in geometria.vertices():
        lineas.append(f"    ({x:g} {y:g} {z:g})")
    lineas += [");", "", "blocks", "("]
    for vertices_bloque, (nx, ny, nz) in bloques:
        lista = " ".join(str(v) for v in vertices_bloque)
        lineas.append(f"    hex ({lista}) ({nx} {ny} {nz}) simpleGrading (1 1 1)")
    lineas += [");", "", "edges", "(", ");", "", "boundary", "("]
    for parche in geometria.PARCHES:
        tipo = "patch" if parche in ("fan", "ventana") else "wall"
        lineas.append(f"    {parche}")
        lineas.append("    {")
        lineas.append(f"        type {tipo};")
        lineas.append("        faces")
        lineas.append("        (")
        for cara in caras[parche]:
            lista = " ".join(str(v) for v in cara)
            lineas.append(f"            ({lista})")
        lineas.append("        );")
        lineas.append("    }")
    lineas += [");", "", "mergePatchPairs", "(", ");", ""]
    return "\n".join(lineas)


def main():
    """Genera el blockMeshDict, corre blockMesh y checkMesh. Devuelve None.

    Lee el destino de la línea de comandos (openfoam/mesh por
    defecto), escribe system/blockMeshDict y patch_areas.json con las
    áreas analíticas por parche, corre blockMesh y checkMesh dentro
    del destino y exige Mesh OK y el intervalo de celdas de la
    especificación. Falla con SystemExit si algo no se cumple.
    """
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "mesh"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", nargs="?", default=str(destino))
    parser.add_argument("--escala", type=float, default=1.0)
    args = parser.parse_args()
    destino = Path(args.destino)
    if args.escala <= 0:
        parser.error("--escala debe ser positiva")
    aplicar_escala(args.escala)
    destino.mkdir(parents=True, exist_ok=True)
    bloques, caras, areas = geometria.bloques_y_caras()
    nceldas = geometria.numero_celdas()
    print(f"bloques: {len(bloques)}, celdas: {nceldas}")
    for parche in geometria.PARCHES:
        print(f"  {parche}: {len(caras[parche])} caras, {areas[parche]:.3f} m2")
    if args.escala == 1.0 and not 60000 <= nceldas <= 120000:
        raise SystemExit(f"celdas fuera de intervalo: {nceldas}")
    sistema = destino / "system"
    sistema.mkdir(exist_ok=True)
    (sistema / "blockMeshDict").write_text(texto_blockmesh(bloques, caras))
    # blockMesh exige un controlDict en el caso aunque no lo use.
    (sistema / "controlDict").write_text(
        "FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }\n"
        "application blockMesh;\nstartFrom startTime;\nstartTime 0;\nstopAt endTime;\n"
        "endTime 1;\ndeltaT 1;\nwriteControl timeStep;\nwriteInterval 1;\n"
    )
    (destino / "patch_areas.json").write_text(json.dumps(areas, indent=2) + "\n")
    subprocess.run([BLOCKMESH, "-case", str(destino)], check=True)
    resultado = subprocess.run(
        [CHECKMESH, "-case", str(destino), "-allGeometry", "-allTopology"],
        capture_output=True, text=True,
    )
    (destino / "log.checkMesh").write_text(resultado.stdout + resultado.stderr)
    print(resultado.stdout)
    if "Mesh OK" not in resultado.stdout:
        raise SystemExit("checkMesh no devolvió Mesh OK; ver log.checkMesh")
    print("malla OK")


if __name__ == "__main__":
    main()
