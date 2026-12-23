"""Actualiza los datos del visor del rio Paraguay.

Fuentes (todas publicas):
- SIAGUAPY (MADES): serie diaria de los ultimos 5 anos y umbrales de
  alerta, critico y desastre de cada estacion.
  https://siaguapy.mades.gov.py/historico-datos/<id>/data
- DMH (DINAC): nivel del dia y maximo historico de cada estacion.
  https://www.meteorologia.gov.py/nivel-rio/indexconvencional.php

Guarda:
- data/<estacion>.csv      fecha,nivel   (toda la serie conocida)
- data/estaciones.json     datos de cada estacion para la pagina

Nunca borra datos viejos: solo agrega o corrige fechas.
Corre solo en GitHub Actions (.github/workflows/actualizar.yml)
o a mano con:  python actualizar_niveles.py
"""
import csv
import html
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
UA = {"User-Agent": "Mozilla/5.0 (visor-rio-paraguay; actualizacion diaria; "
                    "https://rio-paraguay.github.io)"}
SIAGUA = "https://siaguapy.mades.gov.py/historico-datos/{id}/data"
SIAGUA_PAGINA = "https://siaguapy.mades.gov.py/historico-datos/{id}/{slug}"
DMH_TABLA = "https://www.meteorologia.gov.py/nivel-rio/indexconvencional.php"
DMH_ESTACION = "https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php?code={code}"
PY = timezone(timedelta(hours=-3))

# De norte a sur. "dmh" es el nombre como sale en la tabla de la DMH.
ESTACIONES = [
    {"id": 6, "slug": "bahia-negra", "nombre": "Bahía Negra", "dmh": "Bahía Negra"},
    {"id": 5, "slug": "fuerte-olimpo", "nombre": "Fuerte Olimpo", "dmh": "Fuerte Olimpo"},
    {"id": 4, "slug": "isla-margarita", "nombre": "Isla Margarita", "dmh": "Isla Margarita"},
    {"id": 7, "slug": "vallemi", "nombre": "Vallemí", "dmh": "Vallemi"},
    {"id": 8, "slug": "concepcion", "nombre": "Concepción", "dmh": "Concepción"},
    {"id": 10, "slug": "puerto-antequera", "nombre": "Puerto Antequera", "dmh": "Puerto Antequera", "fuera_reporte": True},
    {"id": 9, "slug": "rosario", "nombre": "Rosario", "dmh": "Rosario"},
    {"id": 12, "slug": "asuncion", "nombre": "Asunción", "dmh": "Asunción"},
    {"id": 11, "slug": "villeta", "nombre": "Villeta", "dmh": "Villeta"},
    {"id": 15, "slug": "alberdi", "nombre": "Alberdi", "dmh": "Alberdi"},
    {"id": 16, "slug": "pilar", "nombre": "Pilar", "dmh": "Pilar"},
    {"id": 14, "slug": "humaita", "nombre": "Humaitá", "dmh": "Humaitá", "fuera_reporte": True},
]

# Marcas que no estan en la DMH, sacadas de noticias (con su fuente).
NOTAS = {
    "concepcion": {
        "record_anterior_m": 8.66, "record_anterior_fecha": "1992",
        "nota": "En diciembre de 2026 superó la marca de 8,66 m de 1992 y el agua pasó el muro de defensa.",
        "fuente_nota": "EFE, 20/12/2026; DMH, 21/12/2026",
    },
    # Records anteriores segun la DMH ("Puertos que superaron su maximo historico", 21/12/2026).
    "puerto-antequera": {
        "record_anterior_m": 6.02, "record_anterior_fecha": "17/03/2023",
        "nota": "Serie desde 2019. En diciembre de 2026 superó su máximo anterior.",
        "fuente_nota": "DMH, 21/12/2026",
    },
    "rosario": {
        "record_anterior_m": 8.03, "record_anterior_fecha": "03/06/1983",
        "nota": "Serie desde 1932. En diciembre de 2026 superó su máximo anterior.",
        "fuente_nota": "DMH, 21/12/2026",
    },
    "humaita": {
        "record_anterior_m": 7.74, "record_anterior_fecha": "07/06/2019",
        "nota": "Serie desde 2019. En diciembre de 2026 superó su máximo anterior.",
        "fuente_nota": "DMH, 21/12/2026",
    },
    "asuncion": {
        "nota": "La gran crecida de referencia es la de 1983 (9,01 m).",
        "fuente_nota": "DMH",
    },
}


