"""Anima el balance térmico y envía RGB a ffmpeg en modo headless."""

import argparse
from functools import lru_cache
import math
import os
from pathlib import Path
import subprocess

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from ventilador_dentro_fuera.modelo import AJUSTE, primer_cruce, simular

ANCHO, ALTO, FPS, DURACION = 1080, 1920, 30, 44
FONDO = "#131315"
DORADO = "#CCA757"
VINO = "#80001E"
BLANCO = "#F8F3EA"
SUAVE = "#BFBBC4"
AZUL = "#87C7FF"
NARANJA = "#FFA16A"

# Grosor en px de la línea de corriente y de su contorno oscuro, radio en
# px de cada partícula, partículas por ruta y vueltas por segundo de vídeo.
GROSOR_FLUJO = 10
GROSOR_CONTORNO = 16
RADIO_PARTICULA = 11
PARTICULAS_POR_RUTA = 4
VELOCIDAD_FLUJO = 0.18

# Trayectorias en coordenadas normalizadas de pantalla, con y hacia abajo.
# IN: entrada por el ventilador, dos bucles de recirculación, descarga
# débil por la ventana y una segunda entrada paralela. OUT: reposición por
# la ventana (dos chorros), extracción por el ventilador y barrido del
# aire del cuarto hacia el ventilador. ALTO: entrada por la ventana y
# dos salidas altas por el ventilador.
FLUJOS = {
    "IN": (
        ((-.09, .49), (.30, .49), (.53, .60)),
        ((.53, .60), (.75, .54), (.81, .33), (.52, .23), (.29, .35)),
        ((.84, .49), (.96, .49), (1.09, .49)),
        ((.53, .58), (.72, .47), (.78, .30), (.50, .18), (.30, .30)),
        ((-.09, .42), (.28, .42), (.50, .52)),
    ),
    "OUT": (
        ((1.09, .49), (.79, .49), (.69, .61), (.35, .61), (.24, .49)),
        ((.24, .49), (-.09, .49)),
        ((1.09, .42), (.78, .42), (.66, .54), (.36, .54), (.26, .44)),
        ((.95, .56), (.60, .66), (.35, .66), (.24, .55)),
    ),
    "ALTO": (
        ((1.09, .49), (.75, .49), (.70, .61), (.38, .60)),
        ((.38, .60), (.28, .35), (.22, .19), (-.09, .19)),
        ((.45, .55), (.34, .32), (.26, .16), (-.09, .16)),
    ),
}


@lru_cache(maxsize=512)
def rotulo(cadena, tamano, color, negrita):
    """Devuelve una superficie de texto antialias en píxeles, con color CSS."""
    fuente = pygame.font.SysFont("dejavusans", tamano, bold=negrita)
    return fuente.render(cadena, True, color)


def texto(lienzo, cadena, x, y, tamano, color=BLANCO, negrita=False):
    """Dibuja texto en (x, y) en píxeles desde arriba a la izquierda. Devuelve None."""
    lienzo.blit(rotulo(cadena, tamano, color, negrita), (x, y))


def flecha(lienzo, inicio, final, color, grosor):
    """Traza una flecha perfilada con punta triangular. Coordenadas y grosor en px.

    La longitud se supone positiva. Devuelve None.
    """
    a, b = pygame.Vector2(inicio), pygame.Vector2(final)
    eje = (b - a).normalize()
    normal = pygame.Vector2(-eje.y, eje.x)
    base = b - eje * 21
    pygame.draw.line(lienzo, FONDO, a, base, grosor + 5)
    pygame.draw.line(lienzo, color, a, base, grosor)
    pygame.draw.polygon(lienzo, FONDO, (b + eje * 3, base + normal * 13, base - normal * 13))
    pygame.draw.polygon(lienzo, color, (b, base + normal * 9, base - normal * 9))


def es_debil(modo, indice):
    """Dice si una ruta es la descarga débil de IN. Devuelve un booleano.

    modo es "IN", "OUT" o "ALTO" e indice es la posición de la ruta en
    FLUJOS[modo]. Solo la tercera ruta de IN es débil: se dibuja más
    fina, más pálida y con menos partículas que las demás.
    """
    return modo == "IN" and indice == 2


