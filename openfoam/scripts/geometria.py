"""Geometría compartida del cuarto para la malla y el caso OpenFOAM.

El cuarto mide 4,0 m (x) por 3,0 m (y) por 2,6 m (z). El ventilador ocupa
una abertura de 0,5 por 0,5 m en la pared corta de x = 0 (y 1,25-1,75 m,
z 1,05-1,55 m) y la ventana opuesta mide 0,6 por 0,9 m en x = 4 m
(y 1,2-1,8 m, z 0,85-1,75 m). La cama es un bloque sólido de 1,9 por 0,9
por 0,45 m apoyado en la pared de y = 0 (x 0,6-2,5 m).

La malla es multi-bloque con las mismas bandas en y y en z en las tres
losas de x, para que las caras entre losas coincidan y la malla sea
conforme. Las bandas incluyen los bordes de la cama, del ventilador y de
la ventana, así que cada abertura y cada cara de la cama es una cara
completa de bloque y puede llevar su propio parche.
"""

# Losas en x: (inicio, fin, celdas). La cama está en la losa central.
LOSAS_X = ((0.0, 0.6, 8), (0.6, 2.5, 26), (2.5, 4.0, 20))

# Cortes y celdas por banda en y. Las bandas finas de 0,05 m alinean los
# bordes del ventilador (1,25-1,75 m) con los de la ventana (1,2-1,8 m).
CORTES_Y = (0.0, 0.9, 1.2, 1.25, 1.75, 1.8, 3.0)
CELDAS_Y = (12, 4, 1, 7, 1, 16)

# Cortes y celdas por banda en z. La banda de 0-0,45 m es la altura de
# la cama; las demás alinean ventana (0,85-1,75 m) y ventilador
# (1,05-1,55 m).
CORTES_Z = (0.0, 0.45, 0.85, 1.05, 1.55, 1.75, 2.6)
CELDAS_Z = (6, 5, 3, 7, 3, 11)

# Índices de banda de la cama: losa central, banda y 0-0,9 m, banda z 0-0,45 m.
CAMA = (1, 0, 0)

# Parches en el orden en que se escriben en el blockMeshDict.
PARCHES = (
    "fan", "ventana", "paredX0", "paredX4", "paredY0", "paredY3",
    "suelo", "techo", "cama",
)

# Parches de pared con masa térmica concentrada (lumpedMassTemperature).
PAREDES = ("paredX0", "paredX4", "paredY0", "paredY3", "suelo", "techo")

# Banda y en z del ventilador (y 1,25-1,75 m, z 1,05-1,55 m).
VENTILADOR_Y = 3
VENTILADOR_Z = 3

# Bandas de la ventana (y 1,2-1,8 m, z 0,85-1,75 m).
VENTANA_Y = (2, 3, 4)
VENTANA_Z = (2, 3, 4)


def indice_vertice(ix, iy, iz):
    """Devuelve el índice del vértice (ix, iy, iz) en la lista global.

    Los parámetros son los índices de corte en x, y y z. La lista
    global recorre x, luego y, luego z, con 4 cortes en x y 7 en y y z.
    """
    return (ix * 7 + iy) * 7 + iz


def vertices():
    """Devuelve la lista de vértices (x, y, z) de la rejilla completa.

    Son 4 cortes en x por 7 en y por 7 en z, 196 vértices. Dos losas
    vecinas comparten los vértices del plano que las separa porque los
    cortes en y y en z son los mismos en las tres losas.
    """
    xs = [losa[0] for losa in LOSAS_X] + [LOSAS_X[-1][1]]
    puntos = []
    for x in xs:
        for y in CORTES_Y:
            for z in CORTES_Z:
                puntos.append((x, y, z))
    return puntos


def es_cama(ix, iy, iz):
    """Dice si el bloque (ix, iy, iz) es el hueco de la cama. Devuelve bool."""
    return (ix, iy, iz) == CAMA


def vertices_bloque(ix, iy, iz):
    """Devuelve los 8 vértices de un bloque en el orden de blockMesh.

    El orden es (x0y0z0, x1y0z0, x1y1z0, x0y1z0, x0y0z1, x1y0z1, x1y1z1,
    x0y1z1), con x0 < x1, y0 < y1 y z0 < z1 en los cortes del bloque.
    """
    def p(dx, dy, dz):
        """Devuelve el índice del vértice local (dx, dy, dz)."""
        return indice_vertice(ix + dx, iy + dy, iz + dz)
    return (
        p(0, 0, 0), p(1, 0, 0), p(1, 1, 0), p(0, 1, 0),
        p(0, 0, 1), p(1, 0, 1), p(1, 1, 1), p(0, 1, 1),
    )


