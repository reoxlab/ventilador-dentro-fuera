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
    assert 420 <= primer_cruce(salida - entrada, 0) <= 600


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
    """Comprueba que las trayectorias cruzan las fronteras en el sentido correcto."""
    entrada, _, descarga = FLUJOS["IN"]
    reposicion, extraccion = FLUJOS["OUT"]
    assert entrada[0][0] < 0 < entrada[-1][0]
    assert descarga[0][0] < 1 < descarga[-1][0]
    assert reposicion[-1][0] < 1 < reposicion[0][0]
    assert extraccion[-1][0] < 0 < extraccion[0][0]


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