def color_flujo(modo, indice):
    """Devuelve el color CSS de una ruta de flujo. Devuelve una cadena.

    modo es "IN", "OUT" o "ALTO" e indice es la posición de la ruta en
    FLUJOS[modo]. El aire fresco que entra es azul, el aire caliente
    que sale es naranja, la recirculación es blanca y la descarga
    débil de IN es gris suave.
    """
    if es_debil(modo, indice):
        return SUAVE
    if modo == "IN":
        return AZUL if indice in (0, 4) else BLANCO
    if modo == "OUT":
        return AZUL if indice in (0, 2) else NARANJA
    return AZUL if indice == 0 else NARANJA


def puntos_px(ruta, x, y, ancho, alto):
    """Convierte una ruta normalizada a píxeles de pantalla. Devuelve una lista.

    ruta es una tupla de puntos (x, y) en coordenadas normalizadas del
    cuarto; x, y, ancho y alto describen el rectángulo del cuarto en px.
    Devuelve una lista de Vector2 en píxeles.
    """
    return [pygame.Vector2(x + ancho * px, y + alto * py) for px, py in ruta]


def punto_en_ruta_px(puntos, u):
    """Devuelve el punto y la tangente unitaria en la fracción u de una ruta.

    puntos es una lista de Vector2 en píxeles y u es la fracción
    recorrida (0 al inicio, 1 al final; se recorta a ese intervalo).
    La tangente se calcula sobre el segmento que contiene a u, así que
    apunta en el sentido de la ruta. Devuelve (punto, tangente).
    """
    u = float(np.clip(u, 0, 1))
    longitudes = [0.0]
    for a, b in zip(puntos, puntos[1:]):
        longitudes.append(longitudes[-1] + (b - a).length())
    total = longitudes[-1]
    if total <= 0:
        return puntos[0], pygame.Vector2(1, 0)
    objetivo = u * total
    for i, (a, b) in enumerate(zip(puntos, puntos[1:])):
        tramo = longitudes[i + 1] - longitudes[i]
        if objetivo <= longitudes[i + 1] or i == len(puntos) - 2:
            fraccion = 0.0 if tramo <= 0 else (objetivo - longitudes[i]) / tramo
            tangente = (b - a).normalize() if tramo > 0 else pygame.Vector2(1, 0)
            return a.lerp(b, float(np.clip(fraccion, 0, 1))), tangente
    return puntos[-1], pygame.Vector2(1, 0)


def fracciones_particulas(tiempo, cantidad, velocidad):
    """Devuelve las fracciones de ruta de cada partícula. Devuelve una lista.

    tiempo es el tiempo en s de vídeo, cantidad es el número de
    partículas y velocidad son las vueltas completas por segundo de
    vídeo. Las partículas se reparten uniformes y avanzan con el
    tiempo; al llegar al final vuelven al inicio.
    """
    return [(k / cantidad + tiempo * velocidad) % 1 for k in range(cantidad)]


def posiciones_particulas(puntos, tiempo, cantidad, velocidad):
    """Devuelve las posiciones en px de las partículas sobre una ruta.

    puntos es una lista de Vector2 en píxeles, tiempo es el tiempo en s
    de vídeo, cantidad es el número de partículas y velocidad son las
    vueltas completas por segundo de vídeo. Devuelve una lista de
    Vector2, una por partícula, en el orden de fracciones_particulas.
    """
    return [
        punto_en_ruta_px(puntos, u)[0]
        for u in fracciones_particulas(tiempo, cantidad, velocidad)
    ]


