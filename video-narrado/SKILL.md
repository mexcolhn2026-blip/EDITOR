---
name: video-narrado
description: EDITOR de videos narrados. Toma un video del usuario, lo analiza (cuánto dura y si quien sale es hombre o mujer), lo limpia solo (corta los planos donde sale el rostro de una persona, subtítulos y letras quemadas, difumina marcas de agua fijas y corta el relleno del final, sea negro, logos, carteles o letras chinas), inventa una historia que encaja con cada escena y la narra con una voz gratis del mismo sexo que quien sale (edge-tts), con subtítulos animados arriba, música si la pide, su portada y un archivo liviano sin perder calidad. Todo con código, sin gastar créditos. Vertical (TikTok, Reels, Shorts) u horizontal (YouTube). Úsala cuando el usuario da un video y pide narrarlo, ponerle una historia, ponerle voz, limpiarlo o «inventarle algo».
---

# Video narrado (EDITOR)

El video es del usuario; lo tuyo es mirarlo y escribir la historia. Escribes un archivo, `guion.md`, y corres tres
comandos: `hacer.py analizar` (lo mide, lo limpia y te da la hoja), `hacer.py persona` (quién sale) y `hacer.py` (voz,
subtítulos, mezcla, portada y comprobación). **No edites el video a mano ni escribas código**: si algo no se puede con
las opciones de `hacer.py`, díselo al usuario.

**Sin créditos.** Todo sale de código que corre en la computadora: FFmpeg, edge-tts (voz gratis, sin cuenta), el
transcriptor de Sloth, la música sintetizada y la portada hecha con un cuadro del video. Nunca uses Google Flow, ChatGPT,
AI Studio, Fish Audio, ElevenLabs ni las voces de Sloth, aunque el mensaje traiga una línea `Voz:` o `Imágenes:` que
los nombre: si la trae, dile al usuario en una línea que este estilo usa edge-tts para no gastar créditos.

`<skill>` es esta carpeta y `<base>` es `video-base`, a su lado. Los scripts van con el `python` del sistema y desde la
carpeta del proyecto.

## Pasos

1. **Analizar y limpiar.** El proyecto es `<skill>/../../trabajo/<Carpeta>`, con el nombre exacto de la línea
   `Carpeta:` del mensaje (sin ella, `narrado-<tema corto>`). El video llega de una de tres formas: el usuario lo puso
   en esa carpeta, dio su ruta en el mensaje, o está en otra carpeta que nombró. Entra a la carpeta del proyecto
   (créala si no existe) y corre `python <skill>/scripts/hacer.py analizar` (con `--video <ruta>` si está en otro lado).
   Si no hay ningún video, pídeselo en una línea: que lo ponga en la carpeta del proyecto, con su ruta completa.
   `analizar` mide la duración, transcribe lo que se dice y **limpia el video solo**:
   - **Rostros de personas**: ninguna cara puede quedar en el video. Corta cada plano donde sale la cara de alguien,
     de frente o de lado (detector YuNet de OpenCV, `modelos/face_detection_yunet_2023mar.onnx`, en la computadora).
     El corte llega hasta el cambio de plano si está a menos de 2 s, así que se va el plano entero y no queda media
     cara. Las manos y los brazos sí se quedan. Solo si el usuario pide dejar las caras, `analizar --con-caras`.
   - **Letras de paso** (subtítulos en otro idioma, títulos, avisos), arriba o abajo del cuadro: corta esos pedacitos
     y sigue con el resto. Solo cuenta letra blanca con contorno negro, en renglones: no confunde el agua, una rejilla
     ni un bordado.
   - **Marcas de agua fijas** (un @usuario o un logo de texto que está en más del 30 % del video): no las corta, porque
     se iría el video; las difumina en su lugar.
   - **El final**: si acaba en negro, en un cartel quieto (logo, «síguenos»), en signos o en letras chinas, lo corta
     desde donde empieza el relleno (como mucho, la cuarta parte del video).
   Deja `fuentes/editado.mp4`, que pasa a ser el video del proyecto, con su hoja y sus palabras ya calculadas, y las
   hojas para comprobarlo: `revision/limpieza-cortes.png` (en cada cuadro debe verse lo que se cortó: una cara, letras,
   negro, un cartel), `revision/limpieza-queda.png` (en ninguno deben verse caras ni letras) y `revision/limpieza-tapado.png` (la marca,
   difuminada). Míralas, y en `revision/hoja-original.png` que no quede ninguna cara: si queda una, añade su tramo
   con `recortar --quitar` (junto a los demás cortes de `limpieza.json`). Si un corte está mal, `hacer.py recortar --quitar <a-b,…>` con los cortes buenos (en segundos
   del video entero, de `revision/limpieza.json`), o `--quitar ninguno` para el video entero. Si la limpieza se lleva
   más de la mitad del video, díselo al usuario y pregúntale si sigue antes de escribir la historia.
   Listo cuando sale «✓ analizado» y las hojas de limpieza están bien.
