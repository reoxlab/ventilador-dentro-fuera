# Ventilador dentro-fuera · Reox Lab

Dos cuartos parten de 31 °C, con aire exterior a 19 °C y la ventana
opuesta abierta. El ventilador ocupa una abertura en una pared corta
(0,5 por 0,5 m) y mueve el mismo caudal en ambas configuraciones
(0,045 m³/s, ≈ 160 m³/h): hacia adentro sopla aire fresco y hacia
afuera extrae aire caliente. La pregunta es cuánto tarda el aire de
cada cuarto en llegar a 21 °C.

**Veredicto de la v0.2.0 (CFD real con OpenFOAM): ninguno llega a 21 °C
en 60 minutos.** A 60 min, OUT queda en 25,85 °C e IN en 25,92 °C:
OUT sigue ganando, pero solo por 0,07 K, no por los 24 minutos que
decía el modelo reducido. La ventaja de ventilación de OUT es real
(evacuó 1 172 kJ frente a 491 kJ de IN), pero las paredes devuelven
~1,4 MJ en ambos casos y el enfriamiento se frena a los 15 min.

El [balance y la calibración del modelo reducido](docs/modelo.md)
decían OUT 16:58 min e IN 41:31 min, con paredes y muebles de
36 000 J/K. El CFD, con paredes reales de 4,57 MJ/K (127 veces más),
corrige ambos números: el aire se queda anclado a las paredes
(~4,8 K por debajo de ellas a 60 min) y el enfriamiento se frena.

**Modelado con OpenFOAM.**

## El escenario

Cuarto de 4,0 por 3,0 por 2,6 m (31,2 m³), con una cama de 1,9 por 0,9
por 0,45 m que desvía el flujo. Ventilador en una pared corta,
ventana opuesta de 0,6 por 0,9 m. Aire y paredes parten de 31 °C;
exterior a 19 °C. Sin climatización, sin cargas internas y sin
conducción al exterior (el mismo alcance del modelo reducido).

## El modelo

**Modelado con OpenFOAM** — CFD transitorio con OpenFOAM 13 (solver
modular `fluid`, equivalente a `buoyantPimpleFoam`): aire compresible
como gas perfecto (Cp 1005 J/kg·K, masa molar 28,96, mu 1,82e-5 Pa·s,
Pr 0,71), k-omega SST, malla multi-bloque de 75 618 celdas
hexaédricas, flotación con g = (0, 0, −9,81) m/s². Paredes, suelo,
techo y cama con masa térmica concentrada (`lumpedMassTemperature`
parcheada, ver `openfoam/lib/README.md`): muro efectivo de yeso de
0,02 m más 0,04 m de ladrillo (penetración térmica en 1 h),
rho = 1500 kg/m³, Cv = 840 J/kg/K; cama de colchón y madera. Paso de
tiempo ajustable a maxCo 4 y maxDeltaT 0,5 s. La media volumétrica
del aire se registra cada 10 s y el plano medio (y = 1,5 m) con T y U
cada 60 s; de él salen las isotermas y las líneas de flujo del vídeo.

Ecuaciones (por unidad de masa, aire como gas perfecto):

- Continuidad: ∂rho/∂t + ∇·(rho·U) = 0.
- Cantidad de movimiento: ∂(rho·U)/∂t + ∇·(rho·U·U) = −∇p_rgh − rho·g + ∇·tau,
  con p_rgh = p − rho·g·h (h = altura) y la flotación en el término hidrostático.
- Energía (entalpía sensible h = Cp·(T − 292,15 K), K = 0,5·|U|²):
  ∂(rho·h)/∂t + ∇·(rho·U·h) + ∂(rho·K)/∂t + ∇·(rho·U·K) − ∂p/∂t = ∇·(alpha_eff·∇h).
- Paredes: dTw/dt = Qb/(rho·Cv·V), con Qb el calor que le entrega el
  aire a cada parche y V = área por espesor efectivo.

## Resultados (CFD)

Temperatura media volumétrica del aire, de 31 °C inicial, con
exterior a 19 °C y el mismo caudal (0,045 m³/s) en ambas
configuraciones:

| tiempo | IN | OUT |
|---|---:|---:|
| 5 min | 27,59 °C | 27,47 °C |
| 15 min | 26,31 °C | 26,28 °C |
| 30 min | 26,04 °C | 25,98 °C |
| 60 min | 25,92 °C | 25,85 °C |

