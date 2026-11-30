"""
Video narrado: el video del usuario con una historia inventada encima, su voz, subtítulos palabra por palabra y la
portada. Se corre desde la carpeta del proyecto (la de `Carpeta:`), con el `python` del sistema.

    python <skill>/scripts/hacer.py analizar [--video <ruta>] [--sin-limpiar] [--con-caras]
    python <skill>/scripts/hacer.py persona mujer|hombre|nadie
    python <skill>/scripts/hacer.py narrador mujer|hombre|abuelo|abuela [--tema <tema>]
    python <skill>/scripts/hacer.py limpiar [--con-caras]
    python <skill>/scripts/hacer.py recortar --quitar <a-b,c-d,…|ninguno> [--sin-tapar]
    python <skill>/scripts/hacer.py --formato vertical|horizontal [--edge <voz> [--voz-distinta] | --audio <archivo>]
                                    [--original 0.2] [--velocidad +0%] [--musica [--pista <audio>]]
                                    [--subtitulos arriba|abajo | --sin-subtitulos] [--portada-t <segundo>]
                                    [--desde <segundo>]

`analizar` copia el video a `fuentes/original.<ext>`, lo mide y lo limpia (`limpiar`): corta los tramos donde sale el
rostro de una persona (YuNet, salvo `--con-caras`), los subtítulos y letras de paso (arriba o abajo), difumina las
marcas fijas y corta el relleno del final (negro, un cartel quieto, logos o letras). Deja `fuentes/editado.mp4` si
cambió algo, la hoja de lo que queda en `revision/hoja-original.png`, las hojas para comprobar la limpieza y
`revision/analisis.json` con cuántas palabras caben. `persona` apunta quién sale y `narrador` quién narra.

Sin `analizar`, hace el video, todo con código y sin gastar créditos: la voz (edge-tts, gratis, con el segundo de cada
palabra; o la grabación del usuario con `--audio`, alineada con Whisper), el sonido original sin música ni voces, el
video compuesto en el formato pedido, la mezcla, los subtítulos, la música sintetizada si se pide, la portada y la
comprobación. Deja `out/<carpeta>.mp4`, `portada.png` y `revision/hoja.png`.

`--original` es cuánto se oye el sonido original bajo la voz (0 lo quita; 0.2 por omisión).
"""

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from comun import (Reloj, comprobar, correr, duracion, guardar, hoja, masterizar, normal,  # noqa: E402
                   opcion, musica as hacer_musica, portada as hacer_portada)

VIDEOS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
TAMANOS = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}
EDGE_VOZ = "es-MX-JorgeNeural"
VOCES = {"mujer": "es-MX-DaliaNeural", "hombre": "es-MX-JorgeNeural", "nadie": None}
# Quién narra (lo elige el usuario): voz de edge-tts, su sexo, y cuánto más lenta y grave va. Edge no tiene voces de
# ancianos: el abuelo y la abuela son Jorge y Dalia más lentos y graves, con un temblor leve (vibrato de ffmpeg).
NARRADORES = {
    "mujer": {"voz": "es-MX-DaliaNeural", "sexo": "mujer", "rate": 0, "pitch": 0, "temblor": 0.0},
    "hombre": {"voz": "es-MX-JorgeNeural", "sexo": "hombre", "rate": 0, "pitch": 0, "temblor": 0.0},
    "abuelo": {"voz": "es-MX-JorgeNeural", "sexo": "hombre", "rate": -14, "pitch": -14, "temblor": 0.07},
    "abuela": {"voz": "es-MX-DaliaNeural", "sexo": "mujer", "rate": -12, "pitch": -12, "temblor": 0.07},
}
# Emociones del guion (`[triste] …`): cuánto cambia la velocidad (%), el tono (Hz) y el volumen (%), y el silencio que
# deja después (s). Los altos y bajos salen de pasar de una a otra; cada tramo dura hasta la siguiente marca.
EMOCIONES = {
    "normal":   (0, 0, 0, 0.25),
    "calma":    (-6, -2, -5, 0.35),
    "ternura":  (-8, 2, -8, 0.35),
    "triste":   (-14, -6, -12, 0.5),
    "susurro":  (-10, -4, -35, 0.4),
    "tension":  (-8, -3, -5, 0.45),
    "miedo":    (6, 5, -10, 0.3),
    "terror":   (10, 8, 5, 0.3),
    "emocion":  (8, 6, 8, 0.2),
    "enojo":    (8, 2, 20, 0.25),
    "grito":    (12, 10, 30, 0.3),
    "ironia":   (-4, 3, 0, 0.35),
    "sorpresa": (0, 10, 12, 0.4),
    "giro":     (-10, -4, 5, 0.7),
    "remate":   (-12, -5, 0, 0.6),
}
SINONIMOS = {"tensión": "tension", "suspenso": "tension", "emoción": "emocion", "alegria": "emocion",
             "alegría": "emocion", "ironía": "ironia", "secreto": "susurro", "rabia": "enojo", "llanto": "triste",
             "nostalgia": "ternura", "panico": "terror", "pánico": "terror"}
MARCA = re.compile(r"\[pausa(?:\s+([\d.,]+))?\]|\[([^\]]+)\]", re.IGNORECASE)  # 1: segundos de pausa; 2: emoción
PALABRAS_POR_SEGUNDO = 2.1  # con emociones y pausas la voz va más despacio que plana (2,5)
INICIO = 0.4  # la voz entra a los 0,4 s
COLA = 0.8    # y el video sigue 0,8 s después de la última palabra
LENTO_MAX = 1.3  # si la voz no cabe, el video se alarga hasta un 30 % más lento
CRF = 26  # calidad de x264: con videos de celular o de redes se ve igual que a 22 y pesa un tercio menos


# ---------------------------------------------------------------- analizar

def buscar_video(raiz: Path, pedido: str | None) -> Path:
    if pedido:
        v = Path(pedido).expanduser()
        if not v.exists():
            sys.exit(f"✗ No encuentro el video {v}.")
        return v
    hechos = list((raiz / "fuentes").glob("original.*"))
    if hechos:
        return hechos[0]
    cands = [p for d in (raiz, raiz / "fuentes") if d.exists() for p in d.iterdir()
             if p.is_file() and p.suffix.lower() in VIDEOS]
    if not cands:
        sys.exit(f"✗ No hay ningún video en {raiz}: pon el video en esa carpeta o pásalo con --video <ruta>.")
    if len(cands) > 1:
        sys.exit("✗ Hay varios videos; di cuál con --video:\n  " + "\n  ".join(str(c) for c in cands))
    return cands[0]


def medir(video: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                       capture_output=True, text=True, encoding="utf-8", check=True)
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if not v:
        sys.exit(f"✗ {video.name} no tiene imagen.")
    ancho, alto = int(v["width"]), int(v["height"])
    giro = 0
    for sd in v.get("side_data_list", []):
        if "rotation" in sd:
            giro = int(sd["rotation"])
    giro = int(v.get("tags", {}).get("rotate", giro))
    if abs(giro) % 180 == 90:
        ancho, alto = alto, ancho
    num, _, den = v.get("avg_frame_rate", "30/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return {"duracion": round(float(d["format"]["duration"]), 2), "ancho": ancho, "alto": alto,
            "fps": round(fps, 2), "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def volumen_medio(video: Path) -> float:
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", str(video), "-vn", "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"mean_volume:\s*(-?[\d.]+)", r.stderr)
    return float(m.group(1)) if m else -99.0


