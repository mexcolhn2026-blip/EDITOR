---
name: video-narrado
description: EDITOR de videos narrados. Toma un video del usuario, le pregunta el tema (infidelidad, drama, escuela, suspenso o terror, otro, o su propia historia) y quién narra (mujer, hombre, abuelo o abuela), lo analiza, lo limpia solo (corta los planos donde sale el rostro de una persona, subtítulos y letras quemadas, difumina marcas de agua fijas, corta el relleno del final, sea negro, logos, carteles o letras chinas, y quita del sonido original la música y las voces que pueden tener derechos de autor, dejando los golpes y el ambiente), escribe una historia de ese tema que encaja con cada escena y la narra con una voz gratis (edge-tts) que sube y baja con las emociones de cada frase, con subtítulos animados arriba, música si la pide, su portada y un archivo liviano sin perder calidad. Todo con código, sin gastar créditos. Vertical (TikTok, Reels, Shorts) u horizontal (YouTube). Úsala cuando el usuario da un video y pide narrarlo, ponerle una historia, ponerle voz, limpiarlo o «inventarle algo».
---

# Video narrado (EDITOR)

El video es del usuario; lo tuyo es preguntarle qué historia quiere, mirarlo y escribirla. Escribes un archivo,
`guion.md`, y corres cuatro comandos: `hacer.py analizar` (lo mide, lo limpia y te da la hoja), `hacer.py persona`
(quién sale), `hacer.py narrador` (quién narra) y `hacer.py` (voz, subtítulos, mezcla, portada y comprobación).
**No edites el video a mano ni escribas código**: si algo no se puede con las opciones de `hacer.py`, díselo al
usuario.

**Sin créditos.** Todo sale de código que corre en la computadora: FFmpeg, edge-tts (voz gratis, sin cuenta, que
además da el segundo de cada palabra), la música sintetizada y la portada hecha con un cuadro del video. Nunca uses
servicios de pago ni de imágenes o voces con IA (ElevenLabs, Fish Audio, AI Studio, ChatGPT, Google Flow): si el
usuario los nombra, dile en una línea que esta skill usa edge-tts para no gastar créditos.

`<skill>` es esta carpeta (`~/.claude/skills/video-narrado`). Los scripts van con el `python` del sistema y desde la
carpeta del proyecto. Lo que necesita está en «Instalación», al final.

## Pasos

0. **Preguntar la historia y la voz.** En cuanto el usuario comparte un video, antes de nada, pregúntale con
   `AskUserQuestion` (una sola llamada, dos preguntas), salvo lo que su mensaje ya diga:
   - **Tema** (`header: "Tema"`): «¿Qué tipo de historia le pongo?», con las opciones **Infidelidad (Recomendado)**
     (la que más usa), **Drama**, **Escuela** (profesores malos o buenos) y **Suspenso o terror**. En la descripción
     de cada una, una línea de qué trata (ver «Temas»). El usuario puede escribir en «Other» otro tema (comedia,
     romance, venganza, misterio, miedo, familia…) o su propia historia o idea, entera o a medias: si la escribe,
     síguela y continúala, sin cambiarle lo que ya decidió.
   - **Voz** (`header: "Voz"`): «¿Quién narra?», con **Mujer**, **Hombre**, **Abuelo** y **Abuela**.
   Si el mensaje ya trae el tema o la historia, pregunta solo la voz, y al revés. Si trae los dos, no preguntes.
   Apunta el resultado con `hacer.py narrador <mujer|hombre|abuelo|abuela> --tema "<tema>"` en cuanto exista la
   carpeta del proyecto (tras `analizar`). Listo cuando sabes el tema (o la historia del usuario) y quién narra.