Ninguna configuración llega a 21 °C en 60 min. OUT queda siempre
por debajo de IN, por 0,03–0,12 K. La ventilación evacua 1 172 kJ
en OUT frente a 491 kJ en IN (OUT extrae aire del cuarto a ~26 °C;
IN saca el aire frío que acaba de entrar, a ~22 °C), pero las
paredes devuelven 1 420 kJ (OUT) y 1 357 kJ (IN), así que el aire
pierde casi lo mismo en ambos casos (184 y 182 kJ). Las paredes
terminan a 30,2–31,0 °C (suelo el más frío, techo casi sin cambiar,
por la estratificación). Caudales medios: 0,045–0,046 m³/s, con
caudal neto −0,000 m³/s (masa conservada). Sensibilidad de malla:
la malla gruesa (26 974 celdas) da OUT a 15 min en 25,79 °C, 0,49 K
por debajo de la base (26,28 °C), dentro de la tolerancia de 1,0 K.

Limitación conocida: el balance de energía completo no cierra al
15 % (residuo 0,68 en IN y 0,27 en OUT) porque el flujo nominal
pared-aire de la condición de contorno supera al efectivo que ve el
fluido en esta malla (funciones de pared, primera celda ~0,1 m).
El veredicto no depende de ello: con más acoplamiento el aire se
enfriaría aún más despacio. Detalle y evidencia en
[docs/modelo.md](docs/modelo.md).

## Lo que esto NO dice

- **El caudal es el mismo en ambas configuraciones**: lo que cambia
  es el recorrido del aire, no el ventilador. La diferencia entre IN
  y OUT es mezcla y estratificación, no caudal.
- **Sin pérdida por conducción al exterior**: las paredes solo
  intercambian calor con el aire. Con pérdida exterior el cuarto se
  enfriaría algo más rápido; la sensibilidad está en docs/modelo.md.
- **Sin humedad ni radiación**: aire seco, sin radiación solar ni
  cargas internas. Una hora no dice nada de la factura: no hay
  climatización funcionando durante la simulación.
- **La capa límite se resuelve con funciones de pared** (k-omega SST
  con celdas de ~0,07 m): el acoplamiento aire-pared efectivo es del
  orden de 70 W/K, no una medición de laboratorio.

## Cómo correrlo

```bash
source /opt/openfoam13/etc/bashrc
cd openfoam
./Allrun both 4   # in y out, 0-3600 s en tramos de 900 s, 4 procs
python3 scripts/extrae_resultados.py runs resultados
python3 scripts/planos.py runs planos
PYTHONPATH=.:src /home/rixuko/venvs/autodromo/bin/python render/video_cfd.py ../ventilador-dentro-fuera-v020-9x16.mp4
```

`./Allrun --setup-only in|out|both [nProcs]` prepara la malla y la
corrida sin resolver. `./Allclean` borra la malla y las corridas.
La librería parcheada `lumpedMassTemperatureRixuko` se compila con
`wmake libso` en `openfoam/lib/lumpedMassTemperatureRixuko/` (ver
`openfoam/lib/README.md`).

El vídeo dura 48 s, con 1080 × 1920 px y 30 fps, con música
sintetizada original de Reox Lab (ver abajo). La prueba de vídeo
codifica un tramo de 1 s y verifica formato, duración, cadencia y
audio con ffprobe; `test_video_final_cfd` verifica el MP4 final
(48 s, 1080 × 1920, 30 fps, vídeo + audio).

## Archivos

```text
openfoam/
  scripts/geometria.py      geometría del cuarto y parches
  scripts/make_mesh.py      malla multi-bloque (blockMesh + checkMesh)
  scripts/make_case.py      casos in y out (0/, system/, constant/)
  scripts/extrae_resultados.py  series, cruces y balance de energía
  scripts/planos.py         isotermas y líneas de flujo del plano medio
  template/                 constant/ y system/ de OpenFOAM 13
  lib/                      lumpedMassTemperatureRixuko (parche OF13)
  Allrun / Allclean         corridas en tramos de 900 s
src/ventilador_dentro_fuera/
  modelo.py                 modelo reducido de dos nodos (v0.1.2)
  musica.py                 música sintetizada (colchón ambiental, 48 s)
render/video_cfd.py         animación del CFD (48 s, 1080x1920)
assets/musica.wav           música generada por el proyecto
docs/modelo.md              balance, calibración y CFD (método y veredicto)
```

- Música: colchón ambiental original, sintetizado en Python por el
  propio proyecto (`src/ventilador_dentro_fuera/musica.py`): acordes
  La menor – Fa mayor – Do mayor – Sol mayor con parciales
  sinusoidales y fundidos. Al ser composición y síntesis propias no
  tiene autor externo ni licencia restrictiva: es música original de
  Reox Lab, libre para este vídeo. Sin voz ni narración.
- Python (modelo reducido, música y render) — https://www.python.org/
- OpenFOAM 13 — https://openfoam.org/
- El modelo reducido de la v0.1.2 sigue en `src/` y en
  `docs/modelo.md` como referencia: sus números (OUT 16:58 min,
  IN 41:31 min) quedan corregidos por el CFD en esta versión.
