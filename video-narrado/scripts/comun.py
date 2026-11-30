"""
Lo común de la skill: el reloj de pasos, las opciones, las hojas de contacto, el masterizado, la portada, la música
sintetizada y la comprobación del video final. Solo Python (numpy, Pillow) y FFmpeg.
"""

import atexit
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

FUENTE = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "ariblk.ttf"  # Arial Black
FUENTE_RESPALDO = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arialbd.ttf"


# ---------------------------------------------------------------- básicos

def correr(*cmd, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        sys.exit(f"✗ falló {Path(str(cmd[0])).name}: {(r.stderr or r.stdout)[-1500:]}")
    return r


def guardar(archivo: Path, datos) -> None:
    """Un JSON entero o nada: temporal y reemplazo."""
    archivo.parent.mkdir(parents=True, exist_ok=True)
    tmp = archivo.with_name(archivo.name + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, archivo)


def opcion(args: list[str], nombre: str) -> str | None:
    """El valor que sigue a `nombre` en `args`, que se queda sin los dos; None si no viene."""
    if nombre not in args:
        return None
    i = args.index(nombre)
    if i + 1 >= len(args) or args[i + 1].startswith("--"):
        sys.exit(f"✗ {nombre} lleva su valor")
    valor = args[i + 1]
    del args[i:i + 2]
    return valor


def normal(s: str) -> str:
    """Una palabra como se compara: minúsculas, sin acentos ni signos («Niñez,» es «ninez»)."""
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9%$]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def duracion(archivo: Path) -> float:
    r = correr("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", archivo)
    return float(r.stdout.strip())


class Reloj:
    """Los pasos con su segundo («[  12 s] mezclo…»); al salir deja cuánto tardó cada uno en
    `revision/tiempos.json`."""

    def __init__(self, raiz: Path):
        self.raiz, self.inicio, self.pasos, self.video = raiz, time.time(), [], None
        atexit.register(self._cerrar)

    def paso(self, texto: str) -> None:
        ahora = time.time() - self.inicio
        if self.pasos:
            self.pasos[-1]["s"] = round(ahora - self.pasos[-1]["en"], 1)
        self.pasos.append({"paso": texto.split("\n")[0][:80], "en": round(ahora, 1)})
        print(f"[{ahora:5.0f} s] {texto}", flush=True)

    def listo(self, video: Path, mira: list[Path]) -> None:
        self.video = video
        self.paso(f"✓ listo: {video}\n  Mira " + " y ".join(str(m) for m in mira) + ".")

    def _cerrar(self) -> None:
        if not self.pasos or not (self.raiz / "revision").exists():
            return
        total = time.time() - self.inicio
        self.pasos[-1].setdefault("s", round(total - self.pasos[-1]["en"], 1))
        try:
            guardar(self.raiz / "revision" / "tiempos.json",
                    {"total": round(total, 1), "listo": bool(self.video),
                     "video": str(self.video) if self.video else None, "pasos": self.pasos})
        except OSError:
            pass


def _letra(tam: int):
    from PIL import ImageFont
    for f in (FUENTE, FUENTE_RESPALDO):
        if f.exists():
            return ImageFont.truetype(str(f), tam)
    return ImageFont.load_default(tam)


# ---------------------------------------------------------------- hojas de contacto

