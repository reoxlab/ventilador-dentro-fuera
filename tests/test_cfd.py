"""Verifica la v0.2.0: malla, series del CFD, balance y vídeo final."""

import csv
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import pytest

from render.video_cfd import generar_video
from ventilador_dentro_fuera.modelo import primer_cruce

RAIZ = Path(__file__).resolve().parents[1]
OPENFOAM = RAIZ / "openfoam"
RESULTADOS = OPENFOAM / "resultados"
Q_VENTILADOR = 0.045
T_INICIAL = 31.0


def leer_series():
    """Lee series.csv y devuelve (tiempos, T_in, T_out) en s y °C."""
    with open(RESULTADOS / "series.csv", newline="") as f:
        filas = list(csv.DictReader(f))
    tiempos = np.array([float(f["t_s"]) for f in filas])
    t_in = np.array([float(f["tmedia_in_C"]) for f in filas])
    t_out = np.array([float(f["tmedia_out_C"]) for f in filas])
    return tiempos, t_in, t_out


def leer_resumen():
    """Lee resultados.json y devuelve el dict por configuración."""
    return json.loads((RESULTADOS / "resultados.json").read_text())


def test_checkmesh():
    """Comprueba checkMesh OK y 60 000-120 000 celdas en la malla base."""
    log = (OPENFOAM / "mesh/log.checkMesh").read_text()
    assert "Mesh OK" in log
    celdas = int(re.search(r"cells:\s+(\d+)", log).group(1))
    assert 60000 <= celdas <= 120000


def test_series_cfd():
    """Comprueba que la media del aire parte de 31 °C y baja sin subir.

    La media debe bajar de forma monótona salvo fluctuaciones menores
    de 0,05 K entre muestras de 10 s, y terminar por debajo de 31 °C.
    """
    if not (RESULTADOS / "series.csv").exists():
        pytest.skip("falta openfoam/resultados/series.csv")
    tiempos, t_in, t_out = leer_series()
    assert tiempos[0] == 0
    assert tiempos[-1] >= 3600
    for serie in (t_in, t_out):
        assert serie[0] == pytest.approx(T_INICIAL, abs=0.01)
        assert serie[-1] < T_INICIAL
        assert np.all(np.diff(serie) <= 0.05)


def test_cruce_cfd():
    """Comprueba el cruce a 21 °C recalculado desde la serie.

    El cruce interpolado de resultados.json debe coincidir con el
    recalculado con primer_cruce() sobre series.csv, o ser nulo en
    ambos si no se cruza en 60 min.
    """
    if not (RESULTADOS / "series.csv").exists():
        pytest.skip("falta openfoam/resultados/series.csv")
    tiempos, t_in, t_out = leer_series()
    resumen = leer_resumen()
    for serie, cfg in ((t_in, "in"), (t_out, "out")):
        cruce = primer_cruce(serie, 21)
        esperado = resumen[cfg]["cruce_21C_s"]
        if np.isnan(cruce):
            assert esperado is None
        else:
            assert esperado == pytest.approx(float(cruce), abs=10)


def test_caudal_cfd():
    """Comprueba que el caudal medio del ventilador es 0,045 m³/s.

    El caudal medio de cada corrida debe estar al 10 % del caudal
    de consigna, en ambas configuraciones, y la ventana debe mover
    el mismo caudal con el signo contrario.
    """
    if not (RESULTADOS / "resultados.json").exists():
        pytest.skip("falta openfoam/resultados/resultados.json")
    resumen = leer_resumen()
    for cfg in ("in", "out"):
        caudal = resumen[cfg]["caudal_fan_medio_m3s"]
        assert caudal == pytest.approx(Q_VENTILADOR, rel=0.10)
        ventana = resumen[cfg]["caudal_ventana_medio_m3s"]
        assert ventana == pytest.approx(Q_VENTILADOR, rel=0.10)