2. **Quién sale.** Abre `revision/hoja-original.png` (un cuadro cada pocos segundos, con su tiempo) y mira quién sale
   (ya sin caras: decide por las manos, la ropa o las caras que viste en `limpieza-cortes.png`):
   manos, cara, uñas pintadas, tacones, vestido o ropa de mujer → `hacer.py persona mujer`; manos, cara, barba o ropa
   de hombre → `hacer.py persona hombre`; nadie (solo comida, paisaje, animales) → `hacer.py persona nadie`. Con eso se
   elige la voz: mujer, Dalia (`es-MX-DaliaNeural`); hombre, Jorge (`es-MX-JorgeNeural`). La historia va en esa voz
   (si narra un hombre, «un nieto», no «una nieta»). Si salen los dos, el que más se ve o el que hace la acción.
   Listo cuando `persona` dice quién sale y qué voz va.
3. **Mirar las escenas.** En la misma hoja y en `revision/analisis.json` (dura, si tiene sonido y, en `habla`, lo que
   se dice), apunta qué pasa en cada tramo y en qué segundo cambia la escena. No abras cuadros sueltos: la hoja basta.
   Listo cuando puedes contar el video en una frase por escena, con sus segundos.
4. **La historia.** Invéntala tú, salvo que el usuario dé una idea o un tono (misterio, comedia, cuento, documental de
   animales, drama de telenovela…; sin tono, el que mejor le quede a lo que se ve). Reglas:
   - Que encaje con la imagen: cada frase habla de lo que se ve en ese tramo y en ese orden. Si la escena cambia a los
     4 s, la frase de esa escena empieza por ahí. Reparte las palabras según lo que dura cada escena (unas 2,4 por
     segundo): una escena de 12 s pide unas 29 palabras; una de 3 s, una frase corta.
   - Un gancho en la primera frase, algo que pasa en medio y un final que cierra o deja con ganas.
   - Del largo justo: unas `palabras_objetivo` de `analisis.json`, nunca más de `palabras_max`. Si sobra, el video va
     hasta un 30 % más lento para que quepa, y más que eso no deja.
   - Frases cortas, palabras de todos los días, cifras en letra. Es una historia inventada: no la cuentes como un hecho
     real sobre personas reales que salgan en el video.
   - Si el usuario pide una voz que no va con quien sale (voz de mujer y en pantalla cocina un hombre), pregúntale
     antes de seguir, en una línea: suena raro y casi siempre se equivocó al pedirla.
   `guion.md`: `# Título de dos a cinco palabras` (va en la portada) y la historia en párrafos, sin nada más.
   Listo cuando `guion.md` está escrito y cabe en las palabras.
5. **Voz, montaje y portada.** Desde la carpeta del proyecto:
   `python <skill>/scripts/hacer.py --formato <vertical|horizontal> [--musica] [--portada-t <segundo>]`
   - La voz sale sola de `persona`. Otra del mismo sexo con `--edge` (`es-CO-GonzaloNeural`, `es-US-AlonsoNeural`;
     `es-CO-SalomeNeural`, `es-US-PalomaNeural`); una del otro sexo solo si el usuario lo confirmó, con
     `--voz-distinta`. `--velocidad -5%` para un tono pausado o nostálgico, `+10%` más rápida. Si el usuario manda su
     propia grabación del guion, `--audio <archivo>` (en cada corrida que siga).
   - `--original <0 a 1>`: cuánto se oye el sonido original bajo la voz (0,2 si no se dice; 0,35 si son sonidos que
     valen la pena, como cocina o naturaleza). Si en el video hablan en otro idioma, `--original 0` y `--musica`.
   - `--musica` si la pide, si llega `Música: de fondo` o si quitaste el sonido original (con `--pista <audio>` si el
     usuario da la suya).
   - Los subtítulos van **arriba** siempre, para no tapar lo que pasa en el centro del video. Solo si el usuario los
     pide abajo, `--subtitulos abajo`; si los quiere fuera, `--sin-subtitulos`.
   - `--portada-t <segundo>`: el segundo (del video ya limpio, el de la hoja) que va de fondo en la portada: el cuadro
     más nítido y llamativo (una cara, un animal, el plato terminado), nunca uno movido. Sin él, el 40 % del video.
   - `--desde <segundo>`: corta además el inicio, si sobra algo que la limpieza no quitó.
   Hace la voz, la alinea palabra por palabra (los subtítulos salen con la letra de `guion.md`), compone el video en su
   formato, mezcla y masteriza (−14 LUFS), pone la música, hace la portada, lo comprime y corre `comprobar.mjs`.
   Listo cuando sale «✓ listo» y la comprobación dice «Todo en orden». Si sale un ✗, arregla lo que dice (casi siempre:
   acortar el guion, o decir quién sale) y vuelve a correrlo; la voz no se rehace si el guion no cambió.