def analizar(raiz: Path, args: list[str]) -> None:
    reloj = Reloj(raiz)
    origen = buscar_video(raiz, opcion(args, "--video"))
    (raiz / "fuentes").mkdir(exist_ok=True)
    destino = raiz / "fuentes" / f"original{origen.suffix.lower()}"
    if origen.resolve() != destino.resolve():
        reloj.paso(f"copio {origen.name} a fuentes/")
        for viejo in (raiz / "fuentes").glob("original.*"):
            viejo.unlink()
        shutil.copy2(origen, destino)
    info = medir(destino)
    info["archivo"] = destino.name

    reloj.paso("hoja de contacto del video…")
    cada = max(0.5, round(info["duracion"] / 30, 2))
    hoja_o = raiz / "revision" / "hoja-original.png"
    hoja(destino, hoja_o, cada=cada, columnas=6 if info["alto"] > info["ancho"] else 5, ancho=260)
    info["hoja"] = "revision/hoja-original.png"
    info["hoja_cada"] = cada
    if info["audio"]:
        info["volumen"] = volumen_medio(destino)
    util = max(1.0, info["duracion"] - INICIO - COLA)
    info["palabras_objetivo"] = int(util * PALABRAS_POR_SEGUNDO * 0.92)
    info["palabras_max"] = int(util * LENTO_MAX * PALABRAS_POR_SEGUNDO * 0.92)
    guardar(raiz / "revision" / "analisis.json", info)
    if "--sin-limpiar" not in args:
        info = limpiar(raiz, info, reloj, caras="--con-caras" not in args)
    reloj.paso(f"✓ analizado: {info['duracion']} s, {info['ancho']}x{info['alto']}, "
               f"{'con' if info['audio'] else 'sin'} sonido.\n"
               f"  La historia: unas {info['palabras_objetivo']} palabras (máximo {info['palabras_max']}).\n"
               f"  Mira {hoja_o} (un cuadro cada {cada} s).\n"
               f"  Luego, quién sale: hacer.py persona mujer|hombre|nadie.")


# ---------------------------------------------------------------- el guion y la voz

def leer_guion(raiz: Path) -> tuple[str, str]:
    g = raiz / "guion.md"
    if not g.exists():
        sys.exit("✗ Falta guion.md (# Título y la historia en párrafos).")
    titulo, partes = "", []
    for linea in g.read_text(encoding="utf-8").splitlines():
        s = linea.strip()
        if s.startswith("#"):
            titulo = titulo or s.lstrip("#").strip()
        elif s:
            partes.append(s)
    crudo = re.sub(r"\s+", " ", " ".join(partes)).strip()
    texto = re.sub(r"\s+", " ", MARCA.sub(" ", crudo)).strip()
    if not titulo or not texto:
        sys.exit("✗ guion.md lleva `# Título` en la primera línea y la historia debajo.")
    return titulo, texto


def tramos_del_guion(raiz: Path) -> list[dict]:
    """La historia en tramos con su emoción: `[triste] Nunca volvió.` va triste hasta la siguiente marca; `[pausa]`
    (o `[pausa 1.5]`) deja un silencio. Sin marcas, un solo tramo normal."""
    lineas = [s.strip() for s in (raiz / "guion.md").read_text(encoding="utf-8").splitlines()]
    crudo = re.sub(r"\s+", " ", " ".join(s for s in lineas if s and not s.startswith("#"))).strip()
    tramos, emo, pos = [], "normal", 0
    for m in list(MARCA.finditer(crudo)) + [None]:
        trozo = crudo[pos:m.start() if m else len(crudo)].strip()
        if trozo:
            tramos.append({"emo": emo, "texto": trozo, "pausa": 0.0})
        if m is None:
            break
        pos = m.end()
        if m.group(2) is None:  # [pausa] o [pausa n]
            n = float((m.group(1) or "0.8").replace(",", "."))
            if tramos:
                tramos[-1]["pausa"] += n
            continue
        nombre = m.group(2).strip().lower()
        nombre = SINONIMOS.get(nombre, nombre)
        if nombre not in EMOCIONES:
            sys.exit(f"✗ guion.md: no conozco la emoción [{m.group(2)}]. Usa una de: {', '.join(EMOCIONES)}.")
        emo = nombre
    return tramos


def _edge(texto: str, voz: str, ajuste: dict, mp3: Path) -> list[dict]:
    """Un tramo con edge-tts (gratis, sin cuenta): el audio y el segundo de cada palabra (WordBoundary)."""
    import asyncio
    import edge_tts

    async def pedir():
        c = edge_tts.Communicate(texto, voz, rate=ajuste["rate"], pitch=ajuste["pitch"], volume=ajuste["volume"],
                                 boundary="WordBoundary")
        palabras = []
        with open(mp3, "wb") as f:
            async for trozo in c.stream():
                if trozo["type"] == "audio":
                    f.write(trozo["data"])
                elif trozo["type"] == "WordBoundary":
                    s = trozo["offset"] / 1e7
                    palabras.append({"w": trozo["text"], "s": round(s, 3), "e": round(s + trozo["duration"] / 1e7, 3)})
        return palabras

    for intento in range(3):
        try:
            return asyncio.run(pedir())
        except Exception as e:  # la red se cae a veces: dos reintentos
            if intento == 2:
                sys.exit(f"✗ edge-tts no respondió ({e}). ¿Hay internet?")
    return []