def distancia_a_ruta(punto, puntos):
    """Devuelve la distancia en px de un punto a una polilínea. Devuelve un flotante.

    punto es un Vector2 en píxeles y puntos es una lista de Vector2 en
    píxeles que define la polilínea. La distancia es la menor distancia
    a cualquiera de sus segmentos.
    """
    mejor = float("inf")
    for a, b in zip(puntos, puntos[1:]):
        segmento = b - a
        largo2 = segmento.length_squared()
        fraccion = 0.0 if largo2 <= 0 else float(
            np.clip((punto - a).dot(segmento) / largo2, 0, 1)
        )
        mejor = min(mejor, (punto - a.lerp(b, fraccion)).length())
    return mejor


def dibujar_flujo(lienzo, x, y, ancho, alto, modo, tiempo):
    """Dibuja las líneas de corriente animadas de un modo. Devuelve None.

    x, y, ancho y alto describen el rectángulo del cuarto en px, modo
    es "IN", "OUT" o "ALTO" y tiempo es el tiempo en s de vídeo. Cada
    ruta se dibuja como un tubo grueso de color con contorno oscuro
    (visible sobre el fondo frío o caliente), con puntas de flecha a lo
    largo del recorrido y partículas brillantes con estela que avanzan
    por la ruta, para que el aire se vea moviéndose también en un
    fotograma parado. La descarga débil de IN se dibuja más fina y
    pálida, con menos partículas.
    """
    for indice, ruta in enumerate(FLUJOS[modo]):
        debil = es_debil(modo, indice)
        color = color_flujo(modo, indice)
        puntos = puntos_px(ruta, x, y, ancho, alto)
        grosor = 6 if debil else GROSOR_FLUJO
        pygame.draw.lines(lienzo, FONDO, False, puntos, GROSOR_CONTORNO if not debil else 10)
        pygame.draw.lines(lienzo, color, False, puntos, grosor)
        for u in ((0.55,) if debil else (0.30, 0.62, 0.88)):
            punto, tangente = punto_en_ruta_px(puntos, u)
            flecha(lienzo, punto - tangente * 36, punto, color, grosor)
        cantidad = 2 if debil else PARTICULAS_POR_RUTA
        radio = 8 if debil else RADIO_PARTICULA
        for u in fracciones_particulas(tiempo, cantidad, VELOCIDAD_FLUJO):
            for retroceso, radio_estela in ((0.035, 7), (0.07, 4)):
                estela, _ = punto_en_ruta_px(puntos, (u - retroceso) % 1)
                pygame.draw.circle(lienzo, color, estela, radio_estela if not debil else 3)
            posicion, _ = punto_en_ruta_px(puntos, u)
            pygame.draw.circle(lienzo, FONDO, posicion, radio + 4)
            pygame.draw.circle(lienzo, color, posicion, radio)
            pygame.draw.circle(lienzo, BLANCO, posicion, 5 if not debil else 3)


def cuarto(lienzo, y, temperatura, modo, tiempo, alto):
    """Dibuja el corte térmico y las corrientes animadas. Devuelve None.

    y y alto se expresan en px, temperatura en °C y tiempo en s de vídeo.
    El color de fondo representa la temperatura media del nodo de aire.
    """
    x, ancho = 142, 796
    escala = float(np.clip((temperatura - 19) / 12, 0, 1))
    frio, caliente = pygame.Color("#174D83"), pygame.Color("#A32F3F")
    pygame.draw.rect(lienzo, frio.lerp(caliente, escala), (x, y, ancho, alto), border_radius=12)
    pared = "#E5D9CE"
    pygame.draw.line(lienzo, pared, (x, y), (x + ancho, y), 6)
    pygame.draw.line(lienzo, pared, (x, y + alto), (x + ancho, y + alto), 8)
    for borde, abertura in ((x, .19 if modo == "ALTO" else .49), (x + ancho, .49)):
        centro = int(y + alto * abertura)
        pygame.draw.line(lienzo, pared, (borde, y), (borde, centro - 43), 6)
        pygame.draw.line(lienzo, pared, (borde, centro + 43), (borde, y + alto), 6)
    piso = y + alto
    pygame.draw.rect(lienzo, "#50313D", (x + 28, piso - 105, 70, 103), border_radius=4)
    pygame.draw.circle(lienzo, DORADO, (x + 83, piso - 55), 4)
    pygame.draw.rect(lienzo, "#35283F", (x + 270, piso - 62, 340, 62), border_radius=12)
    pygame.draw.rect(lienzo, "#926B9B", (x + 270, piso - 79, 340, 57), border_radius=12)
    pygame.draw.rect(lienzo, "#DAC3DD", (x + 281, piso - 75, 70, 28), border_radius=8)

    centro_fan = pygame.Vector2(x, y + alto * (.19 if modo == "ALTO" else .49))
    pygame.draw.circle(lienzo, FONDO, centro_fan, 38)
    pygame.draw.circle(lienzo, pared, centro_fan, 38, 4)
    for pala in range(3):
        angulo = tiempo * 9 + pala * math.tau / 3
        brazo = pygame.Vector2(math.cos(angulo), math.sin(angulo))
        pygame.draw.line(lienzo, SUAVE, centro_fan, centro_fan + brazo * 27, 10)
    pygame.draw.circle(lienzo, DORADO, centro_fan, 7)

    dibujar_flujo(lienzo, x, y, ancho, alto, modo, tiempo)


