"""Música de fondo sintetizada para el vídeo v0.2.0 (original, sin derechos).

Genera un colchón ambiental suave por síntesis aditiva en Python: cuatro
acordes (La menor – Fa mayor – Do mayor – Sol mayor) con parciales
sinusoidales, envolventes lentas de ataque y caída, y fundidos de
entrada y salida. Al ser composición y síntesis propias no hay autor
externo ni licencia que citar: la pieza es original de Reox Lab y de
dominio libre para este vídeo (véase README.md). Es la misma receta que
la música del túnel cuántico, con la duración ajustada a los 48 s del
vídeo v0.2.0.
"""

import wave

import numpy as np

# Parámetros de audio (fijos para todo el proyecto).
FRECUENCIA_MUESTREO_HZ = 44100  # Muestras por segundo (calidad CD).
DURACION_S = 48.0  # Debe cubrir todo el vídeo (48 s).
# Acordes en Hz (afinación temperada, A4 = 440 Hz): Am – F – C – G.
ACORDES_HZ = [
    (110.00, 130.81, 164.81),  # La menor: A2, C3, E3.
    (87.31, 110.00, 130.81),  # Fa mayor: F2, A2, C3.
    (130.81, 164.81, 196.00),  # Do mayor: C3, E3, G3.
    (98.00, 123.47, 146.83),  # Sol mayor: G2, B2, D3.
]
AMPLITUD_OBJETIVO = 0.15  # Amplitud RMS objetivo (mezcla baja, no tapa nada).


def sintetizar_colchon(duracion_s=DURACION_S,
                       frecuencia_muestreo_hz=FRECUENCIA_MUESTREO_HZ):
    """Sintetiza el colchón ambiental completo como array de muestras.

    Parámetros:
        duracion_s: duración total en segundos.
        frecuencia_muestreo_hz: frecuencia de muestreo en Hz.

    Devuelve:
        Array float64 con las muestras mono en el rango [-1, 1], con
        fundido de entrada de 2 s y de salida de 3 s.

    Lo no obvio: cada nota lleva su segundo parcial al 25 % de amplitud
    (timbre cálido) y un trémolo lento de 0,1 Hz (respiración del sonido);
    los acordes se solapan con fundidos cruzados de 0,5 s para que no
    haya cortes audibles entre acordes.
    """
    n_muestras = int(duracion_s * frecuencia_muestreo_hz)
    tiempo = np.arange(n_muestras) / frecuencia_muestreo_hz
    senal = np.zeros(n_muestras)
    duracion_acorde = duracion_s / len(ACORDES_HZ)
    solape_s = 0.5  # Solape entre acordes consecutivos, en s.
    for indice, acorde in enumerate(ACORDES_HZ):
        inicio = indice * duracion_acorde - (solape_s if indice else 0.0)
        fin = (indice + 1) * duracion_acorde + (solape_s if indice < 3 else 0.0)
        inicio = max(inicio, 0.0)
        fin = min(fin, duracion_s)
        mascara = (tiempo >= inicio) & (tiempo < fin)
        t_local = tiempo[mascara] - inicio
        duracion_local = fin - inicio
        # Envolvente: ataque lineal de 0,8 s y caída lineal de 0,8 s.
        envolvente = np.ones_like(t_local)
        ataque = t_local < 0.8
        envolvente[ataque] = t_local[ataque] / 0.8
        caida = t_local > duracion_local - 0.8
        envolvente[caida] = (duracion_local - t_local[caida]) / 0.8
        # Trémolo lento (0,1 Hz, ±15 %).
        tremolo = 1.0 + 0.15 * np.sin(2.0 * np.pi * 0.1 * t_local)
        for frecuencia in acorde:
            senal[mascara] += (np.sin(2.0 * np.pi * frecuencia * t_local)
                               + 0.25 * np.sin(2.0 * np.pi * 2.0 * frecuencia
                                               * t_local))
        senal[mascara] *= envolvente * tremolo / len(acorde)
    # Fundido global de entrada (2 s) y de salida (3 s).
    fundido_entrada = np.minimum(tiempo / 2.0, 1.0)
    fundido_salida = np.minimum((duracion_s - tiempo) / 3.0, 1.0)
    senal *= fundido_entrada * fundido_salida
    # Normalización a la amplitud objetivo (pico, para no saturar).
    pico = np.max(np.abs(senal))
    if pico > 0:
        senal *= AMPLITUD_OBJETIVO / pico
    return senal


def guardar_wav(ruta, senal, frecuencia_muestreo_hz=FRECUENCIA_MUESTREO_HZ):
    """Guarda una señal mono float en un archivo WAV de 16 bits.

    Parámetros:
        ruta: ruta del archivo WAV de salida.
        senal: array float con muestras en [-1, 1].
        frecuencia_muestreo_hz: frecuencia de muestreo en Hz.

    Devuelve:
        None. Escribe el archivo en disco.
    """
    muestras_16bit = np.clip(senal, -1.0, 1.0)
    muestras_16bit = (muestras_16bit * 32767).astype(np.int16)
    with wave.open(ruta, 'wb') as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(frecuencia_muestreo_hz)
        archivo.writeframes(muestras_16bit.tobytes())


if __name__ == '__main__':
    import sys
    ruta_salida = sys.argv[1] if len(sys.argv) > 1 else 'assets/musica.wav'
    guardar_wav(ruta_salida, sintetizar_colchon())
    print(f'Música sintetizada: {ruta_salida}')