def voz_edge(raiz: Path, tramos: list[dict], voz: str, velocidad: str, narrador: dict,
             reloj: Reloj) -> tuple[Path, list[dict]]:
    """edge-tts tramo por tramo, cada uno con su velocidad, tono y volumen según su emoción, unidos con sus silencios.
    Devuelve la voz y el segundo de cada palabra (de edge-tts mismo, sin transcribir). Cada tramo se guarda: si
    cambia una frase, solo se rehace esa."""
    import hashlib
    carpeta = raiz / "fuentes" / "voz"
    (carpeta / "tramos").mkdir(parents=True, exist_ok=True)
    wav, marca, dichas = carpeta / "voz.wav", carpeta / "voz.json", carpeta / "palabras.json"
    clave = {"voz": voz, "velocidad": velocidad, "narrador": narrador, "tramos": tramos}
    if wav.exists() and dichas.exists() and marca.exists() and json.loads(marca.read_text(encoding="utf-8")) == clave:
        return wav, json.loads(dichas.read_text(encoding="utf-8"))
    reloj.paso(f"voz de edge-tts ({voz}, {len(tramos)} tramos con emoción)…")
    base = int(re.sub(r"[^\d-]", "", velocidad) or 0) + narrador["rate"]
    partes, palabras, desde = [], [], 0.0
    for t in tramos:
        r, p, v, silencio = EMOCIONES[t["emo"]]
        ajuste = {"rate": f"{base + r:+d}%", "pitch": f"{narrador['pitch'] + p:+d}Hz", "volume": f"{v:+d}%"}
        nombre = hashlib.sha1(json.dumps([voz, ajuste, narrador["temblor"], t["texto"]]).encode()).hexdigest()[:16]
        pedazo, sus = carpeta / "tramos" / f"{nombre}.wav", carpeta / "tramos" / f"{nombre}.json"
        if not (pedazo.exists() and sus.exists()):
            mp3 = carpeta / "tramos" / "_t.mp3"
            ps = _edge(t["texto"], voz, ajuste, mp3)
            filtro = "aresample=48000"
            if narrador["temblor"]:
                filtro += f",vibrato=f=5.5:d={narrador['temblor']}"
            correr("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", mp3, "-af", filtro, "-ac", "1", pedazo)
            mp3.unlink(missing_ok=True)
            guardar(sus, ps)
        largo = duracion(pedazo)
        for q in json.loads(sus.read_text(encoding="utf-8")):
            palabras.append({"w": q["w"], "s": round(q["s"] + desde, 3), "e": round(q["e"] + desde, 3)})
        partes.append((pedazo, silencio + t["pausa"]))
        desde += largo + silencio + t["pausa"]
    entradas, filtros = [], []
    for i, (pedazo, silencio) in enumerate(partes):
        entradas += ["-i", pedazo]
        filtros.append(f"[{i}:a]apad=pad_dur={silencio:.2f}[p{i}]")
    une = "".join(f"[p{i}]" for i in range(len(partes)))
    correr("ffmpeg", "-nostdin", "-v", "error", "-y", *entradas, "-filter_complex",
           ";".join(filtros) + f";{une}concat=n={len(partes)}:v=0:a=1[a]", "-map", "[a]", "-ar", "48000", wav)
    guardar(dichas, palabras)
    guardar(marca, clave)
    return wav, palabras


def voz_propia(raiz: Path, audio: Path, reloj: Reloj) -> tuple[Path, list[dict]]:
    """La grabación del usuario y el segundo de cada palabra, con Whisper (transformers, en la computadora; la primera
    vez baja `openai/whisper-small`)."""
    carpeta = raiz / "fuentes" / "voz"
    carpeta.mkdir(parents=True, exist_ok=True)
    wav, dichas = carpeta / "voz.wav", carpeta / "palabras.json"
    marca = carpeta / "voz.json"
    clave = {"audio": str(audio), "tam": audio.stat().st_size}
    if wav.exists() and dichas.exists() and marca.exists() and json.loads(marca.read_text(encoding="utf-8")) == clave:
        return wav, json.loads(dichas.read_text(encoding="utf-8"))
    reloj.paso("tu voz: la limpio y busco el segundo de cada palabra (Whisper)…")
    correr("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", audio, "-vn", "-ac", "1", "-ar", "48000",
           "-af", "silenceremove=start_periods=1:start_threshold=-45dB", wav)
    import numpy as np
    import torch
    from transformers import pipeline
    crudo = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f",
                            "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(crudo, np.float32)
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small",
                   device=0 if torch.cuda.is_available() else -1)
    r = asr({"raw": x, "sampling_rate": 16000}, return_timestamps="word", chunk_length_s=30,
            generate_kwargs={"language": "spanish", "task": "transcribe"})
    palabras = [{"w": c["text"].strip(), "s": round(c["timestamp"][0], 3),
                 "e": round(c["timestamp"][1] if c["timestamp"][1] is not None else c["timestamp"][0] + 0.3, 3)}
                for c in r["chunks"] if c["text"].strip()]
    guardar(dichas, palabras)
    guardar(marca, clave)
    return wav, palabras


# ---------------------------------------------------------------- subtítulos

def con_letra_del_guion(ps: list[dict], texto: str) -> list[dict]:
    """Los tiempos de la voz con las palabras tal como están en guion.md (con su puntuación, y en una grabación lo que
    el transcriptor oyó mal): se emparejan y, donde el tramo tiene el mismo número de palabras, manda el guion."""
    from difflib import SequenceMatcher
    guion = texto.split()
    a, b = [normal(p["w"]) for p in ps], [normal(w) for w in guion]
    salida = [dict(p) for p in ps]
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op in ("equal", "replace") and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                salida[i1 + k]["w"] = guion[j1 + k]
    return salida


def frases(ps: list[dict], salida: Path, reloj: Reloj) -> None:
    """En qué segundo del video empieza y acaba cada frase (ya con la entrada de la voz): se compara con la hoja de
    `analizar` para ver si cada frase cae en su escena, sin abrir el video."""
    filas, actual = [], []
    for p in ps:
        actual.append(p)
        if re.search(r"[.!?…:]$", p["w"]):
            filas.append(actual)
            actual = []
    if actual:
        filas.append(actual)
    texto = "\n".join(f"{f[0]['s'] + INICIO:6.1f} – {f[-1]['e'] + INICIO:5.1f} s  {' '.join(q['w'] for q in f)}"
                      for f in filas)
    salida.write_text(texto + "\n", encoding="utf-8", newline="\n")
    reloj.paso("cada frase, en el segundo del video en que se dice:\n" + texto)


def tiempo_ass(s: float) -> str:
    cs = max(0, int(round(s * 100)))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def renglones(palabras: list[dict], maximo: int) -> list[list[dict]]:
    grupos, actual = [], []
    for i, p in enumerate(palabras):
        actual.append(p)
        siguiente = palabras[i + 1] if i + 1 < len(palabras) else None
        corta = re.search(r"[.,;:!?…]$", p["w"]) or len(actual) >= maximo
        pausa = siguiente and siguiente["s"] - p["e"] > 0.45
        if corta or pausa or not siguiente:
            grupos.append(actual)
            actual = []
    return grupos


def escribir_ass(palabras: list[dict], ancho: int, alto: int, vertical: bool, desfase: float, salida: Path,
                 lugar: str = "arriba") -> None:
    """`lugar`: «abajo» (vertical: terminan a los 1250 px; horizontal: tercio de abajo) o «arriba» (vertical: empiezan
    a los 300 px, bajo la barra de TikTok; horizontal: dentro del margen de arriba)."""
    tam = 100 if vertical else 108
    if lugar == "arriba":
        alineado, margen_v = 8, (300 if vertical else 80)
    else:
        alineado, margen_v = 2, (alto - 1250 if vertical else 120)
    izq, der = (110, 200) if vertical else (200, 200)
    lineas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {ancho}", f"PlayResY: {alto}", "WrapStyle: 0",
        "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Sub,Arial Black,{tam},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,7,3,{alineado},"
        f"{izq},{der},{margen_v},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    maximo = 3 if vertical else 4
    grupos = renglones(palabras, maximo)
    for g_i, grupo in enumerate(grupos):
        fin_grupo = grupo[-1]["e"] + 0.25
        if g_i + 1 < len(grupos):
            fin_grupo = min(fin_grupo + 0.3, grupos[g_i + 1][0]["s"])
        for i, p in enumerate(grupo):
            ini = p["s"]
            fin = grupo[i + 1]["s"] if i + 1 < len(grupo) else fin_grupo
            # La animación de entrada: cada renglón nace chico y crece con un rebote (75 % → 108 % → 100 %), y cada
            # palabra aparece cuando se dice, en amarillo y desde transparente; las que faltan ya ocupan su lugar,
            # invisibles, para que el renglón no se mueva al irse llenando. Las ya dichas quedan en blanco.
            partes = []
            for j, q in enumerate(grupo):
                if j < i:
                    partes.append("{\\alpha&H00&\\c&HFFFFFF&}" + q["w"])
                elif j == i:
                    partes.append("{\\c&H00D8FF&\\alpha&HFF&\\t(0,120,\\alpha&H00&)}" + q["w"])
                else:
                    partes.append("{\\alpha&HFF&}" + q["w"])
            entra = ("{\\fscx75\\fscy75\\t(0,110,\\fscx108\\fscy108)\\t(110,200,\\fscx100\\fscy100)}"
                     if i == 0 else "")
            lineas.append(f"Dialogue: 0,{tiempo_ass(ini + desfase)},{tiempo_ass(fin + desfase)},Sub,,0,0,0,,"
                          f"{entra}{' '.join(partes)}")
    salida.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- la imagen y el sonido

