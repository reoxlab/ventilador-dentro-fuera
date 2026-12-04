#!/usr/bin/env python3
"""Escribe una corrida OpenFOAM (in u out) a partir de la malla.

    python3 scripts/make_case.py in|out ruta [--nprocs 4] [--mesh mesh] [--end 3600]

Copia la malla y la plantilla (constant/ y system/ de template/), y
escribe los campos iniciales en 0/, el controlDict con las sondas y los
monitores, y el decomposeParDict. El solver es el modular ``fluid`` de
OpenFOAM 13 con flotación y k-omega SST, igual que la cortina de aire.

Condiciones de contorno. Paredes, suelo, techo y cama: no-slip con masa
térmica concentrada (lumpedMassTemperatureRixuko, parche local de la
lumpedMassTemperature de OF13; ver openfoam/lib/README.md): una sola temperatura por
parche que evoluciona con el calor que le entrega el aire, con volumen
igual al área del parche por el espesor efectivo (0,06 m de muro, 0,10 m
de cama). No hay pérdida por conducción al exterior: es el mismo alcance
del modelo reducido, que también la omite; la comprobación de
sensibilidad con pérdida exterior está documentada en docs/modelo.md.
Ventilador en in: velocidad fija 0,18 m/s a 19 °C (0,045 m³/s en
0,25 m²). Ventilador en out: extracción del mismo caudal
(flowRateOutletVelocity). Ventana en ambos: abierta a la atmósfera
(totalPressure y pressureInletOutletVelocity), con entrada de aire a
19 °C si el flujo invierte el sentido (inletOutlet).

El caudal de 0,045 m³/s es el caudal efectivo que implica la
conductancia ajustada Gin = 54,24 W/K con cp = 1005 J/kg/K y
rho = 1,17 kg/m³: Q = G/(rho cp) = 0,046 m³/s, redondeado a 0,045.
"""

import argparse
import json
import shutil
from pathlib import Path

import geometria

# Temperaturas y presiones de referencia, en K y Pa.
T_INICIAL = 304.15
T_EXTERIOR = 292.15
P_ATM = 1e5

# Caudal del ventilador en m³/s y velocidad en la abertura de 0,25 m².
Q_VENTILADOR = 0.045
U_VENTILADOR = 0.18

# Turbulencia de entrada: intensidad 5 % a 0,18 m/s y longitud de mezcla
# 0,1 m (omega = sqrt(k)/(Cmu^0,25 * L) = 0,2 1/s).
K_ENTRADA = 0.00012
OMEGA_ENTRADA = 0.2

# Muro efectivo: yeso de 0,02 m más 0,04 m de ladrillo, la profundidad
# de penetración térmica en 1 h (sqrt(alfa t) con alfa = 4,6e-7 m²/s).
# Densidad y calor específico medios ponderados del conjunto.
RHO_MURO = 1500.0
CV_MURO = 840.0
ESPESOR_MURO = 0.06

# Cama: colchón y estructura de madera, 0,10 m efectivos.
RHO_CAMA = 500.0
CV_CAMA = 1500.0
ESPESOR_CAMA = 0.10

# Sondas del plano medio y = 1,5 m: rejilla de 0,05 m en x y en z,
# desplazada medio paso de las fronteras para caer dentro de celdas.
SONDA_PASO = 0.05
SONDA_Y = 1.5

DIMS = {
    "U": "0 1 -1 0 0 0 0", "T": "0 0 0 1 0 0 0",
    "p": "1 -1 -2 0 0 0 0", "p_rgh": "1 -1 -2 0 0 0 0",
    "k": "0 2 -2 0 0 0 0", "omega": "0 0 -1 0 0 0 0",
    "nut": "0 2 -1 0 0 0 0", "alphat": "1 -1 -1 0 0 0 0",
}

# Condiciones de contorno de pared (salvo T, que es masa concentrada).
PARED = {
    "U": "type noSlip;",
    "p": "type calculated; value uniform 1e5;",
    "p_rgh": "type fixedFluxPressure; value uniform 1e5;",
    "k": "type kqRWallFunction; value uniform 1e-4;",
    "omega": "type omegaWallFunction; value uniform 1;",
    "nut": "type nutkWallFunction; value uniform 0;",
    "alphat": "type compressible::alphatJayatillekeWallFunction; Prt 0.85; value uniform 0;",
}