6. **Que cada frase caiga en su escena.** `hacer.py` imprime (y deja en `revision/frases.txt`) el segundo en que empieza
   cada frase. Compáralo con tus apuntes del paso 3: si una frase llega más de 2 s antes o después que su escena, añade
   o quita palabras en la frase de antes (más palabras la retrasan, menos la adelantan) o mueve una frase de lugar, y
   vuelve al paso 5. Es texto: no hace falta mirar el video. Listo cuando todas caen a menos de 2 s de su escena.
7. **Revisar.** Mira `revision/hoja.png` y `portada.png`: que los subtítulos se lean y caigan dentro de las zonas (las
   marca la hoja) y que la portada no tape lo importante. El audio no lo oyes: la comprobación da las cifras y WhisperX
   ya confirmó qué se dice. Listo cuando la hoja y la portada se ven bien.
8. **Entregar.** Dile al usuario dónde está `out/<Carpeta>.mp4` (y cuánto pesa) y la portada, qué limpió (cuántos
   segundos cortó y por qué, qué difuminó), quién sale y con qué voz salió, el título y la historia en dos líneas, y qué
   no pudiste comprobar (el audio, de oído). Si dio una carpeta suya, copia ahí el video, la portada y `guion.md`.

## Peso y calidad

El video final va en H.264 con x264 a calidad constante 26 (`CRF` en `hacer.py`): con videos de celular o de redes,
que ya vienen comprimidos, se ve igual que a más calidad y pesa unas tres veces menos (un video de 3 minutos, de
365 MB a 115 MB). La portada se le pega sin recodificar. No subas la calidad salvo que el usuario la pida.

## Historias de serie

Si el usuario pide una de estas, la historia sigue su molde en vez de inventarse al azar. Lo que se ve en el video
sigue mandando: el molde se cuenta a través de esas escenas.

- **La esposa que no hace drama** («la del marido infiel», «la esposa engañada», «otra de la infiel»). Voz de mujer,
  en primera persona, tono irónico y tranquilo, nunca llorón. Arranca con el gancho del descubrimiento («El día que
  descubrí que mi marido me era infiel, no lloré»). En medio, las pistas, una por escena, ligadas a lo que se ve (un
  labial del color del tomate, un mensaje, un perfume, recibos de hotel, la otra en redes) y lo que podría hacer y no
  hace. En el último cuarto, el giro: todo lo que él paga (la casa, la camioneta, la tarjeta) y el motivo para no
  hacerle dramas: el marido tiene mucho dinero. Cierra con una frase seca que da risa («El drama es para las que pagan
  sus propias cuentas»). Cambia las pistas y los remates en cada video; que no se repita ninguno. Si en el video sale
  un hombre, pregunta antes (paso 4).
- **La receta del abuelo** (recuerdos, «la receta que preparaba mi abuelo»). Quien narra recuerda a su abuelo
  cocinando esa receta; cada paso de la receta, con lo que se ve, va unido a un recuerdo de él. Tono tierno, sin
  dramatismo. Si sale un hombre cocinando, la historia lo vuelve el abuelo en el recuerdo.

## Los subtítulos

Letra Arial Black con contorno negro. Se arman de a tres palabras en vertical y cuatro en horizontal, cortando en cada
signo de puntuación o pausa de la voz. Cada renglón entra con un rebote (nace al 75 %, crece a 108 % y se asienta),
y cada palabra aparece justo cuando se dice, en amarillo y desde transparente; las ya dichas quedan en blanco. Las que
aún no se dicen ocupan su lugar sin verse, así que el renglón no se mueve al llenarse.

## Formato

Sloth manda `Formato: vertical` o `Formato: horizontal`; sin la línea, vertical. Va en `--formato`.

- **Vertical** (1080×1920): si el video del usuario es vertical (o casi), llena el cuadro. Si es horizontal, va entero
  en el tercio de arriba sobre una copia de sí mismo desenfocada y oscurecida que llena el fondo (nunca barras negras
  ni recortado a la mitad). Subtítulos arriba, desde los 300 px (bajo la barra de TikTok), de 100 px. La portada es su
  primer fotograma: un cuadro del video sin subtítulos con el título encima, puesta con `portada.mjs`.
- **Horizontal** (1920×1080, YouTube): si el video es horizontal, llena el cuadro; si es vertical, va entero al centro
  sobre su copia desenfocada. Subtítulos arriba, dentro del margen del 5 %, más grandes que en vertical (108 px). La
  portada no entra en el video: es la miniatura de YouTube de 1280×720 (`portada.png`), con el título en la mitad
  izquierda.

Si el usuario pide el otro formato, es otro video en Sloth.

## La portada

La hace `hacer.py` con `portada_sin_ia.mjs` de video-base: un cuadro del video ya compuesto (al 40 % o el de
`--portada-t`), sin subtítulos, con el título de `guion.md` grande, en amarillo con contorno negro. Sin IA y sin gastar
nada.

## A dónde se conecta

Solo edge-tts, al servicio de voz de Microsoft (gratis y sin cuenta), para hacer la voz. Lo demás corre en la
computadora.