def filtro_imagen(info: dict, ancho: int, alto: int, lento: float, total: float, subtitulos: str | None) -> str:
    """El video compuesto en su formato: si su forma se parece, llena el cuadro; si no, va entero sobre él mismo
    desenfocado (nunca recortado a la mitad ni con barras negras)."""
    tiempo = f"setpts={lento:.4f}*PTS," if lento > 1.001 else ""
    parecido = abs(math.log((info["ancho"] / info["alto"]) / (ancho / alto))) < math.log(1.25)
    llenar = f"scale={ancho}:{alto}:force_original_aspect_ratio=increase,crop={ancho}:{alto},setsar=1"
    if parecido:
        f = f"[0:v]{tiempo}{llenar}"
    else:
        vertical = alto > ancho
        y = f"({alto}-h)*0.32" if vertical else f"({alto}-h)/2"
        f = (f"[0:v]{tiempo}split[a][b];[a]{llenar},boxblur=40:3,eq=brightness=-0.12:saturation=1.1[fondo];"
             f"[b]scale={ancho}:{alto}:force_original_aspect_ratio=decrease,setsar=1[frente];"
             f"[fondo][frente]overlay=({ancho}-w)/2:{y}")
    f += f",fps=30,tpad=stop_mode=clone:stop_duration={total:.2f},trim=duration={total:.3f},format=yuv420p"
    if subtitulos:
        f += f",subtitles={subtitulos}"
    return f + "[v]"


def mezclar(raiz: Path, original: Path, info: dict, voz: Path, ganancia: float, lento: float, total: float,
            salida: Path, desde: float = 0.0, pista: Path | None = None) -> None:
    """La voz encima; debajo, el sonido original (ya sin música ni voces) y la música si la hay, que se apartan
    cuando habla (sidechain). Sin masterizar."""
    retraso = int(INICIO * 1000)
    entradas = ["-i", str(voz)]
    fondos = []
    if info["audio"] and ganancia > 0:
        tempo = f"atempo={1 / lento:.4f}," if lento > 1.001 else ""
        entradas += ["-ss", f"{desde:.3f}", "-i", str(original)]
        fondos.append(f"[{len(fondos) + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,{tempo}"
                      f"volume={ganancia}")
    if pista:
        entradas += ["-stream_loop", "-1", "-i", str(pista)]
        fondos.append(f"[{len(fondos) + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.35,"
                      f"atrim=duration={total:.3f},afade=t=out:st={max(0, total - 2):.2f}:d=2")
    voz_f = f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={retraso}|{retraso}"
    if not fondos:
        f = f"{voz_f},apad,atrim=duration={total:.3f}[a]"
    else:
        n = len(fondos)
        f = f"{voz_f},asplit={n + 1}[v0]" + "".join(f"[v{i + 1}]" for i in range(n)) + ";"
        for i, fondo in enumerate(fondos):
            f += (f"{fondo}[f{i}];[f{i}][v{i + 1}]sidechaincompress=threshold=0.02:ratio=6:attack=30:release=500"
                  f"[d{i}];")
        f += ("[v0]" + "".join(f"[d{i}]" for i in range(n)) +
              f"amix=inputs={n + 1}:normalize=0:duration=longest,apad,atrim=duration={total:.3f}[a]")
    correr("ffmpeg", "-nostdin", "-v", "error", "-y", *entradas, "-filter_complex", f, "-map", "[a]",
           "-c:a", "pcm_s24le", "-ar", "48000", salida)


# ---------------------------------------------------------------- limpieza: letras, marcas y el final

ZONAS = {"abajo": (0.66, 0.92), "arriba": (0.04, 0.30)}
# Pixeles de letra por cuadro, a 720 px de ancho, blanco neutro con contorno negro de verdad: los subtítulos dan de 1385
# («carrots») a 7000; el chorro de una manguera hasta 661, una rejilla 113 y una manta bordada (blanco sobre rojo) 56.
UMBRAL = 1000
TAPAR_DESDE = 0.3  # una marca que está más del 30 % del video no se corta (se iría el video): se difumina
FINAL_MAX = 0.25   # del final se corta como mucho la cuarta parte del video
# Rostros: YuNet (OpenCV, `modelos/`), a 5 cuadros por segundo y 360 px de ancho. Una cara de verdad da de 0,80 a 0,93
# y dura; un tazón o una mano dan destellos de 0,6-0,8 en uno o dos cuadros, que `tramos_de` (3 de 5) descarta.
CARAS_MODELO = Path(__file__).resolve().parents[1] / "modelos" / "face_detection_yunet_2023mar.onnx"
CARA_PUNTAJE = 0.8  # para que cuente como cara
CARA_DEBIL = 0.6    # pegado a una cara ya encontrada, basta esto (la misma persona de lado o agachada da 0,66-0,75)
CARA_MARGEN = 0.3   # sin cambio de plano cerca, se corta además 0,3 s antes y después, para que no asome media cara
CARA_PLANO = 2.0    # si hay un cambio de plano a menos de 2 s, el corte llega hasta él
PLANO_DIF = 40      # diferencia media entre cuadros (gris, 0-255) que marca un cambio de plano


def leer_cuadros(video: Path, franja: tuple[float, float], fps: int = 10, desde: float = 0.0):
    """Los cuadros de la franja en color, a 720 px de ancho; dónde empieza la franja y el factor a pixeles del video."""
    import numpy as np
    m = medir(video)
    ancho = 720
    alto_total = int(round(m["alto"] * ancho / m["ancho"] / 2)) * 2
    y0, y1 = int(alto_total * franja[0]), int(alto_total * franja[1])
    crudo = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{desde:.3f}", "-i", str(video), "-vf",
                            f"fps={fps},scale={ancho}:{alto_total},crop={ancho}:{y1 - y0}:0:{y0},format=rgb24",
                            "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(crudo, np.uint8).reshape(-1, y1 - y0, ancho, 3), y0, m["ancho"] / ancho


def mascara(f):
    """Pixeles blancos neutros con un contorno negro de verdad a 2-3 px: el trazo de una letra quemada."""
    import numpy as np
    blanco, oscuro = f.min(axis=2) > 200, f.max(axis=2) < 60
    vecino = np.zeros_like(blanco)
    for d in (2, 3):
        vecino[:, d:] |= oscuro[:, :-d]
        vecino[:, :-d] |= oscuro[:, d:]
        vecino[d:, :] |= oscuro[:-d, :]
        vecino[:-d, :] |= oscuro[d:, :]
    return blanco & vecino