# Condiciones de contorno de la ventana opuesta (abierta a la atmósfera).
VENTANA = {
    "U": "type pressureInletOutletVelocity; value uniform (0 0 0);",
    "T": "type inletOutlet; inletValue uniform 292.15; value uniform 292.15;",
    "p": "type calculated; value uniform 1e5;",
    "p_rgh": "type totalPressure; p0 uniform 1e5; value uniform 1e5;",
    "k": "type inletOutlet; inletValue uniform 1e-4; value uniform 1e-4;",
    "omega": "type inletOutlet; inletValue uniform 0.2; value uniform 0.2;",
    "nut": "type calculated; value uniform 0;",
    "alphat": "type calculated; value uniform 0;",
}

# Ventilador en in: velocidad fija hacia adentro a 19 °C.
FAN_IN = {
    "U": "type fixedValue; value uniform (0.18 0 0);",
    "T": "type fixedValue; value uniform 292.15;",
    "p": "type calculated; value uniform 1e5;",
    "p_rgh": "type fixedFluxPressure; value uniform 1e5;",
    "k": "type turbulentIntensityKineticEnergyInlet; intensity 0.05; value uniform 0.00012;",
    "omega": "type fixedValue; value uniform 0.2;",
    "nut": "type calculated; value uniform 0;",
    "alphat": "type calculated; value uniform 0;",
}

# Ventilador en out: extracción del mismo caudal, 0,045 m³/s.
FAN_OUT = {
    "U": "type flowRateOutletVelocity; volumetricFlowRate 0.045; value uniform (0 0 0);",
    "T": "type zeroGradient;",
    "p": "type calculated; value uniform 1e5;",
    "p_rgh": "type fixedFluxPressure; value uniform 1e5;",
    "k": "type zeroGradient;",
    "omega": "type zeroGradient;",
    "nut": "type calculated; value uniform 0;",
    "alphat": "type calculated; value uniform 0;",
}


def cabecera(objeto, clase="dictionary"):
    """Devuelve la cabecera FoamFile de un diccionario o campo.

    Parámetros: objeto (str): nombre del objeto; clase (str): clase
    FoamFile. Devuelve (str): la cabecera con versión 2.0 y ascii.
    """
    return f"FoamFile {{ version 2.0; format ascii; class {clase}; object {objeto}; }}\n"


def bc_masa_termica(parche, areas):
    """Devuelve la condición de contorno de masa térmica de un parche.

    Parámetros: parche (str): nombre del parche de pared o cama;
    areas (dict): área en m² por parche. Devuelve (str): el bloque
    lumpedMassTemperature con rho, Cv, T inicial y volumen (área por
    espesor efectivo). La capacidad total que resulta se imprime en
    el informe de make_case y se documenta en docs/modelo.md.
    """
    if parche == "cama":
        rho, cv, espesor = RHO_CAMA, CV_CAMA, ESPESOR_CAMA
    else:
        rho, cv, espesor = RHO_MURO, CV_MURO, ESPESOR_MURO
    volumen = areas[parche] * espesor
    # OF13: Q es opcional según la cabecera, pero write() desreferencia
    # Q_ sin comprobarlo y decomposePar aborta si falta; se fija a 0.
    return (
        "type lumpedMassTemperatureRixuko;\n"
        f"rho {rho:g};\nCv {cv:g};\nT {T_INICIAL:g};\nQ constant 0;\n"
        f"volume {volumen:.6g};\nvalue uniform {T_INICIAL:g};"
    )


def bc_campo(campo, parche, configuracion, areas):
    """Devuelve la condición de contorno de un campo en un parche.

    Parámetros: campo (str): U, T, p, p_rgh, k, omega, nut o alphat;
    parche (str): nombre del parche; configuracion (str): 'in' u
    'out'; areas (dict): áreas por parche para la masa térmica.
    Devuelve (str): el bloque de la condición de contorno.
    """
    if parche in geometria.PAREDES or parche == "cama":
        if campo == "T":
            return bc_masa_termica(parche, areas)
        return PARED[campo]
    if parche == "fan":
        return (FAN_IN if configuracion == "in" else FAN_OUT)[campo]
    return VENTANA[campo]


