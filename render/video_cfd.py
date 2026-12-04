"""Anima los resultados del CFD y envía RGB a ffmpeg en modo headless.

El vídeo v0.2.0 muestra el campo real de OpenFOAM: la carrera usa la
temperatura media del aire de cada corrida y el plano medio (isotermas
y líneas de flujo de la U simulada) del tiempo simulado más cercano.
La duración es de 48 s a 30 fps y 1080 por 1920 px, con música
sintetizada (assets/musica.wav) mezclada al final con ffmpeg.
"""

import argparse
import csv
import json
from functools import lru_cache
import os
from pathlib import Path
import subprocess

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from render.video_pygame import rotulo, texto

ANCHO, ALTO, FPS, DURACION = 1080, 1920, 30, 48
FONDO = "#131315"
DORADO = "#CCA757"
VINO = "#80001E"
BLANCO = "#F8F3EA"
SUAVE = "#BFBBC4"
AZUL = "#87C7FF"
NARANJA = "#FFA16A"
RAIZ = Path(__file__).resolve().parents[1]
DURACION_CARRERA = 22.0  # s de vídeo para 60 min simulados (de t=4 a t=26)


def cargar_datos():
    """Lee las series y el resumen del CFD.

    Devuelve (tiempos, t_in, t_out, resumen): tiempos en s, T media
    en °C de in y out, y el dict de resultados.json. Los ficheros
    viven en openfoam/resultados/ y los escribe extrae_resultados.py.
    """
    resultados = RAIZ / "openfoam/resultados"
    tiempos, t_in, t_out = [], [], []
    with open(resultados / "series.csv", newline="") as f:
        for fila in csv.DictReader(f):
            tiempos.append(float(fila["t_s"]))
            t_in.append(float(fila["tmedia_in_C"]))
            t_out.append(float(fila["tmedia_out_C"]))
    resumen = json.loads((resultados / "resultados.json").read_text())
    return np.array(tiempos), np.array(t_in), np.array(t_out), resumen


@lru_cache(maxsize=16)
def cargar_plano(configuracion, tiempo_s):
    """Devuelve la imagen del plano medio de una corrida y un tiempo.

    Parámetros: configuracion (str): 'in' u 'out'; tiempo_s (int):
    tiempo simulado en s (se redondea al múltiplo de 60 disponible).
    Devuelve (Surface): la imagen PNG de openfoam/planos/. La caché
    guarda las últimas 16 para no releer el disco en cada fotograma.
    """
    tiempo = int(round(tiempo_s / 60.0) * 60)
    ruta = RAIZ / "openfoam/planos" / configuracion / f"{tiempo}.png"
    return pygame.image.load(str(ruta))


def plano(lienzo, x, y, ancho, alto, configuracion, tiempo_s):
    """Dibuja el plano medio escalado a (x, y, ancho, alto) en px.

    Parámetros: lienzo (Surface): lienzo pygame; x, y, ancho, alto
    (int): rectángulo en px; configuracion (str): 'in' u 'out';
    tiempo_s (float): tiempo simulado en s. Devuelve None.
    """
    imagen = pygame.transform.smoothscale(
        cargar_plano(configuracion, tiempo_s), (ancho, alto)
    )
    lienzo.blit(imagen, (x, y))
    pygame.draw.rect(lienzo, "#E5D9CE", (x, y, ancho, alto), 4,
                     border_radius=8)


def temperatura_en(tiempos, serie, segundo):
    """Interpola la T media en un segundo simulado, en °C.

    Parámetros: tiempos (array): tiempos en s; serie (array): T en
    °C; segundo (float): tiempo simulado en s. Devuelve (float).
    """
    return float(np.interp(segundo, tiempos, serie))


def texto_cruce(resumen_cfg):
    """Devuelve el texto de llegada a 21 °C de una configuración.

    Parámetros: resumen_cfg (dict): resumen de 'in' o de 'out' en
    resultados.json. Si no hay cruce en 60 min, dice que no llega;
    si lo hay, da los minutos con un decimal. Devuelve (str).
    """
    cruce = resumen_cfg.get("cruce_21C_min")
    if cruce is None:
        return "no llega en 60 min"
    return f"≈{cruce:.1f} min"


def cabecera(lienzo):
    """Dibuja la cabecera REOX LAB con la línea dorada. Devuelve None."""
    texto(lienzo, "REOX LAB", 72, 83, 30, DORADO, True)
    pygame.draw.line(lienzo, DORADO, (72, 148), (1008, 148), 2)