def letras_en(f) -> dict:
    """Las letras de un cuadro: pixeles blancos neutros con un contorno negro a 2-3 px (el color descarta un bordado
    blanco sobre rojo o el brillo del agua), solo si van juntas en renglones (más
    de la mitad en 80 px de alto: medido de 0,58 a 0,88 en subtítulos; un chorro de agua o una rejilla de parrilla se
    reparten, de 0,30 a 0,39). Su cantidad y su caja."""
    import numpy as np
    borde = mascara(f)
    total = int(borde.sum())
    if total < UMBRAL / 2:
        return {"n": 0}
    filas = borde.sum(axis=1)
    if np.convolve(filas, np.ones(min(80, len(filas))), mode="valid").max() / total < 0.5:
        return {"n": 0}
    ys, xs = np.nonzero(borde)
    return {"n": total, "caja": [int(np.percentile(xs, 2)), int(np.percentile(ys, 2)),
                                 int(np.percentile(xs, 98)), int(np.percentile(ys, 98))]}


def tramos_de(encendido: list[bool], fps: int = 10) -> list[list[float]]:
    """Tramos donde 3 de cada 5 cuadros están encendidos; dos tramos a menos de 0,6 s se juntan."""
    tramos, ini = [], None
    for i in range(len(encendido)):
        hay = sum(encendido[max(0, i - 2):i + 3]) >= 3
        if hay and ini is None:
            ini = i
        if not hay and ini is not None:
            tramos.append([ini / fps, i / fps])
            ini = None
    if ini is not None:
        tramos.append([ini / fps, len(encendido) / fps])
    juntos = []
    for a, b in tramos:
        if juntos and a - juntos[-1][1] < 0.6:
            juntos[-1][1] = b
        else:
            juntos.append([a, b])
    return [[round(max(0, a - 0.1), 2), round(b + 0.1, 2)] for a, b in juntos]


def final_sobrante(video: Path, dura: float) -> float | None:
    """Desde qué segundo el final es relleno hasta el último cuadro: negro, una placa quieta (logo, cartel) o letras en
    cualquier parte del cuadro. None si el video acaba en imagen de verdad."""
    import numpy as np
    desde = max(0.0, dura - min(15.0, dura * FINAL_MAX))
    cuadros, _, _ = leer_cuadros(video, (0.0, 1.0), desde=desde)
    if not len(cuadros):
        return None
    chico = [c[::4, ::4].mean(axis=2) for c in cuadros]
    igual = [bool(np.abs(chico[i] - chico[i - 1]).mean() < 0.8) if i else False for i in range(len(chico))]
    malo = []
    for i, c in enumerate(cuadros):
        negro = chico[i].mean() < 22
        # quieto con el de antes o con el de después: así cuenta también el primer cuadro de un cartel fijo
        quieto = igual[i] or (i + 1 < len(igual) and igual[i + 1])
        malo.append(bool(negro or quieto or letras_en(c)["n"] > UMBRAL))
    i = len(malo)
    while i > 0 and malo[i - 1]:
        i -= 1
    corte = desde + i / 10
    return round(corte, 2) if dura - corte >= 0.3 else None


def caras_de(video: Path, dura: float) -> list[list[float]] | None:
    """Los tramos donde sale el rostro de una persona (de frente o de lado), con su margen. None si no hay detector."""
    import numpy as np
    try:
        import cv2
        if not CARAS_MODELO.exists() or not hasattr(cv2, "FaceDetectorYN"):
            return None
    except ImportError:
        return None
    m = medir(video)
    ancho = 360
    alto = int(round(m["alto"] * ancho / m["ancho"] / 2)) * 2
    crudo = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-vf",
                            f"fps=5,scale={ancho}:{alto},format=bgr24", "-f", "rawvideo", "-"],
                           capture_output=True, check=True).stdout
    cuadros = np.frombuffer(crudo, np.uint8).reshape(-1, alto, ancho, 3)
    det = cv2.FaceDetectorYN.create(str(CARAS_MODELO), "", (ancho, alto), CARA_DEBIL, 0.3, 50)
    puntaje = []
    for c in cuadros:
        _, vistas = det.detect(np.ascontiguousarray(c))
        puntaje.append(0.0 if vistas is None else float(vistas[:, -1].max()))
    # Cambios de plano: la diferencia media entre cuadros seguidos (en gris, chico) salta de ~12 a 45-80.
    gris = cuadros[:, ::4, ::4].mean(axis=3)
    dif = np.abs(np.diff(gris, axis=0)).mean(axis=(1, 2))
    nuevo = {i + 1 for i, x in enumerate(dif) if x > PLANO_DIF}  # cuadros que abren un plano
    planos = sorted(k / 5 for k in nuevo)
    n, tramos = len(puntaje), []
    for a, b in tramos_de([p >= CARA_PUNTAJE for p in puntaje], fps=5):
        # Se alarga mientras la cara siga ahí con menos puntaje (de lado, agachado), con huecos de hasta 2 cuadros.
        i, j = int(round(a * 5)), min(n - 1, int(round(b * 5)))
        while i < j and puntaje[i] < CARA_PUNTAJE:  # `tramos_de` deja margen: se vuelve al primer y último cuadro
            i += 1
        while j > i and puntaje[j] < CARA_PUNTAJE:
            j -= 1
        # Sin pasar de un cambio de plano: lo débil del plano siguiente ya es otra cosa (un tazón, una tetera).
        while (i > 0 and i not in nuevo
               and any(puntaje[k] >= CARA_DEBIL for k in range(max(0, i - 3), i)
                       if not any(m in nuevo for m in range(k + 1, i + 1)))):
            i -= 1
        while (j < n - 1 and j + 1 not in nuevo
               and any(puntaje[k] >= CARA_DEBIL for k in range(j + 1, min(n, j + 4))
                       if not any(m in nuevo for m in range(j + 1, k + 1)))):
            j += 1
        a, b = i / 5, (j + 1) / 5
        # Y llega hasta el cambio de plano si está cerca: el plano con la persona se va entero.
        antes = [p for p in planos if a - CARA_PLANO <= p <= a + 0.2]
        despues = [p for p in planos if b - 0.01 <= p <= b + CARA_PLANO]
        a = max(antes) - 0.2 if antes else a - CARA_MARGEN
        b = min(despues) if despues else b + CARA_MARGEN
        tramos.append([round(max(0.0, a), 2), round(min(dura, b), 2)])
    juntos = []
    for a, b in tramos:
        if juntos and a <= juntos[-1][1] + 0.3:
            juntos[-1][1] = max(juntos[-1][1], b)
        else:
            juntos.append([a, b])
    return juntos


