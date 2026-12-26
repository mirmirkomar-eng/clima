"""Copia las alertas del SMN a un archivo que la app del clima puede leer.

Lo corre GitHub solo, cada 15 minutos. Lee la lista pública del SMN, baja cada
alerta nueva y guarda tipo, nivel, horario, texto y zona en alertas.json.
"""
import json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

LISTA = "https://ssl.smn.gob.ar/CAP/AR.php"
AR = timezone(timedelta(hours=-3))


def bajar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "BoletosDelClima/1.0 (uso personal)"})
    with urllib.request.urlopen(pedido, timeout=30) as r:
        return r.read()


def leer(xml):
    """De una alerta en formato CAP saca lo que usa la app."""
    raiz = ET.fromstring(xml)
    todos = lambda n: [e for e in raiz.iter() if isinstance(e.tag, str) and e.tag.rsplit("}", 1)[-1] == n]
    dato = lambda n: next((" ".join(e.text.split()) for e in todos(n) if (e.text or "").strip()), "")
    zonas = []
    for e in todos("polygon"):
        puntos = [[round(float(v), 2) for v in par.split(",")] for par in (e.text or "").split()]
        if len(puntos) > 2:
            zonas.append(puntos)
    if not zonas or dato("status") != "Actual" or dato("msgType") == "Cancel":
        return None
    texto = dato("description")
    return {"tipo": dato("event"), "nivel": dato("severity"), "ini": dato("onset") or dato("effective") or dato("sent"),
            "fin": dato("expires"), "texto": texto.capitalize() if texto.isupper() else texto, "consejo": dato("instruction"), "zonas": zonas}


def ultimas(todo):
    """El SMN publica tandas y deja las viejas en la lista. De cada serie (tormentas en tal
    región, viento en tal otra) queda solo la tanda más nueva, y sin repetidas."""
    nombre = re.compile(r"CAP_(\d{14})_(.+?)_\d+\.xml$")
    hora = lambda s: datetime.strptime(s, "%Y%m%d%H%M%S").timestamp()
    nueva = {}
    for u, _ in todo:
        if m := nombre.search(u):
            nueva[m[2]] = max(nueva.get(m[2], 0), hora(m[1]))
    queda, ya = [], set()
    for u, a in todo:
        m = nombre.search(u)
        if not a or (m and hora(m[1]) < nueva[m[2]] - 120):
            continue
        clave = json.dumps([a[k] for k in ("tipo", "nivel", "fin", "zonas")])
        if clave not in ya:
            ya.add(clave)
            queda.append(a)
    return queda


def hora_utc(alertas, ahora):
    """El SMN escribe las horas en UTC pero las rotula -03:00. Sus alertas van por turnos
    que arrancan a las 0, 6, 12 y 18 de acá: si figuran a las 3, 9, 15 y 21, están en UTC."""
    horas = [datetime.fromisoformat(a["ini"]) for a in alertas]
    turnos = [h.hour for h in horas if h.minute == 0 and h.hour % 3 == 0]
    mal, bien = sum(h % 6 == 3 for h in turnos), sum(h % 6 == 0 for h in turnos)
    return mal >= bien


def main(carpeta):
    ahora = time.time()
    pagina = bajar(LISTA).decode("utf-8", "replace")
    urls = sorted(set(re.findall(r"https?://ssl\.smn\.gob\.ar/feeds/CAP/[\w./-]+\.xml", pagina)))
    if not urls and "SMN" not in pagina and "rss" not in pagina.lower():
        sys.exit("La lista del SMN no vino como se esperaba. Dejo la copia anterior.")
    try:
        with open(os.path.join(carpeta, "vistas.json"), encoding="utf-8") as f:
            vistas = json.load(f)
    except (OSError, ValueError):
        vistas = {}

    def una(u):
        if u in vistas:
            return u, vistas[u], None
        try:
            return u, leer(bajar(u)), None
        except Exception as e:  # una alerta rota no tiene que frenar a las demás
            return u, None, f"{u}: {e}"

    with ThreadPoolExecutor(6) as grupo:
        todo = list(grupo.map(una, urls))
    fallas = [f for _, _, f in todo if f]
    for f in fallas:
        print("No pude leer", f)
    if fallas and len(fallas) > len(urls) * 0.2:
        sys.exit("Fallaron demasiadas alertas. Dejo la copia anterior.")

    crudas = [a for a in ultimas([(u, a) for u, a, _ in todo]) if a["ini"] and a["fin"]]
    utc = hora_utc(crudas, ahora)
    def epoca(s):
        h = datetime.fromisoformat(s).replace(tzinfo=None)
        return int(h.replace(tzinfo=timezone.utc if utc else AR).timestamp())
    alertas = [{**a, "ini": epoca(a["ini"]), "fin": epoca(a["fin"])} for a in crudas]
    alertas = [a for a in alertas if a["fin"] > ahora]

    os.makedirs(carpeta, exist_ok=True)
    guardar = lambda n, v: open(os.path.join(carpeta, n), "w", encoding="utf-8").write(json.dumps(v, ensure_ascii=False, separators=(",", ":")))
    guardar("vistas.json", {u: a for u, a, f in todo if not f})
    guardar("alertas.json", {"at": int(ahora), "fuente": "Servicio Meteorológico Nacional", "alertas": alertas})
    print(f"{len(urls)} publicadas, {len(alertas)} vigentes, horas en {'UTC' if utc else 'hora argentina'}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "datos")