def escena_portada(lienzo, t):
    """Dibuja la portada (0-4 s): pregunta y condiciones iniciales.

    Parámetros: lienzo (Surface); t (float): tiempo de vídeo en s.
    Devuelve None.
    """
    texto(lienzo, "¿Ventilador hacia", 72, 277, 81, DORADO, True)
    texto(lienzo, "adentro o hacia", 72, 383, 81, DORADO, True)
    texto(lienzo, "afuera?", 72, 489, 81, DORADO, True)
    texto(lienzo, "Cuarto a 31 °C  /  Exterior a 19 °C", 72, 680, 43)
    texto(lienzo, "Simulación CFD real con OpenFOAM", 72, 758, 36, AZUL, True)
    plano(lienzo, 142, 835, 796, 517, "in", 0)
    texto(lienzo, "Ventana abierta al otro lado", 72, 1420, 44)
    texto(lienzo, "¿Cuál llega primero a 21 °C?", 72, 1500, 44)


def escena_carrera(lienzo, t, tiempos, t_in, t_out, resumen):
    """Dibuja la carrera IN contra OUT (4-26 s de vídeo).

    Parámetros: lienzo (Surface); t (float): tiempo de vídeo en s;
    tiempos, t_in, t_out (array): series del CFD; resumen (dict):
    resumen de resultados.json. El reloj simula 60 min en 22 s de
    vídeo y cada panel muestra el plano del tiempo simulado más
    cercano con su temperatura media. Al final aparece el rótulo con
    el veredicto de la carrera. Devuelve None.
    """
    segundo = min(3600.0, (t - 4.0) / DURACION_CARRERA * 3600.0)
    minuto, resto = divmod(int(segundo), 60)
    texto(lienzo, f"{minuto:02d}:{resto:02d}", 72, 193, 107, DORADO, True)
    texto(lienzo, "MIN SIMULADOS", 485, 219, 35, SUAVE)
    texto(lienzo, "Meta 21 °C  /  Exterior 19 °C", 486, 273, 31, BLANCO)
    for i, (modo, titulo, acento, serie) in enumerate((
        ("in", "IN  /  HACIA ADENTRO", AZUL, t_in),
        ("out", "OUT  /  HACIA AFUERA", NARANJA, t_out),
    )):
        y = 330 + i * 600
        temperatura = temperatura_en(tiempos, serie, segundo)
        texto(lienzo, titulo, 72, y + 27, 43, acento, True)
        texto(lienzo, f"{temperatura:.1f} °C", 711, y, 67, BLANCO, True)
        plano(lienzo, 190, y + 100, 700, 454, modo, segundo)
    if segundo >= 3590:
        pygame.draw.rect(lienzo, VINO, (72, 1615, 936, 76), border_radius=14)
        dentro = "llega" if resumen["in"].get("cruce_21C_min") else "no llega"
        fuera = "llega" if resumen["out"].get("cruce_21C_min") else "no llega"
        if dentro == "no llega" and fuera == "no llega":
            mensaje = "Ninguno llega a 21 °C en 60 min"
        else:
            mensaje = f"IN {dentro} · OUT {fuera} a 21 °C"
        texto(lienzo, mensaje, 101, 1630, 37, BLANCO, True)
    texto(lienzo, "Temperatura media del aire · CFD real (OpenFOAM)",
          72, 1760, 32, SUAVE)


def escena_paredes(lienzo, resumen):
    """Dibuja la escena de las paredes (26-31 s de vídeo).

    Parámetros: lienzo (Surface); resumen (dict): resumen de
    resultados.json. Muestra el plano OUT a 15 min y explica que la
    masa térmica real (4,57 MJ/K, 127 veces Cm) frena el
    enfriamiento. Devuelve None.
    """
    texto(lienzo, "Las paredes mandan", 72, 280, 66, DORADO, True)
    plano(lienzo, 142, 420, 796, 517, "out", 900)
    pygame.draw.line(lienzo, NARANJA, (72, 1010), (200, 1010), 8)
    desfase = resumen["out"].get("desfase_aire_pared_K")
    if desfase is None:
        lineas = (
            "Paredes + cama: 4,57 MJ/K, 127 veces la masa",
            "del modelo reducido. El aire se queda",
            "por debajo de la pared: la pared devuelve calor",
            "y el enfriamiento se frena.",
        )
    else:
        lineas = (
            "Paredes + cama: 4,57 MJ/K, 127 veces la masa",
            "del modelo reducido. El aire se queda",
            f"por debajo de la pared ({abs(desfase):.1f} K): la pared",
            "devuelve calor y el enfriamiento se frena.",
        )
    for i, linea in enumerate(lineas):
        texto(lienzo, linea, 72, 1085 + 77 * i, 43)