def detectar(video: Path, reloj: Reloj, caras: bool = True) -> dict:
    """Lo que hay que quitar o tapar del video entero: rostros de personas, subtítulos y letras de paso (se cortan),
    marcas fijas (se difuminan) y el relleno del final (se corta)."""
    dura = medir(video)["duracion"]
    cortar, tapar, con_cara = [], [], []
    if caras:
        reloj.paso("busco rostros de personas…")
        con_cara = caras_de(video, dura)
        if con_cara is None:
            reloj.paso("⚠ sin detector de rostros (falta OpenCV o modelos/face_detection_yunet_2023mar.onnx): "
                       "no se cortan las caras.")
            con_cara = []
        cortar += con_cara
    for zona, franja in ZONAS.items():
        reloj.paso(f"busco letras y marcas {zona}…")
        cuadros, y0, escala = leer_cuadros(video, franja)
        vistos = [letras_en(c) for c in cuadros]
        for a, b in tramos_de([v["n"] > UMBRAL for v in vistos]):
            if b - a >= dura * TAPAR_DESDE:
                # La caja de la marca: los pixeles de letra que están en al menos la mitad de sus cuadros (lo que
                # aparece de paso, como un reflejo, no la agranda).
                import numpy as np
                idx = [i for i in range(int(a * 10), min(int(b * 10), len(cuadros))) if vistos[i]["n"] > UMBRAL]
                cuenta = sum(mascara(cuadros[i]).astype(np.uint16) for i in idx)
                ys, xs = np.nonzero(cuenta >= len(idx) / 2)
                if not len(xs):
                    continue
                x0, x1, ya, yb = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
                tapar.append({"zona": zona, "de": a, "a": b,
                              "caja": [int((x0 - 12) * escala), int((y0 + ya - 12) * escala),
                                       int((x1 - x0 + 24) * escala), int((yb - ya + 24) * escala)]})
            else:
                cortar.append([a, b])
    reloj.paso("miro el final…")
    final = final_sobrante(video, dura)
    if final is not None:
        cortar.append([final, dura])
    juntos = []
    for a, b in sorted(cortar):
        if juntos and a <= juntos[-1][1] + 0.3:
            juntos[-1][1] = max(juntos[-1][1], b)
        else:
            juntos.append([a, b])
    if final is not None and juntos and juntos[-1][1] >= dura - 0.01:
        final = juntos[-1][0]
    return {"duracion": dura, "cortar": juntos, "tapar": tapar, "final": final, "caras": con_cara}


def sin_recortar(raiz: Path, info: dict) -> Path:
    return raiz / "fuentes" / info.get("archivo_sin_recortar", info["archivo"])


