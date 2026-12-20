# Visor Hidrológico — Río Paraguay

Página: https://rio-paraguay.github.io/

Niveles del río Paraguay en las 10 estaciones del reporte diario de la DMH, de Bahía Negra a Pilar, con su estado oficial
y la comparación con las grandes crecidas (1982–83, 1991–92, 2018–19 y los últimos años).

## Cómo se actualiza

`.github/workflows/actualizar.yml` corre `actualizar_niveles.py` cada hora, de 06:00 a 20:00 (hora de Paraguay).
Solo guarda cambios cuando hay datos nuevos.

| Fuente | Qué aporta |
|---|---|
| [DMH](https://www.meteorologia.gov.py/nivel-rio/indexconvencional.php) | Nivel del día, últimos 15 días, máximos y mínimos históricos |
| [Reporte diario DMH](https://www.meteorologia.gov.py/) | Estado oficial (desastre, crítico, advertencia...) |
| [SIAGUAPY (MADES)](https://siaguapy.mades.gov.py/alertas-hidrologicas) | Serie diaria de los últimos 5 años (mismos datos de la DMH) |

## Datos

- `data/<estacion>.csv`: `fecha,nivel` (m respecto al cero de la escala).
- `data/estaciones.json`: estado oficial DMH, récord y coordenadas de cada estación.
- `data/estados_manual.json`: estados que la DMH publica solo en la imagen del reporte (advertencia, vigilancia, normal).

Uso libre citando la fuente (CC BY 4.0). Datos: DMH–DINAC, Armada Nacional, ANNP, MADES.
Basado en el visor original de juniorsosasalinas-star / GEO Lab.