1. **Analizar y limpiar.** El proyecto es `~/video-narrado/proyectos/<nombre>`, con el nombre del video
   (`video-5` para `5.mp4`) o el que diga el usuario. Créalo, entra y corre
   `python <skill>/scripts/hacer.py analizar --video <ruta del video>`. Si no dio ningún video, pídeselo en una línea,
   con su ruta completa. `analizar` mide la duración y **limpia el video solo**:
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
2. **Quién sale y quién narra.** Abre `revision/hoja-original.png` (un cuadro cada pocos segundos, con su tiempo) y
   mira quién sale (ya sin caras: decide por las manos, la ropa o las caras que viste en `limpieza-cortes.png`):
   manos, cara, uñas pintadas, tacones, vestido o ropa de mujer → `hacer.py persona mujer`; manos, cara, barba o ropa
   de hombre → `hacer.py persona hombre`; nadie (solo comida, paisaje, animales) → `hacer.py persona nadie`. Luego
   `hacer.py narrador <la voz que eligió> --tema "<tema>"`. Las voces:
   - **Mujer**: Dalia (`es-MX-DaliaNeural`). **Hombre**: Jorge (`es-MX-JorgeNeural`).
   - **Abuelo**: Jorge un 14 % más lento y 14 Hz más grave, con un temblor leve. **Abuela**: Dalia igual (12 % y 12 Hz).
   La historia va en la voz y la edad de quien narra (si narra un hombre, «un nieto», no «una nieta»; si narra la
   abuela, habla de sus nietos, de antes, de su marido). Si quien narra no es del sexo de quien sale (eligió Mujer y
   en pantalla salen manos de hombre), dilo en una línea al entregar, pero sigue: lo eligió el usuario. Sin
   `narrador` (no se le preguntó), la voz va con quien sale.
   Listo cuando `persona` dice quién sale y `narrador` qué voz va.
3. **Mirar las escenas.** En la misma hoja y en `revision/analisis.json` (cuánto dura y si tiene sonido), apunta qué pasa en cada tramo y en qué segundo cambia la escena. No abras cuadros sueltos: la hoja basta.
   Listo cuando puedes contar el video en una frase por escena, con sus segundos.
4. **La historia.** Del tema que eligió (ver «Temas») o de la historia que escribió, que continúas tú. Reglas:
   - Que encaje con la imagen: cada frase habla de lo que se ve en ese tramo y en ese orden. Si la escena cambia a los
     4 s, la frase de esa escena empieza por ahí. Reparte las palabras según lo que dura cada escena (unas 2 por
     segundo): una escena de 12 s pide unas 24 palabras; una de 3 s, una frase corta.
   - Un gancho en la primera frase, algo que pasa en medio y un final que cierra o deja con ganas.
   - Del largo justo: unas `palabras_objetivo` de `analisis.json`, nunca más de `palabras_max`. Si sobra, el video va
     hasta un 30 % más lento para que quepa, y más que eso no deja.
   - Frases cortas, palabras de todos los días, cifras en letra. Es una historia inventada: no la cuentes como un hecho
     real sobre personas reales que salgan en el video.
   - Lo íntimo o fuerte (fotos atrevidas, una amante, sangre, un fantasma) se sugiere, nunca se describe con detalle:
     el video va a redes.
   - **Con emociones**, para que la voz suba y baje como una narración de verdad: pon una marca entre corchetes donde
     cambia el ánimo, y vale hasta la siguiente (ver «La voz con emociones»). Cambia de emoción cada una o dos frases,
     siguiendo la historia: calma al presentar, tensión cuando algo se tuerce, susurro en lo secreto, `[pausa]` antes
     del giro, el giro despacio y con peso, y el remate. Nunca la misma marca en todo el guion.
   `guion.md`: `# Título de dos a cinco palabras` (va en la portada) y la historia en párrafos, con sus marcas, sin nada
   más. Listo cuando `guion.md` está escrito, marcado y cabe en las palabras.
