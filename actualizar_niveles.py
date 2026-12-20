"""Actualiza los niveles 2026 de cada ciudad con los datos de la DMH.

Lee la pagina "VER MAS" de cada estacion convencional de la DMH, que trae
el nivel de cada dia, y lo copia en la columna del ano actual del CSV.
Solo cambia las filas cuya fecha aparece en la DMH. No inventa datos.

Corre solo en GitHub Actions (ver .github/workflows/actualizar.yml),
o a mano con:  python actualizar_niveles.py
"""
import os
import re
import sys
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
URL = "https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php?code={}"
UA = {"User-Agent": "Mozilla/5.0 (monitor-hidrologico-paraguay; actualizacion diaria)"}

# archivo, codigo DMH, columna de la fecha actual, columna del nivel actual
CIUDADES = [
    ("Asuncion", "niveles.csv", "2000086218", 3, 4),
    ("Concepcion", "concepcion/niveles.csv", "2000086134", 5, 6),
    ("Pilar", "pilar/niveles.csv", "2000086255", 3, 4),
]


def leer_dmh(codigo):
    pedido = urllib.request.Request(URL.format(codigo), headers=UA)
    for intento in range(3):
        try:
            with urllib.request.urlopen(pedido, timeout=60) as r:
                html = r.read().decode("utf-8", errors="replace")
            break
        except Exception as e:
            if intento == 2:
                raise
            print("  reintento:", e)
            time.sleep(10)
    datos = {}
    for d, m, a, nivel in re.findall(
            r"<span>(\d{2})-(\d{2})-(\d{4})</span>\s*</td>\s*<td[^>]*>\s*<span>\s*(-?\d+(?:[.,]\d+)?)\s*m",
            html):
        datos[f"{a}-{m}-{d}"] = float(nivel.replace(",", "."))
    return datos


def actualizar(nombre, archivo, codigo, col_fecha, col_nivel):
    ruta = os.path.join(BASE, archivo)
    with open(ruta, "rb") as f:
        crudo = f.read()
    bom = crudo.startswith(b"\xef\xbb\xbf")
    texto = crudo.decode("utf-8-sig")
    fin = "\r\n" if "\r\n" in texto else "\n"
    lineas = texto.split(fin)

    dmh = leer_dmh(codigo)
    if not dmh:
        print(f"{nombre}: la DMH no devolvio datos, no se cambia nada")
        return 0
    cambios = 0
    for i, linea in enumerate(lineas[1:], start=1):
        partes = linea.split(",")
        if len(partes) <= col_nivel:
            continue
        fecha = partes[col_fecha].strip()
        if fecha in dmh:
            nuevo = f"{dmh[fecha]:.2f}"
            if partes[col_nivel].strip() != nuevo:
                partes[col_nivel] = nuevo
                lineas[i] = ",".join(partes)
                cambios += 1
    if cambios:
        salida = fin.join(lineas).encode("utf-8")
        with open(ruta, "wb") as f:
            f.write((b"\xef\xbb\xbf" if bom else b"") + salida)
    ultima = max(dmh)
    print(f"{nombre}: {cambios} dias actualizados (ultimo dato DMH {ultima}: {dmh[ultima]:.2f} m)")
    return cambios


if __name__ == "__main__":
    errores = 0
    for c in CIUDADES:
        try:
            actualizar(*c)
        except Exception as e:
            errores += 1
            print(f"{c[0]}: ERROR {e}")
    sys.exit(1 if errores == len(CIUDADES) else 0)