def texto_campo(campo, configuracion, areas):
    """Devuelve el texto completo de un campo inicial en 0/.

    Parámetros: campo (str): nombre del campo; configuracion (str):
    'in' u 'out'; areas (dict): áreas por parche. Devuelve (str): el
    fichero con internalField uniforme (reposo a 31 °C, p 1e5 Pa) y
    las condiciones de contorno por parche.
    """
    interno = {
        "U": "uniform (0 0 0)", "T": f"uniform {T_INICIAL:g}",
        "p": "uniform 1e5", "p_rgh": "uniform 1e5",
        "k": "uniform 1e-4", "omega": "uniform 1",
        "nut": "uniform 0", "alphat": "uniform 0",
    }[campo]
    clase = "volVectorField" if campo == "U" else "volScalarField"
    texto = (cabecera(campo, clase) + f"dimensions [{DIMS[campo]}];\n"
             f"internalField {interno};\nboundaryField\n{{\n")
    for parche in geometria.PARCHES:
        texto += parche + "\n{\n" + bc_campo(campo, parche, configuracion, areas) + "\n}\n"
    return texto + "}\n"


def texto_phi():
    """Devuelve el texto del campo de flujo de caras phi en 0/.

    El flujo inicial es cero en todo el dominio y en los contornos.
    Devuelve (str): el fichero phi como surfaceScalarField.
    """
    texto = (cabecera("phi", "surfaceScalarField")
             + "dimensions [1 0 -1 0 0 0 0];\ninternalField uniform 0;\nboundaryField\n{\n")
    for parche in geometria.PARCHES:
        texto += parche + "\n{\ntype calculated; value uniform 0;\n}\n"
    return texto + "}\n"


def puntos_sonda():
    """Devuelve la rejilla de puntos de sonda del plano medio y = 1,5 m.

    Son 80 puntos en x por 52 en z, con paso de 0,05 m y medio paso de
    margen a las fronteras, 4160 puntos. Las sondas registran T y U
    cada 60 s y de ellas salen las isotermas y las líneas de flujo del
    campo real para el vídeo. Devuelve (list): puntos (x, y, z).
    """
    puntos = []
    x = SONDA_PASO / 2
    while x < 4.0:
        z = SONDA_PASO / 2
        while z < 2.6:
            puntos.append((round(x, 3), SONDA_Y, round(z, 3)))
            z += SONDA_PASO
        x += SONDA_PASO
    return puntos


def texto_funciones():
    """Devuelve el bloque functions del controlDict.

    Media volumétrica de T cada 10 s (de ella sale el cruce a 21 °C),
    temperatura media por parche cada 60 s (paredes y aberturas),
    caudales másicos por fan y ventana cada 10 s, flujo de calor por
    las paredes cada 60 s, y sondas de T y U en el plano medio cada
    60 s. Devuelve (str).
    """
    paredes = "(paredX0 paredX4 paredY0 paredY3 suelo techo cama)"
    sondas = " ".join(f"({x:g} {y:g} {z:g})" for x, y, z in puntos_sonda())
    # surfaceFieldValue agrega todos los parches de la lista en un solo
    # valor: para tener la temperatura de cada pared por separado se
    # escribe un functionObject por parche.
    temp_parches = ""
    for parche in geometria.PARCHES:
        temp_parches += f"""
    temp{parche}
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        fields          (T);
        operation       areaAverage;
        patches         ({parche});
        writeControl    runTime;
        writeInterval   60;
        writeFields     no;
    }}"""
    return f"""
    mediaAire
    {{
        type            volFieldValue;
        libs            ("libfieldFunctionObjects.so");
        fields          (T);
        operation       volAverage;
        cellZone        all;
        writeControl    runTime;
        writeInterval   10;
        writeFields     no;
    }}{temp_parches}
    flujoFan
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        fields          (phi);
        operation       sum;
        patches         (fan);
        writeControl    runTime;
        writeInterval   10;
        writeFields     no;
    }}
    flujoVentana
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        fields          (phi);
        operation       sum;
        patches         (ventana);
        writeControl    runTime;
        writeInterval   10;
        writeFields     no;
    }}
    flujoPared
    {{
        type            wallHeatFlux;
        libs            ("libfieldFunctionObjects.so");
        patches         {paredes};
        writeControl    runTime;
        writeInterval   60;
        writeFields     no;
    }}
    sondasPlano
    {{
        type            probes;
        libs            ("libsampling.so");
        fields          (T U);
        probeLocations  ({sondas});
        writeControl    runTime;
        writeInterval   60;
    }}
"""