5. **Voz, montaje y portada.** Desde la carpeta del proyecto:
   `python <skill>/scripts/hacer.py --formato <vertical|horizontal> [--musica] [--portada-t <segundo>]`
   - La voz sale sola de `narrador` (o de `persona`), con las emociones de `guion.md`. Otra voz del mismo sexo con
     `--edge` (`es-CO-GonzaloNeural`, `es-US-AlonsoNeural`; `es-CO-SalomeNeural`, `es-US-PalomaNeural`); el abuelo o
     la abuela siguen más lentos, graves y con temblor. `--velocidad -5%` para todo más pausado, `+10%` más rápido.
     Si el usuario manda su propia grabación del guion, `--audio <archivo>` (en cada corrida que siga): Whisper la
     alinea palabra por palabra (la primera vez baja `openai/whisper-small`, ~1 GB: pídele permiso antes).
   - **El sonido original va sin música ni voces** (pueden tener derechos de autor). `hacer.py` lo escucha solo (AST,
     en ventanas de 3 s) y decide, sin que hagas nada:
     - **Hay música** (aunque sea de fondo): silencia todo el sonido original y queda solo la narración. No hay forma
       fiable de quitar la música y dejar los golpes, porque caen en la misma pista.
     - **Hay voces de personas** (habla o canto), sin música: Demucs quita la voz y se quedan los golpes, el cuchillo,
       el agua y el fuego. Lo vuelve a escuchar: un resto suelto de voz lo calla en su sitio; si queda mucho, lo
       silencia entero.
     - **Ni música ni voces**: el sonido se queda tal cual.
     Lo dice en la línea «sonido del video: …» y en `fuentes/sonido/sonido.json`. Inclúyelo al entregar. Solo si el
     usuario dice que el sonido es suyo (su música, su voz), `--sonido original` lo deja sin tocar.
   - `--original <0 a 1>`: cuánto se oye el sonido de fondo bajo la voz (0,2 si no se dice; 0,35 si son sonidos que
     valen la pena, como cocina o naturaleza).
   - `--musica` (música sintetizada aquí, sin derechos de nadie) si la pide, con `--pista <audio>` si el usuario da
     la suya. No la pongas sola cuando se silencia el sonido: el usuario quiere la narración sola.
   - Los subtítulos van **arriba** siempre, para no tapar lo que pasa en el centro del video. Solo si el usuario los
     pide abajo, `--subtitulos abajo`; si los quiere fuera, `--sin-subtitulos`.
   - `--portada-t <segundo>`: el segundo (del video ya limpio, el de la hoja) que va de fondo en la portada: el cuadro
     más nítido y llamativo (una cara, un animal, el plato terminado), nunca uno movido. Sin él, el 40 % del video.
   - `--desde <segundo>`: corta además el inicio, si sobra algo que la limpieza no quitó.
   Hace la voz, la alinea palabra por palabra (los subtítulos salen con la letra de `guion.md`), compone el video en su
   formato, mezcla y masteriza (−14 LUFS), pone la música, hace la portada, lo comprime y lo comprueba.
   Listo cuando sale «✓ listo» y la comprobación dice «Todo en orden». Si sale un ✗, arregla lo que dice (casi siempre:
   acortar el guion, o decir quién sale) y vuelve a correrlo; la voz no se rehace si el guion no cambió.
6. **Que cada frase caiga en su escena.** `hacer.py` imprime (y deja en `revision/frases.txt`) el segundo en que empieza
   cada frase. Compáralo con tus apuntes del paso 3: si una frase llega más de 2 s antes o después que su escena, añade
   o quita palabras en la frase de antes (más palabras la retrasan, menos la adelantan) o mueve una frase de lugar, y
   vuelve al paso 5. Es texto: no hace falta mirar el video. Listo cuando todas caen a menos de 2 s de su escena.
7. **Revisar.** Mira `revision/hoja.png` y `portada.png`: que los subtítulos se lean y caigan dentro de las zonas (las
   marca la hoja) y que la portada no tape lo importante. El audio no lo oyes: la comprobación da las cifras y los
   tiempos de cada palabra salen de la misma voz. Listo cuando la hoja y la portada se ven bien.
8. **Entregar.** Copia a la carpeta de entrega `<n>-narrado.mp4`, `<n>-portada.png` y `<n>-historia.md` (el
   `guion.md`): la que diga el usuario o, si no dijo, `Desktop\VIDEO CON VOZ Y SUDTITULO` si existe, o junto al
   video. Dile dónde quedaron (y cuánto pesa el video), qué limpió (cuántos
   segundos cortó y por qué, qué difuminó), qué pasó con el sonido (quedó, sin voces o silenciado, y por qué), quién
   sale y quién narra, el tema, el título y la historia en dos líneas, y qué
   no pudiste comprobar (el audio, de oído).

## Peso y calidad

El video final va en H.264 con x264 a calidad constante 26 (`CRF` en `hacer.py`): con videos de celular o de redes,
que ya vienen comprimidos, se ve igual que a más calidad y pesa unas tres veces menos (un video de 3 minutos, de
365 MB a 115 MB). La portada se le pega sin recodificar. No subas la calidad salvo que el usuario la pida.

## La voz con emociones

edge-tts no actúa, así que `hacer.py` dice cada tramo con su propia velocidad, tono y volumen, y deja un silencio
después: de ahí salen los altos y bajos. La marca va entre corchetes, antes de la frase, y vale hasta la siguiente:

```
[calma] Tengo treinta y cinco años y una esposa que me quiere.
[tension] Hasta que llegó ese mensaje. [susurro] Ojalá ella nunca se entere. [pausa]
[giro] En la mesa para dos no estaba ella. Estaba mi esposa.
```

