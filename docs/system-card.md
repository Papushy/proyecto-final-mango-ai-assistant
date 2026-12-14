<!-- setup-compliance sha256=65a9957166c90373f8b645cf703b03866632f8652218ebf838225b356e035f40 -->
# System card

Fecha: 2026-12-11.

## Descripción del sistema

Asistente de IA móvil para gestionar rutinas de entrenamiento por conversación. Tiene tres componentes: una app móvil Tauri 2 con un frontend sencillo, un servidor local en Python con FastAPI y SQLite, y un agente de IA que corre en Ollama en el ordenador del usuario. El móvil se conecta al ordenador por Tailscale, también fuera de casa. El agente crea, edita, elimina y consulta rutinas mediante funciones.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo» y «Alcance»; entrevista (2026-12-11)

> **Hueco:** Del sistema existen la base de datos del servidor y `POST /chat`, que responde a una conversación con el modelo local sin funciones sobre rutinas; el resto está descrito como diseño.

## Uso previsto y fuera de uso

- **Uso previsto:** gestionar las rutinas propias, que el asistente las recuerde y que dé consejos orientativos sobre lo que el usuario cuenta.
- **Usuarios:** una sola persona, el propio usuario, con una demostración al evaluador del proyecto.
- **Fuera de uso:** consejo médico o diagnóstico, uso por varias personas, despliegue en la nube y decisiones sobre personas.

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11)

## Modelos y datos

El sistema usa un modelo de lenguaje de terceros ejecutado en local con Ollama. No hay modelo ni datos de entrenamiento propios, así que no hay model card ni data card. Los datos del sistema son las rutinas del usuario y un catálogo propio de ejercicios en SQLite; el catálogo aún no se usa desde el chat.

El modelo por defecto es `qwen3.5:9b` en Ollama, con 9.0B parámetros, cuantización Q4_K_M y licencia Apache 2.0. La variable de entorno `MANGO_OLLAMA_MODEL` lo cambia por otro modelo descargado en Ollama. Un modelo de nube reenviaría la conversación a ollama.com, así que el servidor no arranca si el nombre del modelo acaba en `:cloud` o en `-cloud`. Arrancar Ollama con `OLLAMA_NO_CLOUD=1` desactiva sus funciones de nube y cubre los modelos de nube con otro nombre.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; entrevista (2026-12-11); src-server/app/application.py; `ollama show qwen3.5:9b`; documentación de Ollama (FAQ, «How do I disable Ollama's cloud features?»)

> **Hueco:** Faltan la versión y el proveedor del modelo por defecto: `ollama show` solo da la etiqueta `qwen3.5:9b`.

## Evaluación

Las funciones que el agente puede ejecutar sobre las rutinas llevan tests. El agente solo consulta rutinas guardadas y no memoriza lo que el usuario cuenta de su cuerpo.

Fuente: docs/CONSTITUTION.md, sección «Principios»

> **Hueco:** No hay métricas ni pruebas de calidad de los consejos. El registro local de trazas no está activo (la fuente es .env.example, que solo trae variables comentadas).

## Limitaciones y riesgos

- Un modelo local puede equivocarse. Sus consejos son orientativos y no sustituyen a un profesional.
- Las respuestas dependen del modelo que se elija y de lo que el equipo pueda ejecutar. El servidor pide al modelo que no razone y a Ollama que lo mantenga cargado 30 minutos después de cada respuesta. Con `qwen3.5:9b` solo en CPU, una ventana de 16384 tokens y la misma conversación de prueba, `POST /chat` tardaba 580,62 s con el modelo sin cargar y 581,57 s justo después cuando el modelo razonaba. Sin razonamiento y con el prompt de sistema que aún no pedía brevedad ni trataba el dolor, tardaba 115,12 s con el modelo sin cargar, 128,79 s justo después y 93,84 s a los 6 minutos, sin volver a cargar el modelo. Con `llama3.2`, un modelo sin razonamiento, y ese mismo prompt, respondió en 48,45 s. Los tiempos con el prompt actual están en el punto siguiente.
- El prompt de sistema pide respuestas breves y directas, con más detalle solo cuando el usuario lo pide. Siempre que el usuario menciona dolor o una lesión, aunque pida otra cosa, como una rutina, pide empezar diciendo que pare el ejercicio que duele y consulte a un profesional, sin proponer seguir haciéndolo. Con `qwen3.5:9b` solo en CPU, sin razonamiento, una ejecución por prompt y tres preguntas fijas (un ejercicio para isquiotibiales, una rutina de cuerpo completo para principiante y dolor de rodilla en la sentadilla), con el prompt que no pedía brevedad ni trataba el dolor el modelo respondía en 110,2 s, 343,8 s y 160,5 s, con 199, 718 y 358 palabras (1302, 4281 y 2343 caracteres). Con el prompt actual responde en 44,1 s, 55,9 s y 30,2 s, con 39, 95 y 60 palabras (273, 601 y 378 caracteres). A una cuarta pregunta, una rutina de pecho para mañana con dolor de hombro en el press de banca, responde en 62,4 s, con 148 palabras (944 caracteres). El tiempo de la primera pregunta incluye la carga del modelo.
- El prompt no pide al modelo el aviso de que sus consejos no sustituyen a un profesional. Las respuestas de `POST /chat` no lo llevan garantizado y la app tendrá que mostrarlo de forma fija. En esa medición, el modelo solo lo escribió por su cuenta en la respuesta sobre el hombro.
- Cumplir el prompt no garantiza respuestas correctas. En esa medición, las dos respuestas sobre dolor pidieron parar el ejercicio y consultar a un profesional sin proponer el ejercicio que duele, pero la del hombro propuso fondos y flexiones, que también cargan el hombro. Las cuatro respuestas tenían errores en nombres de ejercicios, en la elección de ejercicios o en la redacción.
- El servidor pide a Ollama una ventana de contexto de 16384 tokens. Una conversación más larga no llega entera al modelo, que responde sin ver todo el historial.
- El asistente no toma decisiones sobre personas.

Consulta la clasificación en [ai-act.md](ai-act.md), la evaluación de impacto en [dpia.md](dpia.md) y el análisis de amenazas en [security.md](security.md).

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); medición de `POST /chat` en este equipo con una conversación de prueba fija, antes y después de desactivar el razonamiento; medición de `POST /chat` en este equipo con preguntas fijas, tres con el prompt que no pedía brevedad ni trataba el dolor y cuatro con el actual; src-server/app/llm/model/ollama_chat.py; src-server/app/services/chat.py

> **Hueco:** Faltan por documentar los errores conocidos del modelo elegido.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
