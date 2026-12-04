"""Calendario de publicaciones compartido por todos los scripts (programados.csv)."""
import csv, json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent
CFG = json.load(open(ROOT / "config.json", encoding="utf-8"))
ARCHIVO = ROOT / "programados.csv"
CAMPOS = ["id", "plataforma", "fecha", "ref", "titulo"]
CDMX = timezone(timedelta(hours=-6))  # México sin horario de verano desde 2022


def leer():
    if not ARCHIVO.exists():
        return []
    with open(ARCHIVO, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def registrar(ep_id, plataforma, cuando, ref, titulo):
    nuevo = not ARCHIVO.exists()
    with open(ARCHIVO, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if nuevo:
            w.writeheader()
        w.writerow({"id": ep_id, "plataforma": plataforma, "fecha": cuando.isoformat(), "ref": ref, "titulo": titulo})


def ya_programado(ep_id, plataforma):
    return any(r["id"] == ep_id and r["plataforma"] == plataforma for r in leer())


def siguiente(plataforma):
    """Siguiente horario libre de la plataforma (config.json -> horarios.<plataforma>), al menos 1 h en el futuro."""
    horas = CFG.get("horarios", {}).get(plataforma) or [CFG.get("hora_publicacion", "19:00")]
    usados = {datetime.fromisoformat(r["fecha"]).strftime("%Y-%m-%d %H:%M") for r in leer() if r["plataforma"] == plataforma}
    minimo = datetime.now(CDMX) + timedelta(hours=1)
    dia = minimo.date()
    for _ in range(400):
        for hm in sorted(horas):
            h, m = map(int, hm.split(":"))
            c = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=CDMX)
            if c >= minimo and c.strftime("%Y-%m-%d %H:%M") not in usados:
                return c
        dia += timedelta(days=1)
    raise RuntimeError("Sin horarios libres")