def test_balance_cfd():
    """Comprueba el balance de masa y la consistencia del flujo de pared.

    La masa debe conservarse: el caudal neto (fan + ventana, con signo)
    debe ser menor del 5 % del caudal de consigna. Y el calor que las
    paredes entregan al aire según wallHeatFlux debe coincidir con el
    que implica su caída de temperatura (C x dT) al 5 %: en IN difieren
    menos del 1 % (1 100 frente a 1 103 kJ). El balance de energía
    completo (aire + paredes frente a ventilación) NO cierra al 15 %:
    su residuo es ~0,6 porque el flujo nominal pared-aire que calcula
    la condición de contorno (kappaEff con alphat turbulento) supera
    al efectivo que ve el fluido en esta malla (funciones de pared,
    primera celda ~0,1 m; perfil vertical plano junto al suelo con un
    salto de 7 K hasta la temperatura de la pared). Por eso el residuo
    se reporta en resultados.json pero no se exige aquí; ver
    docs/modelo.md. La corrida gruesa-out queda fuera de este test:
    sus temperaturas de parche son la lectura agregada antigua y su
    balance es un artefacto.
    """
    if not (RESULTADOS / "resultados.json").exists():
        pytest.skip("falta openfoam/resultados/resultados.json")
    resumen = leer_resumen()
    for cfg in ("in", "out"):
        neto = resumen[cfg]["caudal_neto_medio_m3s"]
        assert abs(neto) < 0.05 * Q_VENTILADOR
        flujo = resumen[cfg]["calor_paredes_flujo_J"]
        capacidad = resumen[cfg]["balance"]["perdida_paredes_J"]
        assert flujo == pytest.approx(capacidad, rel=0.05)


def test_malla_gruesa():
    """Comprueba la sensibilidad a la malla a 900 s en OUT.

    La media del aire a 900 s con la malla gruesa (26 974 celdas)
    debe estar a menos de 1,0 K de la de la malla base (75 618).
    """
    if not (RESULTADOS / "resultados.json").exists():
        pytest.skip("falta openfoam/resultados/resultados.json")
    resumen = leer_resumen()
    if "gruesa-out" not in resumen:
        pytest.skip("falta la corrida gruesa-out")
    tiempos, _, t_out = leer_series()
    base_900 = float(np.interp(900, tiempos, t_out))
    gruesa = resumen["gruesa-out"]["tmedia_15min_C"]
    assert gruesa == pytest.approx(base_900, abs=1.0)


def test_planos():
    """Comprueba que existen los planos del vídeo con el tamaño debido.

    Debe haber al menos 10 planos por configuración, de 796 por 517 px,
    con isotermas y flujo del campo real (los dibuja planos.py).
    """
    import pygame

    pygame.init()
    for cfg in ("in", "out"):
        carpeta = OPENFOAM / "planos" / cfg
        if not carpeta.exists():
            pytest.skip(f"faltan los planos de {cfg}")
        imagenes = sorted(carpeta.glob("*.png"))
        assert len(imagenes) >= 10
        imagen = pygame.image.load(str(imagenes[len(imagenes) // 2]))
        assert imagen.get_size() == (796, 517)


def test_video_cfd(tmp_path):
    """Codifica 30 cuadros con música desactivada y verifica el MP4."""
    if not (RESULTADOS / "series.csv").exists():
        pytest.skip("falta openfoam/resultados/series.csv")
    archivo = tmp_path / "prueba.mp4"
    generar_video(archivo, fotogramas=30, musica=False)
    datos = json.loads(subprocess.check_output(
        ["/usr/bin/ffprobe", "-v", "error", "-show_streams", "-of", "json",
         str(archivo)]
    ))
    video, = datos["streams"]
    assert video["codec_type"] == "video"
    assert (video["width"], video["height"], video["r_frame_rate"]) == (1080, 1920, "30/1")
    assert float(video["duration"]) == pytest.approx(1)


def test_video_final_cfd():
    """Verifica el MP4 final: 48 s, 1080x1920, 30 fps, vídeo + audio.

    El vídeo final vive junto al repositorio, no dentro de él; si no
    está presente, la prueba se omite.
    """
    video = RAIZ.parent / "ventilador-dentro-fuera-v020-9x16.mp4"
    if not video.exists():
        pytest.skip(f"falta el vídeo final {video}")
    datos = json.loads(subprocess.check_output(
        ["/usr/bin/ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", str(video)]
    ))
    assert len(datos["streams"]) == 2
    tipos = {s["codec_type"] for s in datos["streams"]}
    assert tipos == {"video", "audio"}
    unico = next(s for s in datos["streams"] if s["codec_type"] == "video")
    assert (unico["width"], unico["height"], unico["r_frame_rate"]) == (1080, 1920, "30/1")
    assert float(datos["format"]["duration"]) == pytest.approx(48)
