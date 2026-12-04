"""Verifica balances, objetivos del ajuste, direcciones y codificación."""

import json
import subprocess

import numpy as np
import pytest

from render.video_pygame import (
    AZUL,
    FLUJOS,
    NARANJA,
    PARTICULAS_POR_RUTA,
    RADIO_PARTICULA,
    VELOCIDAD_FLUJO,
    color_flujo,
    cuarto,
    distancia_a_ruta,
    es_debil,
    generar_video,
    posiciones_particulas,
    puntos_px,
)
from ventilador_dentro_fuera.modelo import (
    AJUSTE, C_AIRE, T_EXTERIOR, primer_cruce, simular,
)


def test_balance():
    """Comprueba que energía interna más calor exportado permanece constante."""
    for aire, masa, calor in (serie.T for serie in simular(AJUSTE)):
        energia = C_AIRE * (aire - aire[0]) + AJUSTE.capacidad_masa * (masa - masa[0]) + calor
        np.testing.assert_allclose(energia, 0, atol=1e-6)


def test_temperaturas():
    """Comprueba condiciones en °C y aproximación al exterior tras 4 h."""
    assert T_EXTERIOR == 19
    for serie in simular(AJUSTE, 14400):
        np.testing.assert_array_equal(serie[0, :2], [31, 31])
        np.testing.assert_allclose(serie[-1, :2], 19, atol=.06)


def test_cruce():
    """Comprueba el primer adelanto de OUT entre 7 y 10 min simulados."""
    entrada, salida = (serie[:, 0] for serie in simular(AJUSTE))
    cruce = primer_cruce(salida - entrada, 0)
    assert 420 <= cruce <= 600
    # Margen de la v0.1.1 (M1): al menos 30 s antes del límite de 600 s.
    assert cruce <= 570


def test_meta():
    """Comprueba los tiempos interpolados a 21 °C con tolerancia en min."""
    entrada, salida = (serie[:, 0] for serie in simular(AJUSTE))
    assert primer_cruce(entrada, 21) / 60 == pytest.approx(42, abs=5)
    assert primer_cruce(salida, 21) / 60 == pytest.approx(17, abs=3)


def test_puntos():
    """Verifica las temperaturas con tolerancia explícita en °C."""
    entrada, salida = (serie[:, 0] for serie in simular(AJUSTE))
    for valor, objetivo, tolerancia in (
        (entrada[417], 27.7, 1.5), (entrada[1068], 23.5, 1),
        (salida[417], 29.4, 1.5), (salida[636], 24.8, 1.5),
        (entrada[2508], 21.0, .5), (salida[2508], 19.3, .5),
    ):
        assert valor == pytest.approx(objetivo, abs=tolerancia)


def test_flechas():
    """Comprueba que las trayectorias cruzan las fronteras en el sentido correcto.

    Cubre IN, OUT y ALTO: la recirculación de IN permanece dentro del
    cuarto y la descarga de IN es la tercera trayectoria, fina y gris en
    el render; la salida de ALTO cruza por arriba, cerca del techo.
    Desde la v0.1.2 hay más líneas por modo: dos bucles de
    recirculación y una segunda entrada en IN, dos chorros de
    reposición y un barrido hacia el ventilador en OUT, y una segunda
    salida alta en ALTO.
    """
    entrada, recirculacion, descarga = FLUJOS["IN"][:3]
    reposicion, extraccion = FLUJOS["OUT"][:2]
    entrada_alto, salida_alto = FLUJOS["ALTO"][:2]
    assert entrada[0][0] < 0 < entrada[-1][0]
    assert descarga[0][0] < 1 < descarga[-1][0]
    assert reposicion[-1][0] < 1 < reposicion[0][0]
    assert extraccion[-1][0] < 0 < extraccion[0][0]
    assert all(0 < x < 1 and 0 < y < 1 for x, y in recirculacion)
    assert recirculacion[-1][0] < recirculacion[0][0]
    assert len(FLUJOS["IN"]) == 5
    assert len(FLUJOS["OUT"]) == 4
    assert len(FLUJOS["ALTO"]) == 3
    assert entrada_alto[0][0] > 1 > entrada_alto[-1][0]
    assert salida_alto[0][0] > 0 > salida_alto[-1][0]
    assert salida_alto[-1][1] < 0.3
    recirculacion_alta = FLUJOS["IN"][3]
    assert all(0 < x < 1 and 0 < y < 1 for x, y in recirculacion_alta)
    assert recirculacion_alta[-1][0] < recirculacion_alta[0][0]
    entrada_alta = FLUJOS["IN"][4]
    assert entrada_alta[0][0] < 0 < entrada_alta[-1][0]
    reposicion_alta = FLUJOS["OUT"][2]
    assert reposicion_alta[0][0] > 1 > reposicion_alta[-1][0]
    barrido = FLUJOS["OUT"][3]
    assert all(0 < x < 1 and 0 < y < 1 for x, y in barrido)
    assert barrido[-1][0] < 0.3
    salida_alta_extra = FLUJOS["ALTO"][2]
    assert salida_alta_extra[0][0] > 0 > salida_alta_extra[-1][0]
    assert salida_alta_extra[-1][1] < 0.3


