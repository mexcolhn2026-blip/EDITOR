"""
El sonido original del video, sin lo que puede traer derechos de autor: música y voces de personas. Los golpes, el
cuchillo, el agua o el fuego se quedan, porque hacen mejor el video.

- Música (aunque sea de fondo): no hay forma fiable de quitarla y dejar los golpes (la batería y el cuchillo caen en la
  misma pista), así que el sonido original se silencia entero y queda solo la narración.
- Habla o canto sin música: Demucs (htdemucs, Meta) separa la voz y se queda con el resto (golpes, ambiente). Se vuelve
  a escuchar el resultado: si aún se oye habla, se silencia entero.
- Ni música ni habla: el sonido se queda como está.

Lo que suena lo dice AST (MIT/ast-finetuned-audioset-10-10-0.4593, AudioSet) en ventanas de 3 s: medido en los videos
del usuario, la música de fondo da de 0,35 a 0,87 y un video sin música no pasa de 0,13; el habla da de 0,4 a 0,9 y un
video sin nadie hablando no pasa de 0,31 en una ventana suelta.
"""

import json
import subprocess
from pathlib import Path

AST = "MIT/ast-finetuned-audioset-10-10-0.4593"
VENTANA = 3.0
UMBRAL_MUSICA = 0.3
UMBRAL_HABLA = 0.3
HABLA = ("Speech", "Male speech, man speaking", "Female speech, woman speaking", "Child speech, kid speaking",
         "Conversation", "Narration, monologue", "Singing", "Rapping", "Choir")
MUSICA = ("Music", "Musical instrument", "Song", "Background music", "Theme music", "Pop music", "Hip hop music",
          "Electronic music", "Soundtrack music")


def _leer(fuente: Path, rate: int, canales: int):
    import numpy as np
    crudo = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(fuente), "-vn", "-ac", str(canales),
                            "-ar", str(rate), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(crudo, np.float32).reshape(-1, canales)


_modelo = {}


def escuchar(fuente: Path) -> list[dict]:
    """Por cada ventana de 3 s, cuánta música y cuánta habla hay (0 a 1)."""
    import numpy as np
    import torch
    from transformers import ASTFeatureExtractor, ASTForAudioClassification
    if not _modelo:
        _modelo["fe"] = ASTFeatureExtractor.from_pretrained(AST)
        m = ASTForAudioClassification.from_pretrained(AST).eval()
        _modelo["dev"] = "cuda" if torch.cuda.is_available() else "cpu"
        _modelo["m"] = m.to(_modelo["dev"])
        lab = m.config.label2id
        _modelo["habla"] = [lab[k] for k in HABLA if k in lab]
        _modelo["musica"] = [lab[k] for k in MUSICA if k in lab]
    x = _leer(fuente, 16000, 1)[:, 0]
    paso = int(VENTANA * 16000)
    vistas = []
    for s in range(0, len(x), paso):
        trozo = x[s:s + paso]
        if len(trozo) < 16000 or float(np.abs(trozo).max()) < 1e-4:
            vistas.append({"t": round(s / 16000, 1), "musica": 0.0, "habla": 0.0})
            continue
        f = _modelo["fe"](trozo, sampling_rate=16000, return_tensors="pt")
        with torch.no_grad():
            p = torch.sigmoid(_modelo["m"](**{k: v.to(_modelo["dev"]) for k, v in f.items()}).logits)[0].cpu().numpy()
        vistas.append({"t": round(s / 16000, 1), "musica": round(float(p[_modelo["musica"]].max()), 3),
                       "habla": round(float(p[_modelo["habla"]].max()), 3)})
    return vistas


def resumen(vistas: list[dict]) -> dict:
    n = max(1, len(vistas))
    mus = [v for v in vistas if v["musica"] >= UMBRAL_MUSICA]
    hab = [v for v in vistas if v["habla"] >= UMBRAL_HABLA]
    return {"musica": round(len(mus) / n, 2), "habla": round(len(hab) / n, 2),
            "hay_musica": len(mus) >= 2 or any(v["musica"] >= 0.5 for v in vistas),
            "hay_habla": len(hab) >= 2 or any(v["habla"] >= 0.5 for v in vistas)}


