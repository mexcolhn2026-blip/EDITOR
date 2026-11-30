# EDITOR

Skill de Claude Code para **Sloth** que convierte cualquier video en un video narrado, listo para TikTok, Reels, Shorts
o YouTube, todo con código y sin gastar créditos.

## Qué hace

0. **Te pregunta qué historia quieres:** el tema (infidelidad, drama, escuela, suspenso o terror, otro) o tu propia
   historia para continuarla, y quién narra: mujer, hombre, abuelo o abuela.
1. **Analiza el video:** cuánto dura, qué se dice en él y quién sale (hombre o mujer).
2. **Lo limpia solo:**
   - corta los planos donde sale el rostro de una persona (de frente o de lado), para que ninguna cara quede en el
     video; las manos sí se quedan (detector YuNet de OpenCV, en la computadora; `--con-caras` para dejarlas);
   - corta los pedacitos con letras quemadas (subtítulos en otro idioma, títulos, avisos) y sigue con el resto;
   - difumina las marcas de agua fijas (un @usuario o un logo de texto que está casi todo el video);
   - corta el final si acaba en negro, en un cartel quieto, en logos, signos o letras chinas.
3. **Escribe la historia** del tema que elegiste, que encaja con cada escena y con la duración del video, con un
   gancho al inicio y un giro al final (o continúa la tuya, o sigue una serie: «la esposa que no hace drama», «la
   receta del abuelo»).
4. **Le pone voz con emociones**, gratis con edge-tts: cada frase lleva su marca (`[calma]`, `[tension]`,
   `[susurro]`, `[giro]`, `[pausa]`…) y se dice con su propia velocidad, tono, volumen y silencio, para que la voz
   suba y baje como una narración de verdad. Mujer es Dalia; hombre, Jorge; el abuelo y la abuela, ellos mismos más
   lentos y graves, con un temblor leve.
5. **Lo monta:** subtítulos animados arriba (cada palabra aparece cuando se dice), el sonido original de fondo o música
   sintetizada, sonido a −14 LUFS y portada con el título.
6. **Reduce el peso sin perder calidad:** x264 a calidad constante 26; un video de 3 minutos pasa de unos 365 MB a
   115 MB sin diferencia visible.

## Archivos

| Archivo | Qué es |
|---|---|
| `video-narrado/SKILL.md` | Las instrucciones de la skill, paso a paso |
| `video-narrado/scripts/hacer.py` | El script que hace todo: `analizar`, `persona`, `narrador`, `limpiar`, `recortar` y el video final |
| `video-narrado/modelos/face_detection_yunet_2023mar.onnx` | El detector de rostros (YuNet, de [opencv_zoo](https://github.com/opencv/opencv_zoo), licencia MIT) |
| `video-narrado/card.json` | La card del estilo para el inicio de Sloth |

## Instalación

Necesita **Sloth** (usa los scripts compartidos de su carpeta `video-base`: masterizar, comprobar, portada, la hoja de
contacto, el transcriptor y la música), además de FFmpeg, Node, Python con numpy, `opencv-python` (5 o más nuevo) y `edge-tts`.

1. Copia la carpeta `video-narrado` a la carpeta `skills` de Sloth, junto a `video-base`.
2. Añade el contenido de `card.json` al arreglo de `data/tus-cards.json` de Sloth.

## Uso

Desde la carpeta del proyecto del video:

```
python <skill>/scripts/hacer.py analizar --video mi-video.mp4
python <skill>/scripts/hacer.py persona mujer|hombre|nadie
python <skill>/scripts/hacer.py narrador mujer|hombre|abuelo|abuela --tema infidelidad
# escribir guion.md: "# Título" y la historia, con sus [emociones]
python <skill>/scripts/hacer.py --formato vertical --musica
```

O simplemente, en Claude Code: «narra este video con una historia de…».