| Marca | Cómo suena | Para |
|---|---|---|
| `[normal]` | como viene | contar sin más |
| `[calma]` | algo lenta y baja | presentar, recordar |
| `[ternura]` | lenta, suave, un poco aguda | la familia, los nietos, el amor |
| `[triste]` | lenta, grave y baja | una pérdida, una culpa |
| `[susurro]` | lenta y muy baja | lo secreto, lo que nadie debe saber |
| `[tension]` | lenta y grave | cuando algo se tuerce, el suspenso |
| `[miedo]` | rápida, aguda y baja | el miedo que crece |
| `[terror]` | más rápida y aguda | el susto, lo que aparece |
| `[emocion]` | rápida y aguda | la alegría, la ilusión |
| `[enojo]` | rápida y fuerte | la rabia, el reclamo |
| `[grito]` | muy rápida, aguda y fuerte | un grito, un estallido (poco) |
| `[ironia]` | algo lenta, un poco aguda | burla, lo que se dice sin decir |
| `[sorpresa]` | aguda y fuerte | un descubrimiento |
| `[giro]` | lenta, grave y con silencio después | la revelación |
| `[remate]` | la más lenta y grave | la última frase |

También valen `[suspenso]` (= tension), `[secreto]` (= susurro), `[nostalgia]` (= ternura), `[rabia]`, `[pánico]`.
`[pausa]` deja 0,8 s de silencio; `[pausa 1.5]`, los segundos que digas. Las marcas no salen en los subtítulos. Una
marca que no existe para el script con un ✗. Cada tramo se guarda: si cambias una frase, solo se rehace esa.

## Temas

El que eligió el usuario en el paso 0. Lo que se ve en el video sigue mandando: el tema se cuenta a través de esas
escenas (la huerta es donde él piensa; la receta es la que cocinaba la noche que…).

- **Infidelidad** (la más pedida). En primera persona: quien engaña, quien es engañado o quien lo descubre. Un gancho
  que confiesa («Tengo treinta y cinco años, una esposa que me quiere…»), la tentación o las pistas una por escena
  (un mensaje de WhatsApp, un perfume, una mentira de horario, fotos que no debió ver), la duda y el plan, y en el
  último cuarto un giro que nadie esperaba (la amante era una prueba, la esposa ya lo sabía, el que engañaba era
  otro). Cierra con una frase seca o que pida la parte 2. Emociones: calma, tensión, susurro, giro, remate.
- **Drama**. Una familia o una pareja con un dolor (una deuda, una enfermedad, un hijo que se fue, una herencia), una
  decisión difícil y un final que pega. Emociones: ternura, triste, enojo, giro.
- **Escuela**. Un alumno, un papá o un profesor cuenta a un maestro malo (injusto, que humilla, que pide dinero) o
  bueno (que salvó a alguien sin que nadie lo supiera), con un giro de justicia o de gratitud al final. Emociones:
  ironía, enojo, ternura, sorpresa, remate.
- **Suspenso o terror**. Algo raro que va creciendo, un detalle por escena (un ruido, una puerta, alguien que no
  debería estar), y un final que asusta o deja la duda. Miedo es más suave (lo que inquieta); terror, más fuerte (lo
  que aparece). Emociones: calma al inicio, tensión, susurro, miedo, terror, pausa, giro.
- **Otro tema o la historia del usuario**. Comedia, romance, venganza, misterio… con el mismo esqueleto (gancho,
  algo que pasa, giro, cierre). Si escribió su historia, respeta lo que decidió y continúala hasta un final.

## Historias de serie

Moldes que el usuario ya pidió por nombre. Lo que se ve en el video sigue mandando: el molde se cuenta a través de
esas escenas.

- **La esposa que no hace drama** («la del marido infiel», «la esposa engañada», «otra de la infiel»). Voz de mujer,
  en primera persona, tono irónico y tranquilo, nunca llorón. Arranca con el gancho del descubrimiento («El día que
  descubrí que mi marido me era infiel, no lloré»). En medio, las pistas, una por escena, ligadas a lo que se ve (un
  labial del color del tomate, un mensaje, un perfume, recibos de hotel, la otra en redes) y lo que podría hacer y no
  hace. En el último cuarto, el giro: todo lo que él paga (la casa, la camioneta, la tarjeta) y el motivo para no
  hacerle dramas: el marido tiene mucho dinero. Cierra con una frase seca que da risa («El drama es para las que pagan
  sus propias cuentas»). Cambia las pistas y los remates en cada video; que no se repita ninguno. Narra una mujer (o la
  abuela, si la eligió).
