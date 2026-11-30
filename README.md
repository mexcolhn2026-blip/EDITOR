# EDITOR

Skill de Claude Code que convierte cualquier video en un video narrado, listo para TikTok, Reels, Shorts o YouTube.
Todo se hace con código, en tu computadora y sin gastar créditos. Es independiente: solo necesita Python y FFmpeg.

## Qué hace

0. **Te pregunta qué historia quieres:** el tema (infidelidad, drama, escuela, suspenso o terror, u otro) o tu propia
   historia para continuarla. También quién narra: mujer, hombre, abuelo o abuela.
1. **Analiza el video:** cuánto dura y quién sale (hombre o mujer).
2. **Lo limpia solo:**
   - corta los planos donde sale el rostro de una persona, de frente o de lado (detector YuNet de OpenCV). Las manos
     se quedan;
   - corta los pedacitos con letras quemadas (subtítulos en otro idioma, títulos, avisos);
   - difumina las marcas de agua fijas (un @usuario o un logo de texto que está casi todo el video);
   - corta el final si acaba en negro, en un cartel quieto, en logos, signos o letras chinas;
   - **quita la música y las voces del sonido original**, porque pueden tener derechos de autor, y deja los golpes,
     el cuchillo, el agua y el fuego:
     - con voces y sin música, Demucs separa la voz;
     - con música, silencia el sonido original y queda solo la narración.
     Lo que suena lo detecta AST (AudioSet).
3. **Escribe la historia** del tema que elegiste. Encaja con cada escena y con la duración del video, con un gancho al
   inicio y un giro al final, o continúa la tuya.
4. **Le pone voz con emociones**, gratis con edge-tts:
   - cada frase lleva su marca (`[calma]`, `[tension]`, `[susurro]`, `[giro]`, `[pausa]`…) y se dice con su propia
     velocidad, tono, volumen y silencio, así que la voz sube y baja como una narración de verdad;
   - las voces son Dalia (mujer) y Jorge (hombre); el abuelo y la abuela son ellos mismos, más lentos y graves, con
     un temblor leve;
   - edge-tts da el segundo exacto de cada palabra, así que no hace falta transcribir.
5. **Lo monta:**
   - subtítulos animados arriba, donde cada palabra aparece cuando se dice;
   - debajo, el sonido limpio, o una música sintetizada ahí mismo si la pides;
   - sonido a −14 LUFS;
   - portada con el título, que en vertical va de primer cuadro.
6. **Lo comprueba y lo aligera:** x264 a calidad constante 26 (un video de 3 minutos pasa de unos 365 MB a 115 MB sin
   diferencia visible) y una revisión de códec, tamaño, sonoridad, pico y arranque.

## Archivos

| Archivo | Qué es |
|---|---|
| `video-narrado/SKILL.md` | Las instrucciones de la skill, paso a paso |
| `video-narrado/scripts/hacer.py` | Los comandos: `analizar`, `persona`, `narrador`, `limpiar`, `recortar` y el video final |
| `video-narrado/scripts/comun.py` | Hojas de contacto, masterizado, portada, música sintetizada y comprobación |
| `video-narrado/scripts/sonido.py` | Escucha el sonido (AST) y quita las voces (Demucs), o lo silencia si hay música |
| `video-narrado/modelos/face_detection_yunet_2023mar.onnx` | El detector de rostros (YuNet, de [opencv_zoo](https://github.com/opencv/opencv_zoo), licencia MIT) |

## Instalación

1. Copia la carpeta `video-narrado` a `~/.claude/skills/` (en Windows, `C:\Users\<tú>\.claude\skills\`).
2. Instala FFmpeg (con `ffprobe`) en el PATH, y Python 3.10 o más nuevo.
3. Instala los paquetes:

```
pip install numpy pillow soundfile opencv-python edge-tts transformers
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
pip install demucs
```

`opencv-python` va en la versión 5 o más nueva y `edge-tts` en la 7 o más nueva. `torchaudio` tiene que ser de la
misma versión que `torch`. La primera vez que hay que escuchar un sonido se bajan AST (~350 MB, de Hugging Face) y
Demucs htdemucs (~80 MB). Los subtítulos y la portada usan Arial Black.

## Uso

En Claude Code, comparte un video: «narra este video». La skill te pregunta el tema y la voz, y hace lo demás.

A mano, desde la carpeta del proyecto:

```
python <skill>/scripts/hacer.py analizar --video mi-video.mp4
python <skill>/scripts/hacer.py persona mujer|hombre|nadie
python <skill>/scripts/hacer.py narrador mujer|hombre|abuelo|abuela --tema infidelidad
# escribir guion.md: "# Título" y la historia, con sus [emociones]
python <skill>/scripts/hacer.py --formato vertical
```