def sin_voces(fuente: Path, salida: Path) -> None:
    """Demucs htdemucs: todo menos la voz (batería + bajo + otros), en estéreo a 44,1 kHz."""
    import numpy as np
    import soundfile as sf
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    modelo = get_model("htdemucs").eval()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    x = torch.from_numpy(_leer(fuente, modelo.samplerate, 2).T.copy())
    ref = x.mean(0)
    media, desv = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        pistas = apply_model(modelo, ((x - media) / desv)[None], device=dev, split=True, overlap=0.25,
                             progress=False)[0]
    pistas = pistas * desv + media
    voz = modelo.sources.index("vocals")
    resto = sum(pistas[i] for i in range(len(modelo.sources)) if i != voz)
    sf.write(str(salida), resto.cpu().numpy().T.astype(np.float32), modelo.samplerate, subtype="PCM_24")


def callar(wav: Path, inicios: list[float]) -> None:
    """Silencia las ventanas de 3 s que empiezan en `inicios`, con 0,15 s de fundido a cada lado."""
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    g = np.ones(len(x), np.float32)
    f = int(0.15 * sr)
    for t in inicios:
        a, b = int(t * sr), min(len(x), int((t + VENTANA) * sr))
        g[a:b] = 0
        g[max(0, a - f):a] = np.minimum(g[max(0, a - f):a], np.linspace(1, 0, a - max(0, a - f)))
        g[b:min(len(x), b + f)] = np.minimum(g[b:min(len(x), b + f)], np.linspace(0, 1, min(len(x), b + f) - b))
    sf.write(str(wav), x * g[:, None], sr, subtype="PCM_24")


def limpiar_sonido(fuente: Path, carpeta: Path, paso=print) -> dict:
    """Decide y deja el sonido de fondo. Devuelve {"modo": original|sin-voces|silencio, "archivo": ruta o None, …}.
    Se guarda en `carpeta/sonido.json` mientras el video no cambie."""
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = carpeta / "sonido.json"
    est = fuente.stat()
    clave = {"video": fuente.name, "tam": est.st_size, "mtime": int(est.st_mtime)}
    if marca.exists():
        hecho = json.loads(marca.read_text(encoding="utf-8"))
        if hecho.get("clave") == clave and (hecho["archivo"] is None or Path(hecho["archivo"]).exists()):
            return hecho
    paso("escucho el sonido del video (música, voces)…")
    antes = resumen(escuchar(fuente))
    hecho = {"clave": clave, "antes": antes, "archivo": None}
    if antes["hay_musica"]:
        hecho["modo"] = "silencio"
        hecho["motivo"] = f"música en el {int(antes['musica'] * 100)} % del video"
    elif antes["hay_habla"]:
        paso("quito las voces y dejo los golpes y el ambiente (Demucs)…")
        limpio = carpeta / "sonido-sin-voces.wav"
        sin_voces(fuente, limpio)
        vistas = escuchar(limpio)
        despues = resumen(vistas)
        hecho["despues"] = despues
        # Lo que aún suena a voz (un resto en una ventana suelta) se calla en su sitio, con fundidos cortos.
        restos = [v["t"] for v in vistas if v["habla"] >= UMBRAL_HABLA or v["musica"] >= UMBRAL_MUSICA]
        if restos and len(restos) / max(1, len(vistas)) <= 0.25:
            callar(limpio, restos)
            hecho["callado"] = restos
            despues = resumen(escuchar(limpio))
            hecho["despues"] = despues
        if despues["hay_habla"] or despues["hay_musica"] or despues["habla"] > 0:
            hecho["modo"] = "silencio"
            hecho["motivo"] = (f"habla en el {int(antes['habla'] * 100)} % y no se pudo quitar del todo "
                               f"(queda en el {int(despues['habla'] * 100)} %)")
            limpio.unlink(missing_ok=True)
        else:
            hecho["modo"] = "sin-voces"
            hecho["archivo"] = str(limpio)
            hecho["motivo"] = (f"habla en el {int(antes['habla'] * 100)} %: quitada; quedan golpes y ambiente"
                               + (f" ({len(hecho['callado'])} ventanas de 3 s con restos de voz, calladas)"
                                  if hecho.get("callado") else ""))
    else:
        hecho["modo"] = "original"
        hecho["archivo"] = str(fuente)
        hecho["motivo"] = "sin música ni voces"
    marca.write_text(json.dumps(hecho, ensure_ascii=False, indent=1), encoding="utf-8")
    return hecho


if __name__ == "__main__":
    import sys
    print(json.dumps(limpiar_sonido(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False, indent=1))