def texto_controldict(fin):
    """Devuelve el texto del controlDict para un tiempo final dado.

    Parámetros: fin (float): tiempo final en s. El paso inicial es de
    1 ms y se ajusta con maxCo 4 y maxDeltaT 0,5 s; las velocidades
    son bajas (0,18 m/s en el ventilador), así que el paso se
    estabiliza en décimas de segundo. Los campos se escriben cada 900 s en binario, en los límites de
    tramo: adjustableRunTime ajusta el paso para caer exacto en el
    múltiplo de 900 s, que es donde reanuda el tramo siguiente.
    Con writeControl runTime y paso ajustable la escritura caía en
    599,88 s y no había campos en 900 s, así que la reanudación no
    encontraba el límite de tramo (verificado 2026-12-04). Devuelve (str).
    """
    return (
        cabecera("controlDict")
        + "solver fluid;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\n"
        + f"endTime {fin:g};\ndeltaT 0.001;\nadjustTimeStep yes;\nmaxCo 4;\nmaxDeltaT 0.5;\n"
        + "writeControl adjustableRunTime;\nwriteInterval 900;\npurgeWrite 0;\n"
        + "writeFormat binary;\nwritePrecision 12;\nwriteCompression on;\n"
        + "timeFormat general;\ntimePrecision 12;\nrunTimeModifiable true;\n"
        + 'libs ("liblumpedMassTemperatureRixuko.so");\n'
        + "functions\n{" + texto_funciones() + "}\n"
    )


def capacidad_paredes(areas):
    """Devuelve la capacidad térmica total de paredes y cama en J/K.

    Parámetros: areas (dict): área en m² por parche. Suma rho*Cv*V
    de cada parche de pared (espesor efectivo 0,06 m) y de la cama
    (0,10 m). Devuelve (float): capacidad total en J/K.
    """
    total = 0.0
    for parche in geometria.PAREDES:
        total += RHO_MURO * CV_MURO * areas[parche] * ESPESOR_MURO
    total += RHO_CAMA * CV_CAMA * areas["cama"] * ESPESOR_CAMA
    return total


def make(configuracion, ruta, nprocs, malla, fin):
    """Escribe una corrida (in u out) a partir de la malla.

    Parámetros: configuracion (str): 'in' u 'out'; ruta (str o Path):
    carpeta destino de la corrida; nprocs (int): rangos MPI (scotch);
    malla (str o Path): carpeta de la malla; fin (float): tiempo
    final en s. Devuelve None; escribe 0/, system/ y constant/ en
    la carpeta destino e imprime la capacidad térmica de las paredes.
    """
    caso, malla = Path(ruta), Path(malla)
    caso.mkdir(parents=True, exist_ok=True)
    polimesh = malla / "constant/polyMesh"
    if not polimesh.exists():
        raise SystemExit(f"falta la malla: {polimesh}")
    shutil.copytree(polimesh, caso / "constant/polyMesh", dirs_exist_ok=True)
    areas = json.loads((malla / "patch_areas.json").read_text())
    print(f"capacidad paredes + cama: {capacidad_paredes(areas):,.0f} J/K")
    for parche in geometria.PARCHES:
        print(f"  {parche}: {areas[parche]:.3f} m2")
    raiz = Path(__file__).resolve().parents[1]
    shutil.copytree(raiz / "template/constant", caso / "constant", dirs_exist_ok=True)
    (caso / "0").mkdir(exist_ok=True)
    (caso / "system").mkdir(exist_ok=True)
    for campo in DIMS:
        (caso / "0" / campo).write_text(texto_campo(campo, configuracion, areas))
    (caso / "0/phi").write_text(texto_phi())
    for fichero in ("fvSchemes", "fvSolution"):
        shutil.copy(raiz / "template/system" / fichero, caso / "system" / fichero)
    (caso / "system/decomposeParDict").write_text(
        cabecera("decomposeParDict") + f"numberOfSubdomains {nprocs};\nmethod scotch;\n"
    )
    (caso / "system/controlDict").write_text(texto_controldict(fin))
    (caso / "case.foam").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("configuracion", choices=["in", "out"])
    parser.add_argument("ruta")
    parser.add_argument("--nprocs", type=int, default=4)
    parser.add_argument("--mesh", default="mesh")
    parser.add_argument("--end", type=float, default=3600)
    args = parser.parse_args()
    make(args.configuracion, args.ruta, args.nprocs, args.mesh, args.end)
