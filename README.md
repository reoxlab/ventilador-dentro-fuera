# Ventilador dentro-fuera · Reox Lab

Dos cuartos parten de 31 °C, con aire exterior a 19 °C y la ventana opuesta abierta. En el modelo ajustado, la extracción llega a 21 °C en 16:58 min simulados y la impulsión en 41:31 min. Versión v0.1.2: el flujo se ve moviéndose — líneas de corriente gruesas con contorno, puntas de flecha y partículas animadas (ver docs/modelo.md). Sin cambios en el modelo: re-ajuste con margen de cruce de la v0.1.1. El [balance y la calibración](docs/modelo.md) incluyen los residuos, las unidades y el alcance de las flechas.

## Ejecutar en Magi

Desde el directorio del repositorio:

```bash
/home/rixuko/venvs/autodromo/bin/python -m pytest
PYTHONPATH=src /home/rixuko/venvs/autodromo/bin/python scripts/calibrar.py
PYTHONPATH=src /home/rixuko/venvs/autodromo/bin/python render/video_pygame.py ../ventilador-dentro-fuera-v012-9x16.mp4
```

Se usa Pygame sin pantalla para animar el corte del cuarto y ffmpeg para codificar RGB por tubería como MP4 H.264 sin audio. El vídeo completo dura 44 s, con 1080 × 1920 px y 30 fps. La prueba de vídeo codifica un tramo de 1 s y verifica formato, duración, cadencia y ausencia de audio con ffprobe; `test_video_final` verifica el MP4 final con ffprobe (44 s, 1080 × 1920, 30 fps, sin audio).