def aplicar(raiz: Path, info: dict, cortar: list[list[float]], tapar: list[dict], reloj: Reloj) -> dict:
    """Deja `fuentes/editado.mp4` sin los tramos de `cortar` y con las cajas de `tapar` difuminadas (o vuelve al
    video entero si no hay nada), y pone al día `analisis.json`, la hoja y las palabras que caben."""
    entero = sin_recortar(raiz, info)
    m = medir(entero)
    largo = m["duracion"]
    quedan, desde = [], 0.0
    for q0, q1 in sorted(cortar) + [[largo, largo]]:
        if q0 - desde > 0.15:
            quedan.append((round(desde, 3), round(min(q0, largo), 3)))
        desde = max(desde, q1)
    if not quedan:
        sys.exit("✗ Eso quita todo el video.")
    if not cortar and not tapar:
        info.update(archivo=entero.name, duracion=largo, quitado=[], tapado=[])
        info.pop("archivo_sin_recortar", None)
    else:
        reloj.paso(f"corto {len(cortar)} tramos y difumino {len(tapar)} marcas…")
        difumina = ""
        for t in tapar:
            x, y, w, h = t["caja"]
            x, y = max(1, x), max(1, y)
            w, h = min(w, m["ancho"] - x - 2), min(h, m["alto"] - y - 2)
            difumina += f"delogo=x={x}:y={y}:w={w}:h={h}:enable='between(t,{t['de']},{t['a']})',"
        partes, n = [], len(quedan)
        for i, (q0, q1) in enumerate(quedan):
            partes.append(f"[0:v]{difumina}trim=start={q0}:end={q1},setpts=PTS-STARTPTS[v{i}];")
            if m["audio"]:
                partes.append(f"[0:a]atrim=start={q0}:end={q1},asetpts=PTS-STARTPTS[a{i}];")
        une = "".join(f"[v{i}]" + (f"[a{i}]" if m["audio"] else "") for i in range(n))
        filtro = "".join(partes) + f"{une}concat=n={n}:v=1:a={1 if m['audio'] else 0}[v]" + ("[a]" if m["audio"] else "")
        editado = raiz / "fuentes" / "editado.mp4"
        mapas = ["-map", "[v]"] + (["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if m["audio"] else [])
        correr("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", entero, "-filter_complex", filtro, *mapas,
               "-c:v", "libx264", "-crf", 16, "-preset", "veryfast", "-pix_fmt", "yuv420p", editado)
        info.setdefault("archivo_sin_recortar", entero.name)
        info.update(archivo=editado.name, duracion=medir(editado)["duracion"], quitado=sorted(cortar), tapado=tapar)
        info.pop("segmentos", None)  # sus tiempos eran del video entero
    video = raiz / "fuentes" / info["archivo"]
    cada = max(0.5, round(info["duracion"] / 30, 2))
    hoja(video, raiz / "revision" / "hoja-original.png", cada=cada,
         columnas=6 if info["alto"] > info["ancho"] else 5, ancho=260)
    info["hoja_cada"] = cada
    util = max(1.0, info["duracion"] - INICIO - COLA)
    info["palabras_objetivo"] = int(util * PALABRAS_POR_SEGUNDO * 0.92)
    info["palabras_max"] = int(util * LENTO_MAX * PALABRAS_POR_SEGUNDO * 0.92)
    guardar(raiz / "revision" / "analisis.json", info)
    return info


def hojas_limpieza(raiz: Path, entero: Path, d: dict) -> list[str]:
    """Para comprobar a ojo: `limpieza-cortes.png` (el medio de cada corte y, del final, justo antes y después del
    corte), `limpieza-queda.png` (el medio de lo que queda) y `limpieza-tapado.png` (la marca ya difuminada)."""
    hechas, cortes = [], d["cortar"]
    if cortes:
        ts, rot = [], []
        for a, b in cortes:
            if d["final"] is not None and a == d["final"]:
                ts += [round(max(0, a - 0.5), 2), round(min(a + 0.3, d["duracion"] - 0.05), 2)]
                rot += ["queda", "final - se corta"]
            else:
                ts.append(round((a + b) / 2, 2))
                rot.append("se corta")
        hoja(entero, raiz / "revision" / "limpieza-cortes.png", tiempos=ts, rotulos=rot, columnas=8, ancho=160)
        hechas.append("revision/limpieza-cortes.png (deben verse rostros, letras, marcas, negro o un cartel)")
        sin, antes = [], 0.0
        for a, b in cortes + [[d["duracion"], d["duracion"]]]:
            if a - antes > 1.5:
                sin.append(round((antes + a) / 2, 1))
            antes = b
        if sin:
            hoja(entero, raiz / "revision" / "limpieza-queda.png", tiempos=sin[:24], columnas=8, ancho=160)
            hechas.append("revision/limpieza-queda.png (no deben verse rostros ni letras)")
    if d["tapar"]:
        editado = raiz / "fuentes" / "editado.mp4"
        largo = medir(editado)["duracion"]
        ts = [min(round((t["de"] + t["a"]) / 2, 1), round(largo - 0.5, 1)) for t in d["tapar"]]
        hoja(editado, raiz / "revision" / "limpieza-tapado.png", tiempos=ts, columnas=4, ancho=300)
        hechas.append("revision/limpieza-tapado.png (la marca debe verse difuminada)")
    return hechas


def limpiar(raiz: Path, info: dict, reloj: Reloj, caras: bool = True) -> dict:
    entero = sin_recortar(raiz, info)
    d = detectar(entero, reloj, caras)
    guardar(raiz / "revision" / "limpieza.json", d)
    info = aplicar(raiz, info, d["cortar"], d["tapar"], reloj)
    if not d["cortar"] and not d["tapar"]:
        reloj.paso("✓ limpio: sin rostros, letras, marcas ni relleno al final.")
        return info
    quitado = sum(b - a for a, b in d["cortar"])
    lineas = [f"✓ limpieza: {len(d['cortar'])} cortes ({quitado:.1f} s) y {len(d['tapar'])} marcas difuminadas; "
              f"el video pasa de {d['duracion']} s a {info['duracion']} s."]
    if d["caras"]:
        lineas.append("  Rostros cortados: " + ", ".join(f"{a}-{b} s" for a, b in d["caras"])
                      + f" ({sum(b - a for a, b in d['caras']):.1f} s).")
    if quitado > d["duracion"] / 2:
        lineas.append("  ⚠ La limpieza se lleva más de la mitad del video: pregunta al usuario antes de seguir.")
    if d["final"] is not None:
        lineas.append(f"  El final desde el segundo {d['final']} era relleno (negro, cartel o letras): cortado.")
    for t in d["tapar"]:
        lineas.append(f"  Marca fija {t['zona']} de {t['de']} a {t['a']} s: difuminada.")
    hechas = hojas_limpieza(raiz, entero, d)
    if hechas:
        lineas.append("  Mira " + "; ".join(hechas) + ".")
    lineas.append("  Si algo está mal: hacer.py recortar --quitar <a-b,…> (segundos del video entero) o --quitar ninguno.")
    reloj.paso("\n".join(lineas))
    return info


def recortar(raiz: Path, args: list[str]) -> None:
    """A mano: quita `--quitar a-b,c-d,…` (segundos del video entero; `ninguno` vuelve al video entero) y conserva lo
    que `limpiar` había difuminado, salvo `--sin-tapar`."""
    reloj = Reloj(raiz)
    info = json.loads((raiz / "revision" / "analisis.json").read_text(encoding="utf-8"))
    pedido = opcion(args, "--quitar")
    if not pedido:
        sys.exit("✗ recortar --quitar 0-3.8,13.1-14.2,… (o --quitar ninguno)")
    cortar = [] if pedido == "ninguno" else [[float(x) for x in t.split("-")] for t in pedido.split(",")]
    tapar = [] if "--sin-tapar" in args or pedido == "ninguno" else info.get("tapado", [])
    info = aplicar(raiz, info, cortar, tapar, reloj)
    reloj.paso(f"✓ el video ahora dura {info['duracion']} s. Caben unas {info['palabras_objetivo']} palabras "
               f"(máximo {info['palabras_max']}). Mira revision/hoja-original.png: las escenas cambiaron de lugar.")


def persona(raiz: Path, args: list[str]) -> None:
    """Quién sale en el video, mirado en la hoja: decide la voz (mujer → Dalia, hombre → Jorge)."""
    if not args or args[0] not in VOCES:
        sys.exit("✗ hacer.py persona mujer|hombre|nadie (lo que se ve en la hoja: manos, cara, uñas, tacones, ropa)")
    a = raiz / "revision" / "analisis.json"
    info = json.loads(a.read_text(encoding="utf-8"))
    info["persona"] = args[0]
    guardar(a, info)
    print(f"✓ sale: {args[0]}. Voz: {VOCES[args[0]] or 'la que pida la historia (--edge)'}.")


def narrador(raiz: Path, args: list[str]) -> None:
    """Quién narra, como lo eligió el usuario (mujer, hombre, abuelo, abuela), y el tema de la historia."""
    if not args or args[0] not in NARRADORES:
        sys.exit("✗ hacer.py narrador mujer|hombre|abuelo|abuela [--tema <tema>]")
    a = raiz / "revision" / "analisis.json"
    info = json.loads(a.read_text(encoding="utf-8"))
    info["narrador"] = args[0]
    if opcion(args, "--tema"):
        info["tema"] = opcion(args, "--tema")
    guardar(a, info)
    n = NARRADORES[args[0]]
    aviso = ""
    if info.get("persona") in ("mujer", "hombre") and info["persona"] != n["sexo"]:
        aviso = f" Ojo: en el video sale {'una mujer' if info['persona'] == 'mujer' else 'un hombre'}."
    print(f"✓ narra: {args[0]} ({n['voz']}"
          + (f", {-n['rate']} % más lento y {-n['pitch']} Hz más grave, con temblor" if n["temblor"] else "")
          + f").{aviso}")


# ---------------------------------------------------------------- hacer

def hacer(raiz: Path, args: list[str]) -> None:
    reloj = Reloj(raiz)
    formato = opcion(args, "--formato") or "vertical"
    if formato not in TAMANOS:
        sys.exit("✗ --formato vertical o --formato horizontal")
    ancho, alto = TAMANOS[formato]
    vertical = formato == "vertical"
    ganancia = float(opcion(args, "--original") or 0.2)
    velocidad = opcion(args, "--velocidad") or "+0%"
    edge = opcion(args, "--edge")
    pista = opcion(args, "--pista")
    musica = "--musica" in args or pista is not None
    sin_subs = "--sin-subtitulos" in args
    portada_t = opcion(args, "--portada-t")
    desde = float(opcion(args, "--desde") or 0)
    lugar = opcion(args, "--subtitulos") or "arriba"
    if lugar not in ("abajo", "arriba"):
        sys.exit("✗ --subtitulos arriba o --subtitulos abajo")

    a = raiz / "revision" / "analisis.json"
    if not a.exists():
        sys.exit("✗ Primero: hacer.py analizar")
    info = json.loads(a.read_text(encoding="utf-8"))
    original = raiz / "fuentes" / info["archivo"]
    if desde:
        # Se corta el inicio del video (letras, un logo, una entrada que sobra): todo lo demás cuenta desde ahí, y la
        # voz y los subtítulos empiezan en el nuevo segundo cero.
        if desde >= info["duracion"] - 2:
            sys.exit(f"✗ --desde {desde} deja el video sin nada: dura {info['duracion']} s.")
        info = dict(info, duracion=round(info["duracion"] - desde, 2))
        reloj.paso(f"corto los primeros {desde:g} s del video")
    titulo, texto = leer_guion(raiz)

    # Sin créditos: la voz es la grabación del usuario (--audio) o edge-tts (gratis, sin cuenta). Nada de voces de pago.
    if "--studio" in args:
        sys.exit("✗ Este estilo no gasta créditos: la voz es edge-tts (--edge <voz>) o la del usuario (--audio <archivo>).")
    audio = opcion(args, "--audio")
    if audio:
        if not Path(audio).exists():
            sys.exit(f"✗ No encuentro la grabación {audio}.")
        voz, dichas = voz_propia(raiz, Path(audio), reloj)
    else:
        # Quién narra lo eligió el usuario (`narrador`). Sin eso, la voz va con quien sale: mujer en pantalla, voz de
        # mujer; hombre, de hombre. Otra cosa solo a propósito.
        narr = NARRADORES.get(info.get("narrador") or "")
        if narr is None:
            quien = info.get("persona")
            if quien is None:
                sys.exit("✗ Falta quién narra: hacer.py narrador mujer|hombre|abuelo|abuela (lo eligió el usuario), "
                         "o quién sale: hacer.py persona mujer|hombre|nadie.")
            debida = VOCES[quien]
            contraria = VOCES["mujer" if quien == "hombre" else "hombre"] if debida else None
            if edge and edge == contraria and "--voz-distinta" not in args:
                sys.exit(f"✗ En el video sale {'un hombre' if quien == 'hombre' else 'una mujer'} y pediste la voz "
                         f"{edge}. Pregúntale al usuario; si de verdad la quiere, añade --voz-distinta.")
            narr = dict(NARRADORES["mujer" if debida == VOCES["mujer"] else "hombre"])
        edge = edge or narr["voz"]
        voz, dichas = voz_edge(raiz, tramos_del_guion(raiz), edge, velocidad, narr, reloj)
    ps = con_letra_del_guion(dichas, texto)
    frases(ps, raiz / "revision" / "frases.txt", reloj)

    largo_voz = duracion(voz)
    hace_falta = INICIO + largo_voz + COLA
    lento = max(1.0, hace_falta / info["duracion"])
    if lento > LENTO_MAX:
        sobra = int((largo_voz - (info["duracion"] * LENTO_MAX - INICIO - COLA)) * PALABRAS_POR_SEGUNDO) + 1
        sys.exit(f"✗ La voz dura {largo_voz:.1f} s y el video {info['duracion']} s: no cabe ni con el video "
                 f"{int((LENTO_MAX - 1) * 100)} % más lento. Quita unas {sobra} palabras de guion.md y vuelve a correrlo.")
    total = round(max(info["duracion"] * lento, hace_falta), 2)
    if lento > 1.001:
        reloj.paso(f"la voz es más larga que el video: el video va {int((lento - 1) * 100)} % más lento")

    rev = raiz / "revision"
    subs = None
    if not sin_subs:
        escribir_ass(ps, ancho, alto, vertical, INICIO, rev / "subtitulos.ass", lugar)
        subs = "revision/subtitulos.ass"

    # El sonido original sin música ni voces de personas (derechos de autor): se quitan las voces y se quedan los
    # golpes; si hay música, o la voz no sale del todo, se silencia. `--sonido original` solo si el usuario dice que
    # el sonido es suyo.
    fondo = original
    if info["audio"] and ganancia > 0 and opcion(args, "--sonido") != "original":
        from sonido import limpiar_sonido
        s = limpiar_sonido(original, raiz / "fuentes" / "sonido", reloj.paso)
        reloj.paso(f"sonido del video: {s['modo']} ({s['motivo']})")
        info = dict(info, sonido=s["modo"])
        if s["modo"] == "silencio":
            ganancia = 0
        else:
            fondo = Path(s["archivo"])
        guardar(a, dict(json.loads(a.read_text(encoding="utf-8")), sonido={k: s[k] for k in ("modo", "motivo")}))

    reloj.paso("mezclo la voz con el sonido del video…")
    crudo, mezcla = rev / "_crudo.wav", rev / "_mezcla.wav"
    musica_wav = None
    if musica:
        reloj.paso("música de fondo…")
        musica_wav = Path(pista) if pista else hacer_musica(rev / "_musica.wav", total)
    mezclar(raiz, fondo, info, voz, ganancia, lento, total, crudo, desde, musica_wav)
    masterizar(crudo, mezcla)

    # La portada antes del video: en vertical va de primer cuadro (lo que se ve en el perfil antes de darle play).
    reloj.paso("portada…")
    portada = raiz / "portada.png"
    # El fondo, un cuadro del video ya compuesto pero sin subtítulos (si no, la portada lleva media frase encima).
    momento = (float(portada_t) - desde) * lento if portada_t else total * 0.4
    momento = max(0.0, min(total - 0.5, momento))
    fondo_p = rev / "_portada-fondo.png"
    correr("ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{desde:.3f}", "-i", original, "-filter_complex",
           filtro_imagen(info, ancho, alto, lento, total, None), "-map", "[v]", "-ss", f"{momento:.2f}",
           "-frames:v", "1", fondo_p, cwd=raiz)
    hacer_portada(fondo_p, portada, titulo, horizontal=not vertical)
    fondo_p.unlink(missing_ok=True)

    reloj.paso(f"compongo el video {formato} ({ancho}x{alto}, {total} s)…")
    out = raiz / "out"
    out.mkdir(exist_ok=True)
    video = out / f"{raiz.name}.mp4"
    filtro = filtro_imagen(info, ancho, alto, lento, total, subs)
    entradas = ["-ss", f"{desde:.3f}", "-i", original, "-i", mezcla]
    if vertical:  # la portada, en el primer cuadro
        entradas += ["-i", portada]
        filtro = (filtro.removesuffix("[v]") + "[vs];[2:v]scale={a}:{b},format=yuv420p[po];"
                  "[vs][po]overlay=0:0:enable='eq(n,0)'[v]").format(a=ancho, b=alto)
    # x264 a crf 26 y no NVENC: el video del usuario casi siempre viene comprimido (de 3 a 8 Mbps), así que más calidad
    # solo engorda el archivo.
    correr("ffmpeg", "-nostdin", "-v", "error", "-y", *entradas,
           "-filter_complex", filtro,
           "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-crf", CRF, "-preset", "medium", "-pix_fmt", "yuv420p",
           "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-r", "30",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart", video,
           cwd=raiz)
    for x in (crudo, mezcla, rev / "_musica.wav"):
        x.unlink(missing_ok=True)

    reloj.paso("compruebo el video…")
    comprobar(video, ancho, alto)
    hoja_v = rev / "hoja.png"
    hoja(video, hoja_v, cada=max(0.5, round(total / 24, 2)), columnas=6 if vertical else 4,
         ancho=260 if vertical else 360, zonas=True)
    reloj.listo(video, [hoja_v, portada])


def main() -> None:
    args = sys.argv[1:]
    raiz = Path.cwd()
    if args[:1] == ["analizar"]:
        analizar(raiz, args[1:])
    elif args[:1] == ["limpiar"]:
        info = json.loads((raiz / "revision" / "analisis.json").read_text(encoding="utf-8"))
        limpiar(raiz, info, Reloj(raiz), caras="--con-caras" not in args)
    elif args[:1] == ["persona"]:
        persona(raiz, args[1:])
    elif args[:1] == ["narrador"]:
        narrador(raiz, args[1:])
    elif args[:1] == ["recortar"]:
        recortar(raiz, args[1:])
    elif args and args[0] in ("-h", "--help", "ayuda"):
        print(__doc__)
    else:
        hacer(raiz, args)


if __name__ == "__main__":
    main()