def escena_recorrido(lienzo):
    """Dibuja la escena del recorrido del aire (31-36 s de vídeo).

    Parámetros: lienzo (Surface). Muestra el plano IN a 15 min y
    explica que el caudal es el mismo en ambas configuraciones:
    lo que cambia es el recorrido del aire, no el ventilador.
    Devuelve None.
    """
    texto(lienzo, "El mismo caudal,", 72, 280, 66, DORADO, True)
    texto(lienzo, "otro recorrido", 72, 360, 66, DORADO, True)
    plano(lienzo, 142, 500, 796, 517, "in", 900)
    pygame.draw.line(lienzo, AZUL, (72, 1090), (200, 1090), 8)
    for i, linea in enumerate((
        "Mismo ventilador, mismo caudal: 0,045 m³/s.",
        "Hacia adentro el chorro mezcla el cuarto;",
        "hacia afuera barre el aire caliente hacia",
        "la ventana. El caudal no explica la diferencia.",
    )):
        texto(lienzo, linea, 72, 1165 + 77 * i, 43)


def escena_estratificacion(lienzo, perfiles):
    """Dibuja la escena de estratificación (36-40 s de vídeo).

    Parámetros: lienzo (Surface); perfiles (dict): perfiles.json de
    planos.py, con la T media por bandas de 0,2 m. Dibuja las barras
    de temperatura por altura de OUT a 60 min (o al último tiempo)
    y explica que el techo casi no intercambia calor. Devuelve None.
    """
    texto(lienzo, "El aire caliente sube", 72, 280, 66, DORADO, True)
    datos = perfiles["out"]
    ultimo = max(datos, key=lambda k: int(k))
    banda = datos[ultimo]
    x0, y0, ancho = 142, 450, 796
    alto_banda = 38
    for i, temp in enumerate(banda):
        y = y0 + i * (alto_banda + 6)
        escala = float(np.clip((temp - 19) / 12, 0, 1))
        frio, caliente = pygame.Color("#174D83"), pygame.Color("#A32F3F")
        color = frio.lerp(caliente, escala)
        pygame.draw.rect(lienzo, color, (x0, y, ancho, alto_banda),
                         border_radius=6)
        texto(lienzo, f"{2.6 - i * 0.2:.1f} m  {temp:.1f} °C",
              x0 + 20, y + 4, 28, BLANCO, True)
    texto(lienzo, "Temperatura por altura, OUT", 72, 1010, 30, SUAVE)
    pygame.draw.line(lienzo, NARANJA, (72, 1090), (200, 1090), 8)
    for i, linea in enumerate((
        "Arriba queda el aire caliente: el techo casi",
        "no intercambia calor y el suelo recibe el",
        "aire frío. El cuarto se estratifica.",
    )):
        texto(lienzo, linea, 72, 1165 + 77 * i, 43)


def escena_cierre(lienzo, resumen):
    """Dibuja el cierre (40-48 s): veredicto, crédito y suscripción.

    Parámetros: lienzo (Surface); resumen (dict): resumen de
    resultados.json. Muestra la temperatura a 60 min y la llegada a
    21 °C de cada configuración según el CFD, el crédito
    «Modelado con OpenFOAM» y el lema con @reoxlab. Devuelve None.
    """
    dentro, fuera = resumen["in"], resumen["out"]
    cruce_in = dentro.get("cruce_21C_min")
    cruce_out = fuera.get("cruce_21C_min")
    if cruce_in is None and cruce_out is None:
        titulo = "Ninguno llega"
        lineas = (
            "El modelo reducido decía 17 y 41 min; el CFD, con",
            "paredes reales, no llega a 21 °C en 60 min.",
        )
    elif cruce_out is not None and cruce_in is None:
        titulo = "OUT gana"
        lineas = (
            f"El modelo reducido decía 17 min para OUT; el CFD dice",
            f"≈{cruce_out:.0f} min. IN no llega en 60 min.",
        )
    elif cruce_in is not None and cruce_out is None:
        titulo = "IN gana"
        lineas = (
            f"El modelo reducido decía 41 min para IN; el CFD dice",
            f"≈{cruce_in:.0f} min. OUT no llega en 60 min.",
        )
    else:
        titulo = "OUT gana" if cruce_out <= cruce_in else "IN gana"
        lineas = (
            f"El modelo reducido decía 17 y 41 min; el CFD dice",
            f"≈{cruce_out:.0f} y ≈{cruce_in:.0f} min.",
        )
    texto(lienzo, titulo, 72, 280, 100, DORADO, True)
    texto(lienzo, "Temperatura media a 60 min (CFD)", 72, 430, 43)
    for y, etiqueta, color, cfg in (
        (600, "HACIA AFUERA", NARANJA, fuera),
        (960, "HACIA ADENTRO", AZUL, dentro),
    ):
        pygame.draw.rect(lienzo, "#24232A", (72, y, 936, 298), border_radius=24)
        texto(lienzo, etiqueta, 112, y + 38, 36, color, True)
        texto(lienzo, f"{cfg['tmedia_final_C']:.1f} °C", 108, y + 99, 116,
              BLANCO, True)
        texto(lienzo, f"a 21 °C: {texto_cruce(cfg)}", 112, y + 235, 36, SUAVE)
    texto(lienzo, lineas[0], 72, 1330, 34, SUAVE)
    texto(lienzo, lineas[1], 72, 1380, 34, SUAVE)
    texto(lienzo, "Ciencia y tecnología sin humo", 72, 1560, 48, DORADO, True)
    texto(lienzo, "@reoxlab", 72, 1655, 40, BLANCO, True)
    texto(lienzo, "Modelado con OpenFOAM", 72, 1740, 28, SUAVE)