def fotograma(lienzo, t, series, cruce, llegadas):
    """Dibuja una escena en t segundos de vídeo y devuelve None.

    series contiene los arrays IN y OUT. cruce y llegadas se expresan en
    segundos simulados. El reloj de la carrera se interpola a 42 min.
    """
    lienzo.fill(FONDO)
    texto(lienzo, "REOX LAB", 72, 83, 30, DORADO, True)
    pygame.draw.line(lienzo, DORADO, (72, 148), (1008, 148), 2)
    if t < 4:
        texto(lienzo, "¿Ventilador hacia", 72, 277, 81, DORADO, True)
        texto(lienzo, "adentro o hacia", 72, 383, 81, DORADO, True)
        texto(lienzo, "afuera?", 72, 489, 81, DORADO, True)
        texto(lienzo, "Cuarto a 31 °C  /  Exterior a 19 °C", 72, 680, 43)
        texto(lienzo, "Ejemplo: hacia adentro", 72, 758, 36, AZUL, True)
        cuarto(lienzo, 835, 31, "IN", t, 470)
        texto(lienzo, "Ventana abierta al otro lado", 72, 1420, 44)
        texto(lienzo, "¿Cuál llega primero a 21 °C?", 72, 1500, 44)
    elif t < 22:
        segundo = min(2520, (t - 4) / 17.8 * 2520)
        minuto, resto = divmod(int(segundo), 60)
        texto(lienzo, f"{minuto:02d}:{resto:02d}", 72, 193, 107, DORADO, True)
        texto(lienzo, "MIN SIMULADOS", 485, 219, 35, SUAVE)
        texto(lienzo, "Meta 21 °C  /  Exterior 19 °C", 486, 273, 31, BLANCO)
        for i, (modo, titulo, acento) in enumerate((
            ("IN", "IN  /  HACIA ADENTRO", AZUL), ("OUT", "OUT  /  HACIA AFUERA", NARANJA)
        )):
            y = 370 + i * 603
            temperatura = np.interp(segundo, [int(segundo), int(segundo) + 1],
                                    series[i][int(segundo):int(segundo) + 2, 0])
            texto(lienzo, titulo, 72, y + 27, 43, acento, True)
            texto(lienzo, f"{temperatura:.1f} °C", 711, y, 67, BLANCO, True)
            cuarto(lienzo, y + 129, temperatura, modo, t, 382)
            texto(lienzo, "Ventana abierta", 726, y + 532, 24, SUAVE)
        if segundo >= cruce:
            pygame.draw.rect(lienzo, VINO, (72, 1615, 936, 76), border_radius=14)
            mensaje = "OUT toma la delantera" if segundo < llegadas[1] else "OUT llega primero a 21 °C"
            texto(lienzo, mensaje, 101, 1630, 37, BLANCO, True)
        texto(lienzo, "Temperatura media del aire · Flujo esquemático", 72, 1760, 32, SUAVE)
    elif t < 38:
        escenas = (
            ("OUT", "Extraer aire caliente", NARANJA, 25,
             ("Al expulsar aire baja la presión", "del cuarto. Por la ventana opuesta",
              "entra aire exterior a 19 °C.")),
            ("IN", "Mezclar aire y calor", AZUL, 23.5,
             ("Entra aire fresco por el ventilador.", "Parte se recircula y la salida es débil.",
              "Paredes y muebles devuelven calor.", "El enfriamiento se frena cerca de 23.5 °C.")),
            ("ALTO", "El aire caliente sube", NARANJA, 25,
             ("El aire caliente es menos denso.", "Si se puede, conviene extraerlo",
              "cerca del techo y dejar la ventana", "opuesta como entrada de aire fresco.")),
        )
        modo, titulo, acento, temperatura, lineas = escenas[min(2, int((t - 22) * 3 / 16))]
        texto(lienzo, titulo, 72, 280, 66, DORADO, True)
        cuarto(lienzo, 493, temperatura, modo, t, 496)
        texto(lienzo, "Flujo esquemático", 72, 1038, 30, SUAVE)
        pygame.draw.line(lienzo, acento, (72, 1150), (200, 1150), 8)
        for i, linea in enumerate(lineas):
            texto(lienzo, linea, 72, 1225 + 77 * i, 43)
    else:
        texto(lienzo, "OUT gana", 72, 280, 119, DORADO, True)
        texto(lienzo, "Tiempo simulado para llegar a 21 °C", 72, 472, 43)
        for y, indice, etiqueta, color in (
            (660, 1, "HACIA AFUERA", NARANJA), (1020, 0, "HACIA ADENTRO", AZUL)
        ):
            pygame.draw.rect(lienzo, "#24232A", (72, y, 936, 298), border_radius=24)
            texto(lienzo, etiqueta, 112, y + 38, 36, color, True)
            texto(lienzo, f"≈{llegadas[indice] / 60:.0f} min", 108, y + 99, 116, BLANCO, True)
        texto(lienzo, "Modelo ajustado a una simulación de referencia", 72, 1445, 34, SUAVE)
        texto(lienzo, "Ciencia y tecnología sin humo", 72, 1650, 48, DORADO, True)
        texto(lienzo, "@reoxlab", 72, 1745, 40, BLANCO, True)
        texto(lienzo, "Simulación: Python + Numba", 72, 1830, 28, SUAVE)