def test_flujo_animado():
    """Comprueba que el flujo se ve: líneas gruesas y partículas que se mueven.

    Las partículas son al menos 3 por ruta y de radio visible, avanzan
    con el tiempo de vídeo y caen siempre sobre su ruta; la descarga
    débil de IN lleva menos partículas. El aire fresco es azul y el
    caliente que sale es naranja. Además, un fotograma parado del
    cuarto contiene cientos de píxeles de flujo azul y naranja, así
    que el recorrido se distingue sin necesidad de movimiento.
    """
    import pygame

    assert PARTICULAS_POR_RUTA >= 3
    assert RADIO_PARTICULA >= 9
    assert VELOCIDAD_FLUJO > 0
    assert es_debil("IN", 2)
    assert not es_debil("IN", 0)
    assert not es_debil("OUT", 1)
    assert color_flujo("OUT", 0) == AZUL
    assert color_flujo("OUT", 1) == NARANJA
    assert color_flujo("IN", 0) == AZUL
    for modo, rutas in FLUJOS.items():
        for indice, ruta in enumerate(rutas):
            puntos = puntos_px(ruta, 142, 500, 796, 382)
            assert len(puntos) == len(ruta)
            cantidad = 2 if es_debil(modo, indice) else PARTICULAS_POR_RUTA
            antes = posiciones_particulas(puntos, 8.0, cantidad, VELOCIDAD_FLUJO)
            despues = posiciones_particulas(puntos, 8.5, cantidad, VELOCIDAD_FLUJO)
            assert len(antes) == cantidad
            assert antes != despues
            for posicion in antes:
                assert distancia_a_ruta(posicion, puntos) < 2.0
    pygame.font.init()
    lienzo = pygame.Surface((1080, 1920))
    cuarto(lienzo, 500, 25, "OUT", 8.0, 382)
    pixeles = np.array(pygame.surfarray.pixels3d(lienzo)[142:938, 500:882])
    azul = np.count_nonzero(np.all(pixeles == np.array([135, 199, 255]), axis=2))
    naranja = np.count_nonzero(np.all(pixeles == np.array([255, 161, 106]), axis=2))
    assert azul > 300
    assert naranja > 300


def test_video_final():
    """Verifica el MP4 final con ffprobe: 44 s, 1080x1920, 30 fps, sin audio.

    El vídeo final vive junto al repositorio, no dentro de él; si no está
    presente (por ejemplo, en una copia sin el render), la prueba se omite.
    """
    from pathlib import Path

    video = Path(__file__).resolve().parent.parent.parent / "ventilador-dentro-fuera-v012-9x16.mp4"
    if not video.exists():
        pytest.skip(f"falta el vídeo final {video}")
    datos = json.loads(subprocess.check_output(
        ["/usr/bin/ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", str(video)]
    ))
    assert len(datos["streams"]) == 1
    unico, = datos["streams"]
    assert unico["codec_type"] == "video"
    assert (unico["width"], unico["height"], unico["r_frame_rate"]) == (1080, 1920, "30/1")
    assert float(datos["format"]["duration"]) == pytest.approx(44)


def test_video(tmp_path):
    """Codifica 30 cuadros en tmp_path y verifica tamaño, cadencia y duración."""
    archivo = tmp_path / "prueba.mp4"
    generar_video(archivo, fotogramas=30)
    datos = json.loads(subprocess.check_output(
        ["/usr/bin/ffprobe", "-v", "error", "-show_streams", "-of", "json", str(archivo)]
    ))
    video, = datos["streams"]
    assert video["codec_type"] == "video"
    assert (video["width"], video["height"], video["r_frame_rate"]) == (1080, 1920, "30/1")
    assert float(video["duration"]) == pytest.approx(1)
