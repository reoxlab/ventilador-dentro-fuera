"""Verifica balances, objetivos del ajuste, direcciones y codificación."""

import json
import subprocess

import numpy as np
import pytest

from render.video_pygame import FLUJOS, generar_video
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
    """
    entrada, recirculacion, descarga = FLUJOS["IN"]
    reposicion, extraccion = FLUJOS["OUT"]
    entrada_alto, salida_alto = FLUJOS["ALTO"]
    assert entrada[0][0] < 0 < entrada[-1][0]
    assert descarga[0][0] < 1 < descarga[-1][0]
    assert reposicion[-1][0] < 1 < reposicion[0][0]
    assert extraccion[-1][0] < 0 < extraccion[0][0]
    assert all(0 < x < 1 and 0 < y < 1 for x, y in recirculacion)
    assert recirculacion[-1][0] < recirculacion[0][0]
    assert len(FLUJOS["IN"]) == 3
    assert entrada_alto[0][0] > 1 > entrada_alto[-1][0]
    assert salida_alto[0][0] > 0 > salida_alto[-1][0]
    assert salida_alto[-1][1] < 0.3


def test_video_final():
    """Verifica el MP4 final con ffprobe: 44 s, 1080x1920, 30 fps, sin audio.

    El vídeo final vive junto al repositorio, no dentro de él; si no está
    presente (por ejemplo, en una copia sin el render), la prueba se omite.
    """
    from pathlib import Path

    video = Path(__file__).resolve().parent.parent.parent / "ventilador-dentro-fuera-v011-9x16.mp4"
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