def generar_video(salida, fotogramas=None):
    """Escribe MP4 sin audio y devuelve None.

    salida es una ruta. fotogramas limita la cantidad para pruebas.
    El formato se conserva a 1080 × 1920 px y 30 fps. ffmpeg recibe RGB
    por tubería e informa sus errores por la salida de diagnóstico.
    """
    pygame.font.init()
    lienzo = pygame.Surface((ANCHO, ALTO))
    series = simular(AJUSTE)
    cruce = primer_cruce(series[1][:, 0] - series[0][:, 0], 0)
    llegadas = tuple(primer_cruce(serie[:, 0], 21) for serie in series)
    comando = [
        "/usr/bin/ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{ANCHO}x{ALTO}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-threads", "4", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(salida),
    ]
    with subprocess.Popen(comando, stdin=subprocess.PIPE) as proceso:
        for i in range(DURACION * FPS if fotogramas is None else fotogramas):
            fotograma(lienzo, i / FPS, series, cruce, llegadas)
            proceso.stdin.write(pygame.image.tobytes(lienzo, "RGB"))
        proceso.stdin.close()
        if proceso.wait():
            raise subprocess.CalledProcessError(proceso.returncode, comando)


def main():
    """Lee la ruta de salida de la CLI y genera el vídeo completo. Devuelve None.

    La ruta se recibe como único argumento posicional. El vídeo de salida
    es un MP4 H.264 sin audio, de 1080 × 1920 px, 30 fps y 44 s de
    duración (1320 fotogramas), con el modelo AJUSTE de modelo.py.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    generar_video(parser.parse_args().salida)


if __name__ == "__main__":
    main()