def _cuadro(video: Path, t: float, ancho: int):
    import io
    from PIL import Image
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video),
                        "-frames:v", "1", "-vf", f"scale={ancho}:-2", "-f", "image2pipe", "-vcodec", "png", "-"],
                       capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def hoja(video: Path, salida: Path, cada: float | None = None, tiempos: list[float] | None = None,
         rotulos: list[str] | None = None, columnas: int = 6, ancho: int = 260, zonas: bool = False) -> Path:
    """Una hoja de cuadros del video con su segundo arriba: uno `cada` tantos segundos, o en `tiempos`. Con `zonas`,
    pinta de rojo lo que tapan los botones de las redes (para ver que los subtítulos caen dentro)."""
    from PIL import Image, ImageDraw
    largo = duracion(video)
    if tiempos is None:
        tiempos, t = [], 0.0
        while t < largo - 0.05:
            tiempos.append(round(t, 2))
            t += cada or 1.5
    rotulos = rotulos or []
    cuadros = []
    for i, t in enumerate(tiempos):
        c = _cuadro(video, min(t, max(0.0, largo - 0.1)), ancho)
        if c is None:
            continue
        if zonas:
            capa = Image.new("RGBA", c.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(capa)
            w, h = c.size
            if h > w:  # vertical: arriba la barra, abajo el texto y los botones, a la derecha los iconos
                for caja in ((0, 0, w, int(h * 0.07)), (0, int(h * 0.78), w, h), (int(w * 0.86), 0, w, h),
                             (0, 0, int(w * 0.04), h)):
                    d.rectangle(caja, fill=(255, 30, 0, 110))
            else:
                m = int(min(w, h) * 0.05)
                for caja in ((0, 0, w, m), (0, h - m, w, h), (0, 0, m, h), (w - m, 0, w, h)):
                    d.rectangle(caja, fill=(255, 30, 0, 110))
            c = Image.alpha_composite(c.convert("RGBA"), capa).convert("RGB")
        cuadros.append((c, f"{t:.2f} s" + (f" {rotulos[i]}" if i < len(rotulos) else "")))
    if not cuadros:
        sys.exit(f"✗ no pude sacar cuadros de {video}")
    cw, ch = cuadros[0][0].size
    franja = 22
    filas = (len(cuadros) + columnas - 1) // columnas
    lienzo = Image.new("RGB", (columnas * (cw + 4), filas * (ch + franja + 4)), "black")
    d = ImageDraw.Draw(lienzo)
    letra = _letra(15)
    for i, (c, rot) in enumerate(cuadros):
        x, y = (i % columnas) * (cw + 4), (i // columnas) * (ch + franja + 4)
        d.rectangle((x, y, x + cw, y + franja), fill=(20, 20, 20))
        d.text((x + 4, y + 3), rot, fill=(255, 216, 74), font=letra)
        lienzo.paste(c, (x, y + franja))
    salida.parent.mkdir(parents=True, exist_ok=True)
    lienzo.save(salida)
    print(f"{salida} · {len(cuadros)} cuadros en {columnas}×{filas}")
    return salida


# ---------------------------------------------------------------- sonido

def masterizar(entrada: Path, salida: Path, lufs: float = -14.0, pico: float = -1.5) -> None:
    """Sonoridad de redes en dos pasadas (loudnorm lineal): −14 LUFS y el pico real por debajo de −1 dBTP."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(entrada), "-af",
                        f"loudnorm=I={lufs}:TP={pico}:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        sys.exit("✗ no pude medir la sonoridad de la mezcla")
    a = json.loads(m.group(0))
    filtro = (f"loudnorm=I={lufs}:TP={pico}:LRA=11:measured_I={a['input_i']}:measured_TP={a['input_tp']}:"
              f"measured_LRA={a['input_lra']}:measured_thresh={a['input_thresh']}:offset={a['target_offset']}:"
              f"linear=true,alimiter=limit={10 ** (pico / 20):.4f}:level=false")
    correr("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", entrada, "-af", filtro, "-ar", "48000",
           "-c:a", "pcm_s24le", salida)
    print(f"antes {a['input_i']} LUFS, pico {a['input_tp']} dBTP → {lufs} LUFS")


def musica(salida: Path, largo: float, semilla: int = 7) -> Path:
    """Música de fondo hecha aquí (sin derechos de nadie): un colchón de acordes lentos, un bajo suave y un arpegio
    tenue, en La menor, 70 BPM. Estéreo, 48 kHz."""
    import numpy as np
    import soundfile as sf
    sr, bpm = 48000, 70
    n = int(largo * sr) + sr
    t = np.arange(n) / sr
    rng = np.random.default_rng(semilla)
    compas = 4 * 60 / bpm
    acordes = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    izq, der = np.zeros(n), np.zeros(n)
    for k in range(int(largo / compas) + 2):
        a0 = int(k * compas * sr)
        if a0 >= n:
            break
        a1 = min(n, int((k + 1.15) * compas * sr))
        tt = t[: a1 - a0]
        env = np.minimum(1, tt / 1.2) * np.minimum(1, (tt[-1] - tt + 1e-3) / 1.0)
        notas = acordes[k % 4]
        for j, m in enumerate(notas):
            f = hz(m)
            onda = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt + 0.5)) * env * 0.09
            pan = 0.35 + 0.15 * j
            izq[a0:a1] += onda * (1 - pan)
            der[a0:a1] += onda * pan
        bajo = np.sin(2 * np.pi * hz(notas[0] - 12) * tt) * env * 0.12
        izq[a0:a1] += bajo
        der[a0:a1] += bajo
        for b in range(8):  # arpegio en corcheas
            s0 = a0 + int(b * compas / 8 * sr)
            if s0 >= n:
                break
            m = notas[[0, 1, 2, 1][b % 4]] + 12
            d = min(n - s0, int(0.9 * sr))
            td = np.arange(d) / sr
            nota = np.sin(2 * np.pi * hz(m) * td) * np.exp(-td * 4) * 0.05 * (0.7 + 0.3 * rng.random())
            p = 0.3 + 0.4 * rng.random()
            izq[s0:s0 + d] += nota * (1 - p)
            der[s0:s0 + d] += nota * p
    est = np.stack([izq, der], 1)
    # un poco de eco para que respire
    eco = int(0.32 * sr)
    est[eco:] += est[:-eco] * 0.25
    est = est[: int(largo * sr)]
    cola = min(len(est), int(2 * sr))
    est[-cola:] *= np.linspace(1, 0, cola)[:, None]
    est /= max(1e-6, np.abs(est).max()) / 0.5
    sf.write(str(salida), est.astype(np.float32), sr, subtype="PCM_24")
    return salida


# ---------------------------------------------------------------- portada

def portada(fondo: Path, salida: Path, titulo: str, horizontal: bool = False, color: str = "#ffd84a") -> Path:
    """El título grande, amarillo con contorno negro, sobre un cuadro del video algo oscurecido. Vertical: al centro
    del cuadro (1080×1920). Horizontal: miniatura de YouTube de 1280×720 con el título en la mitad izquierda."""
    from PIL import Image, ImageDraw, ImageEnhance
    img = Image.open(fondo).convert("RGB")
    if horizontal:
        img = img.resize((1280, 720))
    img = ImageEnhance.Brightness(img).enhance(0.72)
    w, h = img.size
    d = ImageDraw.Draw(img)
    caja_w = int(w * (0.46 if horizontal else 0.84))
    tam = int(h * (0.13 if horizontal else 0.065))
    palabras = titulo.split()
    while True:
        letra = _letra(tam)
        lineas, actual = [], ""
        for p in palabras:
            prueba = (actual + " " + p).strip()
            if d.textlength(prueba, font=letra) <= caja_w or not actual:
                actual = prueba
            else:
                lineas.append(actual)
                actual = p
        lineas.append(actual)
        if (all(d.textlength(l, font=letra) <= caja_w for l in lineas) and len(lineas) <= 4) or tam < 30:
            break
        tam = int(tam * 0.92)
    alto_l = int(tam * 1.12)
    y = (h - alto_l * len(lineas)) // 2 - (0 if horizontal else int(h * 0.05))
    borde = max(4, tam // 14)
    for l in lineas:
        lw = d.textlength(l, font=letra)
        x = int(w * 0.06) if horizontal else int((w - lw) / 2)
        d.text((x, y), l, font=letra, fill=color, stroke_width=borde, stroke_fill="black")
        y += alto_l
    img.save(salida)
    return salida


# ---------------------------------------------------------------- comprobar

def comprobar(video: Path, ancho: int, alto: int, fps: int = 30) -> bool:
    """Lo que debe cumplir el video final para subirlo: H.264, tamaño, fps, audio AAC estéreo 48 kHz, −14 LUFS,
    pico ≤ −1 dBTP, faststart y que no arranque en negro."""
    ok = True

    def linea(bien: bool | None, que: str, valor: str) -> None:
        nonlocal ok
        if bien is False:
            ok = False
        print(f"{'✔' if bien else ('·' if bien is None else '✗')} {que:<20} {valor}")

    p = json.loads(correr("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video).stdout)
    v = next((s for s in p["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
    if v is None:
        linea(False, "video", "no hay pista de video")
        return False
    linea(v["codec_name"] == "h264", "códec", f"{v['codec_name']} {v.get('profile', '')} {v.get('pix_fmt', '')}")
    linea((v["width"], v["height"]) == (ancho, alto), "tamaño", f"{v['width']}×{v['height']}")
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    linea(abs(num / den - fps) < 0.01, "fps", f"{num / den:g}")
    linea(None, "duración", f"{float(p['format']['duration']):.3f} s")
    if a is None:
        linea(False, "audio", "no hay audio")
    else:
        linea(a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000 and a["channels"] == 2, "audio",
              f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']} canales")
        r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-vn", "-af",
                            "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace").stderr
        resumen = r[r.rfind("Summary:"):]
        i = re.search(r"I:\s+(-?[\d.]+) LUFS", resumen)
        tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", resumen)
        if i:
            linea(abs(float(i.group(1)) + 14) <= 1.0, "sonoridad", f"{i.group(1)} LUFS  (objetivo -14)")
        if tp:
            linea(float(tp.group(1)) <= -1.0, "true peak", f"{tp.group(1)} dBTP  (≤ -1)")
    with open(video, "rb") as f:
        cabeza = f.read(1 << 20)
    moov, mdat = cabeza.find(b"moov"), cabeza.find(b"mdat")
    linea(moov != -1 and (mdat == -1 or moov < mdat), "faststart", "sí" if moov != -1 and moov < mdat else "no")
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-t", "1", "-i", str(video), "-vf",
                        "blackdetect=d=0.1:pix_th=0.08", "-an", "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace").stderr
    linea("black_start:0" not in r.replace(" ", ""), "arranque", "con imagen" if "black_start" not in r else "en negro")
    print(("Todo en orden: " if ok else "✗ Hay que arreglar lo marcado: ") + str(video))
    return ok