def caras_bloque(ix, iy, iz):
    """Devuelve las 6 caras de un bloque como tuplas de índices de vértice.

    El orden es (xmin, xmax, ymin, ymax, zmin, zmax) y cada cara lista
    sus 4 vértices de modo que la normal apunte hacia fuera del bloque
    por la regla de la mano derecha.
    """
    # p(dx, dy, dz) devuelve el índice global del vértice local.
    def p(dx, dy, dz):
        """Devuelve el índice del vértice local (dx, dy, dz)."""
        return indice_vertice(ix + dx, iy + dy, iz + dz)
    return (
        (p(0, 0, 0), p(0, 0, 1), p(0, 1, 1), p(0, 1, 0)),
        (p(1, 0, 0), p(1, 1, 0), p(1, 1, 1), p(1, 0, 1)),
        (p(0, 0, 0), p(1, 0, 0), p(1, 0, 1), p(0, 0, 1)),
        (p(0, 1, 0), p(0, 1, 1), p(1, 1, 1), p(1, 1, 0)),
        (p(0, 0, 0), p(0, 1, 0), p(1, 1, 0), p(1, 0, 0)),
        (p(0, 0, 1), p(1, 0, 1), p(1, 1, 1), p(0, 1, 1)),
    )


def parche_cara(ix, iy, iz, direccion):
    """Devuelve el parche de una cara de bloque, o None si es interna.

    Los parámetros son los índices del bloque y la dirección (0 xmin,
    1 xmax, 2 ymin, 3 ymax, 4 zmin, 5 zmax). Las caras entre bloques
    vecinos son internas y no llevan parche; las caras del hueco de la
    cama llevan el parche cama y las de la frontera exterior, su parche.
    """
    if direccion == 0:
        if ix == 0:
            if iy == VENTILADOR_Y and iz == VENTILADOR_Z:
                return "fan"
            return "paredX0"
        if ix == 2 and iy == 0 and iz == 0:
            return "cama"
        return None
    if direccion == 1:
        if ix == 2:
            if iy in VENTANA_Y and iz in VENTANA_Z:
                return "ventana"
            return "paredX4"
        if ix == 0 and iy == 0 and iz == 0:
            return "cama"
        return None
    if direccion == 2:
        if iy == 0:
            return "paredY0"
        if ix == 1 and iy == 1 and iz == 0:
            return "cama"
        return None
    if direccion == 3:
        if iy == 5:
            return "paredY3"
        return None
    if direccion == 4:
        if iz == 0:
            return "suelo"
        if ix == 1 and iy == 0 and iz == 1:
            return "cama"
        return None
    if iz == 5:
        return "techo"
    return None


def area_cara(ix, iy, iz, direccion):
    """Devuelve el área en m² de una cara de bloque.

    Los parámetros son los índices del bloque y la dirección (igual que
    en parche_cara). El área es el producto de los anchos de banda de
    las dos direcciones tangenciales a la cara.
    """
    anchos_x = [losa[1] - losa[0] for losa in LOSAS_X]
    anchos_y = [CORTES_Y[i + 1] - CORTES_Y[i] for i in range(6)]
    anchos_z = [CORTES_Z[i + 1] - CORTES_Z[i] for i in range(6)]
    if direccion in (0, 1):
        return anchos_y[iy] * anchos_z[iz]
    if direccion in (2, 3):
        return anchos_x[ix] * anchos_z[iz]
    return anchos_x[ix] * anchos_y[iy]


def bloques_y_caras():
    """Devuelve los bloques y las caras de contorno con sus áreas.

    Devuelve (bloques, caras, areas), con bloques como lista de
    (vértices, (nx, ny, nz)), caras como dict parche -> lista de caras
    (tuplas de 4 índices) en orden determinista (losa, banda y, banda
    z) y areas como dict parche -> área total en m².
    """
    bloques = []
    caras = {parche: [] for parche in PARCHES}
    areas = {parche: 0.0 for parche in PARCHES}
    for ix in range(3):
        for iy in range(6):
            for iz in range(6):
                if es_cama(ix, iy, iz):
                    continue
                bloques.append((
                    vertices_bloque(ix, iy, iz),
                    (LOSAS_X[ix][2], CELDAS_Y[iy], CELDAS_Z[iz]),
                ))
                for direccion, cara in enumerate(caras_bloque(ix, iy, iz)):
                    parche = parche_cara(ix, iy, iz, direccion)
                    if parche is not None:
                        caras[parche].append(cara)
                        areas[parche] += area_cara(ix, iy, iz, direccion)
    return bloques, caras, areas


def numero_celdas():
    """Devuelve el número total de celdas de la malla, sin la cama.

    Es la suma de nx*ny*nz de cada bloque menos las del hueco de la
    cama, que no es un bloque. Se usa para comprobar que la malla cae
    en el intervalo de 60 000 a 120 000 celdas de la especificación.
    """
    total = 0
    for ix in range(3):
        for iy in range(6):
            for iz in range(6):
                if es_cama(ix, iy, iz):
                    continue
                total += LOSAS_X[ix][2] * CELDAS_Y[iy] * CELDAS_Z[iz]
    return total