- **La receta del abuelo** (recuerdos, «la receta que preparaba mi abuelo»). Quien narra recuerda a su abuelo
  cocinando esa receta; cada paso de la receta, con lo que se ve, va unido a un recuerdo de él. Tono tierno, sin
  dramatismo. Si sale un hombre cocinando, la historia lo vuelve el abuelo en el recuerdo.

## Los subtítulos

Letra Arial Black con contorno negro. Se arman de a tres palabras en vertical y cuatro en horizontal, cortando en cada
signo de puntuación o pausa de la voz. Cada renglón entra con un rebote (nace al 75 %, crece a 108 % y se asienta),
y cada palabra aparece justo cuando se dice, en amarillo y desde transparente; las ya dichas quedan en blanco. Las que
aún no se dicen ocupan su lugar sin verse, así que el renglón no se mueve al llenarse.

## Formato

Vertical si el usuario no dice otra cosa (TikTok, Reels, Shorts); horizontal si pide YouTube. Va en `--formato`.

- **Vertical** (1080×1920): si el video del usuario es vertical (o casi), llena el cuadro. Si es horizontal, va entero
  en el tercio de arriba sobre una copia de sí mismo desenfocada y oscurecida que llena el fondo (nunca barras negras
  ni recortado a la mitad). Subtítulos arriba, desde los 300 px (bajo la barra de TikTok), de 100 px. La portada es su
  primer fotograma: un cuadro del video sin subtítulos con el título encima.
- **Horizontal** (1920×1080, YouTube): si el video es horizontal, llena el cuadro; si es vertical, va entero al centro
  sobre su copia desenfocada. Subtítulos arriba, dentro del margen del 5 %, más grandes que en vertical (108 px). La
  portada no entra en el video: es la miniatura de YouTube de 1280×720 (`portada.png`), con el título en la mitad
  izquierda.

Si el usuario pide el otro formato también, es otra corrida de `hacer.py` en otro proyecto.

## La portada

La hace `hacer.py` (Pillow): un cuadro del video ya compuesto (al 40 % o el de `--portada-t`), sin subtítulos y algo
oscurecido, con el título de `guion.md` grande en Arial Black, amarillo con contorno negro. Sin IA y sin gastar nada.

## El sonido: modelos

`scripts/sonido.py`. Detecta con AST (`MIT/ast-finetuned-audioset-10-10-0.4593`, de Hugging Face, en caché tras la
primera vez) y separa con Demucs (`htdemucs`, en la caché de torch). Los dos corren en la GPU si hay. Umbrales medidos
en los videos del usuario: la música de fondo da de 0,35 a 0,87, y un video sin música, como mucho 0,13. El habla
da de 0,4 a 0,9, y sin nadie hablando, como mucho 0,31 en una ventana suelta. Se cuenta a partir de 0,3, en dos
ventanas o más, o en una sola con 0,5. Necesita `transformers`, `demucs` y `torchaudio` de la misma versión que
`torch`.

## A dónde se conecta

Solo edge-tts, al servicio de voz de Microsoft (gratis y sin cuenta), para hacer la voz, y la primera vez, a Hugging
Face y a Meta para bajar los modelos de sonido (AST y Demucs). Lo demás corre en la computadora.

## Instalación

- **Programas:** FFmpeg y ffprobe en el PATH, y Python 3.10 o más nuevo.
- **Paquetes de Python:** `numpy`, `pillow`, `soundfile`, `opencv-python` (5 o más nuevo, por `FaceDetectorYN`),
  `edge-tts` (7 o más nuevo), `torch`, `torchaudio` (de la misma versión que `torch`), `transformers` y `demucs`.
- **Modelos:** el de rostros va en `modelos/`. AST (~350 MB) y Demucs (~80 MB) se bajan solos la primera vez que
  hay que escuchar el sonido.
- **Letra:** Arial Black (`C:\Windows\Fonts\ariblk.ttf`) para los subtítulos y la portada.

```
pip install numpy pillow soundfile opencv-python edge-tts transformers
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
pip install demucs
```

Los archivos de la skill: `scripts/hacer.py` (los comandos), `scripts/comun.py` (hojas, masterizado, portada, música,
comprobación), `scripts/sonido.py` (música y voces del sonido original) y `modelos/`.