def leer(url, intentos=3, espera=40):
    pedido = urllib.request.Request(url, headers=UA)
    for i in range(intentos):
        try:
            with urllib.request.urlopen(pedido, timeout=espera) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            if i == intentos - 1:
                raise
            print("   reintento:", url, e)
            time.sleep(8 * (i + 1))


def fecha_dmh(s):
    d, m, a = s.split("-")
    return f"{a}-{m}-{d}"


def num(s):
    s = (s or "").strip().replace(",", ".")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


def tabla_dmh():
    """Nivel de hoy, minimo y maximo historico de cada estacion (DMH)."""
    t = leer(DMH_TABLA)
    corte = t.upper().find("RIO PARANA")
    salida = {}
    for m in re.finditer(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S | re.I):
        if 0 <= corte < m.start():
            break
        celdas = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                  for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), flags=re.S | re.I)]
        code = re.search(r"code=(\d+)", m.group(1))
        if len(celdas) < 6 or not re.match(r"\d{2}-\d{2}-\d{4}", celdas[1]):
            continue
        fmin = re.search(r"\d{2}-\d{2}-\d{4}", celdas[4])
        fmax = re.search(r"\d{2}-\d{2}-\d{4}", celdas[5])
        salida[celdas[0]] = {
            "fecha": fecha_dmh(celdas[1]), "nivel": num(celdas[2]),
            "min_m": num(celdas[4].split("-->")[0]), "min_fecha": fecha_dmh(fmin.group()) if fmin else None,
            "max_m": num(celdas[5].split("-->")[0]), "max_fecha": fecha_dmh(fmax.group()) if fmax else None,
            "code": code.group(1) if code else None,
        }
    return salida


def ultimos_dmh(code):
    """Los ultimos 15 dias de una estacion en la DMH."""
    t = leer(DMH_ESTACION.format(code=code))
    return {fecha_dmh(f): float(n) for f, n in re.findall(
        r"<span>(\d{2}-\d{2}-\d{4})</span>\s*</td>\s*<td[^>]*>\s*<span>\s*(-?\d+(?:\.\d+)?)\s*m", t)}


ESTADOS_DMH = {"desastre": "desastre", "critico": "critico", "crítico": "critico",
               "advertencia": "advertencia", "vigilancia": "vigilancia", "normal": "normal"}


def sin_tildes(s):
    return (s.lower().replace("á", "a").replace("é", "e").replace("í", "i")
            .replace("ó", "o").replace("ú", "u"))


def reporte_dmh():
    """Estado oficial de cada estacion segun el ultimo reporte diario de la DMH.

    La DMH publica cada dia "Niveles del rio Paraguay, Actualizacion" con
    lineas como "Desastre: Concepcion (9,04 m), Rosario (8,75 m) ...".
    La clasificacion usa percentiles historicos de cada estacion.
    """
    portada = leer("https://www.meteorologia.gov.py/")
    links = []
    for u in re.findall(r'href="(https://www\.meteorologia\.gov\.py/\d{4}/\d{2}/[^"]*niveles-del-rio-paraguay[^"]*)"', portada):
        if u not in links:
            links.append(u)
    # Se leen varios posts y se queda el de fecha mas nueva (la portada no
    # siempre los ordena). Acepta los dos formatos que usa la DMH:
    #   "Desastre: Concepcion (9,04 m), Rosario (8,75 m)"
    #   "Nivel de desastre: Concepcion (9,50 m), ... y Vallemi (7,84 m)"
    #   "Nivel normal: Bahia Negra."
    mejor = None
    for u in links[:6]:
        try:
            t = leer(u, intentos=2)
        except Exception as e:
            print("   post DMH no responde:", u, e)
            continue
        i = t.find("entry-content")
        if i < 0:
            continue
        texto = html.unescape(re.sub(r"<[^>]+>", "\n", t[i:i + 8000]))
        fecha = re.search(r"(\d{2})/(\d{2})/(\d{4})", texto)
        estados = {}
        for linea in texto.split("\n"):
            m = re.search(r"(?:Nivel\s+(?:de\s+)?)?(Desastre|Cr[ií]tico|Advertencia|Vigilancia|Normal)\s*:\s*(.+)",
                          linea, flags=re.I)
            if not m:
                continue
            est = ESTADOS_DMH[sin_tildes(m.group(1))]
            resto = re.sub(r"\([^)]*\)", "", m.group(2))          # saca "(9,50 m)"
            for nombre in re.split(r",|\s+y\s+", resto):
                nombre = re.sub(r"\s+", " ", nombre).strip(" .;:")
                if nombre and re.match(r"[A-ZÁÉÍÓÚÑ]", nombre):
                    estados[sin_tildes(nombre)] = est
        if not estados:
            continue
        f = f"{fecha.group(3)}-{fecha.group(2)}-{fecha.group(1)}" if fecha else ""
        if mejor is None or f > (mejor["fecha"] or ""):
            mejor = {"url": u, "fecha": f or None, "estados": estados}
    return mejor


