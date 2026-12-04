"""Sube a YouTube un episodio (Short) y lo programa.

Uso:
  python subir_youtube.py --autorizar     (autoriza el canal una vez; permiso único: subir videos)
  python subir_youtube.py <id>            (sube y programa en el siguiente horario libre)
Lo normal es no usarlo directo: aprobar.py lo llama cuando config.json -> youtube_auto = true.
El permiso queda en secretos/token_youtube.json. Nunca compartas la carpeta secretos/.
"""
import json, sys
from datetime import timezone
from pathlib import Path

import programacion as prog

ROOT = Path(__file__).parent
SECRETOS = ROOT / "secretos"
CLIENTE = SECRETOS / "client_secret.json"
TOKEN = SECRETOS / "token_youtube.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def credenciales(interactivo=False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and creds.valid:
        return creds
    try:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            TOKEN.write_text(creds.to_json(), encoding="utf-8")
            return creds
    except Exception:
        if not interactivo:
            raise RuntimeError("El permiso de YouTube venció: corre  python subir_youtube.py --autorizar")
    if not interactivo:
        raise RuntimeError("YouTube no autorizado: corre  python subir_youtube.py --autorizar")
    if not CLIENTE.exists():
        sys.exit(f"Falta {CLIENTE}. Descárgalo de Google Cloud (ver LEEME.txt).")
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds = InstalledAppFlow.from_client_secrets_file(str(CLIENTE), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


def textos(ep):
    meta = ep.get("metadata", {})
    titulo = (meta.get("yt_title") or ep["header"])[:100]
    desc = meta.get("yt_description", "")
    if "voz sintética" not in desc.lower():
        desc += "\n\nNarración con voz sintética; investigación y fuentes verificadas."
    return titulo, desc[:4900]


def subir(ep, cuando):
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    video = ROOT / "salida" / ep["id"] / f"{ep['id']}_yt.mp4"
    titulo, desc = textos(ep)
    body = {
        "snippet": {"title": titulo, "description": desc, "categoryId": "27",
                    "defaultLanguage": "es", "defaultAudioLanguage": "es"},
        "status": {"privacyStatus": "private",
                   "publishAt": cuando.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
    }
    yt = build("youtube", "v3", credentials=credenciales())
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--autorizar":
        if TOKEN.exists():
            TOKEN.unlink()  # fuerza la pantalla de consentimiento completa
        credenciales(interactivo=True); print("Cuenta autorizada."); sys.exit()
    if len(sys.argv) > 2 and sys.argv[1] == "--prueba":
        # Subida de prueba (para el video de la auditoría): privada, sin programar y sin registrar en el calendario.
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        yt = build("youtube", "v3", credentials=credenciales())
        body = {"snippet": {"title": "Prueba de API - Expediente Insólito", "description": "Video de prueba de la herramienta interna.",
                            "categoryId": "27"},
                "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
        r = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(sys.argv[2], resumable=True)).execute()
        print(f"Subido (privado): https://studio.youtube.com/video/{r['id']}/edit"); sys.exit()
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ep = json.load(open(sorted((ROOT / "episodios").glob(f"{sys.argv[1]}*.json"))[0], encoding="utf-8"))
    if prog.ya_programado(ep["id"], "youtube"):
        sys.exit("Ya está programado en YouTube.")
    c = prog.siguiente("youtube")
    vid = subir(ep, c)
    prog.registrar(ep["id"], "youtube", c, vid, textos(ep)[0])
    print(f"https://youtu.be/{vid} → {c:%d/%m %H:%M}")