def fotograma(lienzo, t, datos):
    """Dibuja una escena en t segundos de vídeo y devuelve None.

    Parámetros: lienzo (Surface); t (float): tiempo de vídeo en s;
    datos (tuple): (tiempos, t_in, t_out, resumen, perfiles) del
    CFD. Portada 0-4 s, carrera 4-26 s, explicación 26-40 s (tres
    escenas) y cierre 40-48 s.
    """
    tiempos, t_in, t_out, resumen, perfiles = datos
    lienzo.fill(FONDO)
    cabecera(lienzo)
    if t < 4:
        escena_portada(lienzo, t)
    elif t < 26:
        escena_carrera(lienzo, t, tiempos, t_in, t_out, resumen)
    elif t < 31:
        escena_paredes(lienzo, resumen)
    elif t < 36:
        escena_recorrido(lienzo)
    elif t < 40:
        escena_estratificacion(lienzo, perfiles)
    else:
        escena_cierre(lienzo, resumen)


def generar_video(salida, fotogramas=None, musica=True):
    """Escribe el MP4 con música y devuelve None.

    Parámetros: salida (Path): ruta del MP4 final; fotogramas (int):
    limita la cantidad para pruebas (None = vídeo completo);
    musica (bool): mezcla assets/musica.wav si existe. El formato
    es 1080 × 1920 px y 30 fps. ffmpeg recibe RGB por tubería para
    el vídeo sin audio y luego se mezcla el audio con -shortest.
    Devuelve None.
    """
    pygame.font.init()
    lienzo = pygame.Surface((ANCHO, ALTO))
    tiempos, t_in, t_out, resumen = cargar_datos()
    perfiles = json.loads((RAIZ / "openfoam/planos/perfiles.json").read_text())
    datos = (tiempos, t_in, t_out, resumen, perfiles)
    total = DURACION * FPS if fotogramas is None else fotogramas
    temporal = Path(str(salida) + ".sin-audio.mp4")
    comando = [
        "/usr/bin/ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{ANCHO}x{ALTO}", "-r", str(FPS),
        "-i", "-", "-an", "-c:v", "libx264", "-threads", "4",
        "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(temporal),
    ]
    with subprocess.Popen(comando, stdin=subprocess.PIPE) as proceso:
        for i in range(total):
            fotograma(lienzo, i / FPS, datos)
            proceso.stdin.write(pygame.image.tobytes(lienzo, "RGB"))
        proceso.stdin.close()
        if proceso.wait():
            raise subprocess.CalledProcessError(proceso.returncode, comando)
    audio = RAIZ / "assets/musica.wav"
    if musica and audio.exists() and fotogramas is None:
        comando_audio = [
            "/usr/bin/ffmpeg", "-y", "-loglevel", "error",
            "-i", str(temporal), "-i", str(audio),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-shortest", str(salida),
        ]
        resultado = subprocess.run(comando_audio)
        if resultado.returncode:
            raise subprocess.CalledProcessError(resultado.returncode, comando_audio)
        temporal.unlink()
    else:
        temporal.replace(salida)


def main():
    """Lee la ruta de salida de la CLI y genera el vídeo completo.

    La ruta se recibe como único argumento posicional. El vídeo es
    un MP4 H.264 con audio AAC, de 1080 × 1920 px, 30 fps y 48 s.
    Devuelve None.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    generar_video(parser.parse_args().salida)


if __name__ == "__main__":
    main()