def leer_csv(ruta):
    datos = {}
    if os.path.exists(ruta):
        with open(ruta, newline="", encoding="utf-8-sig") as f:
            for fila in csv.DictReader(f):
                v = num(fila.get("nivel"))
                if fila.get("fecha") and v is not None:
                    datos[fila["fecha"]] = v
    return datos


def guardar_csv(ruta, datos):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        f.write("fecha,nivel\n")
        for k in sorted(datos):
            f.write(f"{k},{datos[k]:.2f}\n")


def estado(nivel, u):
    if nivel is None or not u:
        return "sin dato"
    if u.get("desastre") is not None and nivel >= u["desastre"]:
        return "desastre"
    if u.get("critico") is not None and nivel >= u["critico"]:
        return "critico"
    if u.get("alerta") is not None and nivel >= u["alerta"]:
        return "alerta"
    return "normal"


def main():
    os.makedirs(DATA, exist_ok=True)
    ruta_meta = os.path.join(DATA, "estaciones.json")
    anterior = {}
    if os.path.exists(ruta_meta):
        with open(ruta_meta, encoding="utf-8") as f:
            anterior = {e["slug"]: e for e in json.load(f).get("estaciones", [])}

    try:
        dmh = tabla_dmh()
    except Exception as e:
        print("DMH tabla: ERROR", e)
        dmh = {}
    try:
        reporte = reporte_dmh()
    except Exception as e:
        print("DMH reporte: ERROR", e)
        reporte = None
    # Estados que solo salen en la imagen del reporte (no en el texto).
    # Se cargan a mano en data/estados_manual.json y valen solo para esa fecha.
    ruta_manual = os.path.join(DATA, "estados_manual.json")
    if reporte and os.path.exists(ruta_manual):
        with open(ruta_manual, encoding="utf-8") as f:
            manual = json.load(f)
        if manual.get("fecha") == reporte["fecha"]:
            for k, v in manual.get("estados", {}).items():
                reporte["estados"].setdefault(sin_tildes(k), v)
        elif (manual.get("fecha") or "") > (reporte["fecha"] or ""):
            # La imagen es mas nueva que el texto publicado: manda la imagen.
            reporte = {"url": reporte["url"], "fecha": manual["fecha"],
                       "estados": {sin_tildes(k): v for k, v in manual.get("estados", {}).items()}}
    if reporte:
        print("Reporte DMH", reporte["fecha"], "->", reporte["estados"])

    errores = 0
    siagua_ok = True   # si SIAGUAPY no responde, se saltea por el resto de la corrida
    salida = []
    for est in ESTACIONES:
        slug = est["slug"]
        ruta = os.path.join(DATA, slug + ".csv")
        datos = leer_csv(ruta)
        antes = len(datos)
        meta = dict(anterior.get(slug, {}))
        meta.update({k: est[k] for k in ("id", "slug", "nombre")})
        meta["siaguapy"] = SIAGUA_PAGINA.format(**est)
        if "lat" not in meta and siagua_ok:
            try:
                p = leer(meta["siaguapy"], intentos=1, espera=20)
                lat = re.search(r'"latitude":\s*(-?\d+(?:\.\d+)?)', p)
                lon = re.search(r'"longitude":\s*(-?\d+(?:\.\d+)?)', p)
                if lat and lon:
                    meta["lat"], meta["lon"] = float(lat.group(1)), float(lon.group(1))
            except Exception as e:
                print(f"{est['nombre']}: coordenadas ERROR {e}")

        # 1) SIAGUAPY: 5 anos + umbrales (opcional: la DMH alcanza para el dia a dia)
        # Solo hace falta si faltan dias que la DMH ya no muestra (mas de 14).
        hace14 = (datetime.now(PY) - timedelta(days=14)).strftime("%Y-%m-%d")
        necesita = not datos or max(datos) < hace14
        try:
            if not siagua_ok or not necesita:
                raise RuntimeError("salteado")
            j = json.loads(leer(SIAGUA.format(id=est["id"]), intentos=1, espera=25))
            for ms, v in j.get("series_data", []):
                if v is None:
                    continue
                d = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                datos[d] = float(v)
        except Exception as e:
            if str(e) == "salteado":
                pass
            elif siagua_ok:
                print(f"{est['nombre']}: SIAGUAPY no responde ({e}); se usa solo la DMH")
            siagua_ok = False

        # 2) DMH: nivel de hoy, ultimos 15 dias y record
        fila = dmh.get(est["dmh"])
        if fila:
            meta["codigo_dmh"] = fila["code"]
            meta["dmh"] = DMH_ESTACION.format(code=fila["code"])
            meta["max_m"], meta["max_fecha"] = fila["max_m"], fila["max_fecha"]
            meta["min_m"], meta["min_fecha"] = fila["min_m"], fila["min_fecha"]
            if fila["nivel"] is not None:
                datos[fila["fecha"]] = fila["nivel"]
            try:
                datos.update(ultimos_dmh(fila["code"]))
            except Exception as e:
                print(f"{est['nombre']}: DMH 15 dias ERROR {e}")

        if not datos:
            print(f"{est['nombre']}: sin datos")
            continue
        guardar_csv(ruta, datos)

        fechas = sorted(datos)
        ult = fechas[-1]
        nivel = datos[ult]
        prev = [f for f in fechas if f < ult]
        hace7 = (datetime.strptime(ult, "%Y-%m-%d") - timedelta(days=7)).strftime("%Y-%m-%d")
        f7 = [f for f in fechas if f <= hace7]
        # El record es el mayor entre la DMH y lo que tenemos en la serie.
        serie_max = max(fechas, key=lambda f: datos[f])
        if meta.get("max_m") is None or datos[serie_max] > meta["max_m"]:
            meta["max_m"], meta["max_fecha"] = datos[serie_max], serie_max
        meta.update({
            "ultima_fecha": ult, "nivel": nivel,
            "cambio_dia_cm": round((nivel - datos[prev[-1]]) * 100) if prev else None,
            "cambio_7d_cm": round((nivel - datos[f7[-1]]) * 100) if f7 else None,
            "desde": fechas[0], "dias": len(fechas),
        })
        # Estado oficial: solo el del ultimo reporte de la DMH.
        # El texto del reporte nombra solo las estaciones en desastre y en
        # critico. Si una estacion no figura, se sabe que esta por debajo de
        # critico ("bajo critico"), salvo que se haya cargado su estado exacto
        # (advertencia, vigilancia o normal) en data/estados_manual.json.
        clave = sin_tildes(est["dmh"])
        meta["estimado"] = False
        if reporte and clave in reporte["estados"]:
            meta["estado"] = reporte["estados"][clave]
        elif est.get("fuera_reporte"):
            # La DMH no incluye esta estacion en su reporte. Se estima con su
            # misma regla: Desastre es estar por encima del percentil 99, y un
            # nivel a 25 cm o menos del maximo historico ya esta en ese 1 % mas alto.
            meta["estimado"] = True
            meta["estado"] = ("desastre" if meta.get("max_m") is not None
                              and nivel >= meta["max_m"] - 0.25 else "bajo critico")
        elif reporte:
            meta["estado"] = "bajo critico"
        elif not meta.get("estado"):
            meta["estado"] = "sin dato"
        if reporte:
            meta["estado_fecha"] = reporte["fecha"]
            meta["estado_fuente"] = reporte["url"]
        meta.pop("estado_mades", None)
        meta.pop("umbrales", None)
        meta.update(NOTAS.get(slug, {}))
        salida.append(meta)
        print(f"{est['nombre']:<17} {nivel:5.2f} m  {meta['estado']:<14} "
              f"(+{len(datos) - antes} dias nuevos, serie desde {fechas[0]})")

    if not salida:
        print("No se pudo leer ninguna estacion.")
        sys.exit(1)
    with open(ruta_meta, "w", encoding="utf-8") as f:
        json.dump({"actualizado": datetime.now(PY).strftime("%Y-%m-%d %H:%M"),
                   "reporte_dmh": {k: reporte[k] for k in ("url", "fecha")} if reporte else None,
                   "fuentes": ["SIAGUAPY (MADES)", "DMH (DINAC)", "Armada Nacional", "ANNP"],
                   "licencia": "CC BY 4.0",
                   "estaciones": salida}, f, ensure_ascii=False, indent=1)
    if not dmh and not siagua_ok:
        print("Ni la DMH ni SIAGUAPY respondieron.")
        sys.exit(1)


if __name__ == "__main__":
    main()
