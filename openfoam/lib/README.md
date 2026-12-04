# Librería parcheada `lumpedMassTemperatureRixuko`

Condición de contorno de masa térmica concentrada para las paredes del
cuarto, basada en la `lumpedMassTemperature` de OpenFOAM 13
(`src/ThermophysicalTransportModels/coupledThermophysicalTransportModels/
lumpedMassTemperature/`).

## Por qué existe este parche

La `lumpedMassTemperature` original tiene un bug en OpenFOAM 13 que
impide usarla en paralelo: sus constructores de copia hacen
`Q_(ptf.Q_)`, y el constructor de copia de `autoPtr` **transfiere** el
puntero (deja el original vacío). `decomposePar` construye el campo de
cada procesador a partir del original con ese constructor, así que
solo el primer procesador recibe `Q_`; al escribir los demás,
`write()` desreferencia `Q_()` vacío y aborta con:

```text
FOAM FATAL ERROR: object of type Function1 is not allocated
    lumpedMassTemperatureFvPatchScalarField::write
```

Incluso con `Q` omitida en el diccionario (la cabecera la declara
opcional con defecto 0) el fallo ocurre, porque el constructor sí
reserva un `ZeroConstant`, pero la copia lo roba igualmente.

## El parche (dos cambios)

1. **Constructores de copia: `Q_(ptf.Q_, false)`** — el segundo
   argumento `false` del constructor de copia de `autoPtr` clona el
   objeto en vez de transferirlo (`Function1::clone()`), así que el
   original conserva su `Q_` y cada copia tiene la suya.
2. **Tipo renombrado a `lumpedMassTemperatureRixuko`** (clase y
   `TypeName`) para no chocar con el registro de la clase original:
   la librería propia es la única que se carga (`libs` en el
   controlDict), la original no se carga nunca.

## Compilación

```bash
source /opt/openfoam13/etc/bashrc
cd openfoam/lib/lumpedMassTemperatureRixuko
wmake libso
```

Instala `liblumpedMassTemperatureRixuko.so` en `$FOAM_USER_LIBBIN`
(`/home/rixuko/OpenFOAM/rixuko-13/platforms/linux64GccDPInt32Opt/lib`).
Si se recompila OpenFOAM o cambia de máquina, hay que recompilarla.

## Uso

En `0/T`, por parche de pared:

```text
suelo
{
    type lumpedMassTemperatureRixuko;
    rho 1500;
    Cv 840;
    T 304.15;
    Q constant 0;
    volume 0.6174;
    value uniform 304.15;
}
```

`Q constant 0;` se escribe siempre aunque sea el defecto: la
`write()` original lo exige para no abortar (ver arriba).
