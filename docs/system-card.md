<!-- setup-compliance sha256=65a9957166c90373f8b645cf703b03866632f8652218ebf838225b356e035f40 -->
# System card

Fecha: 2026-12-11.

## Descripción del sistema

Asistente de IA móvil para gestionar rutinas de entrenamiento por conversación. Tiene tres componentes: una app móvil Tauri 2 con un frontend sencillo, un servidor local en Python con FastAPI y SQLite, y un agente de IA que corre en Ollama en el ordenador del usuario. El móvil se conecta al ordenador por Tailscale, también fuera de casa. El agente consulta las rutinas guardadas y el catálogo de ejercicios, y guarda, edita y elimina rutinas y ejercicios cuando el usuario confirma el cambio que el servidor le muestra.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo» y «Alcance»; entrevista (2026-12-11); src_mobile/src/lib/serverConfig.ts y src_mobile/src/api/

> **Hueco:** Del sistema existen la base de datos del servidor y `POST /chat`, que responde a una conversación con el modelo local, consulta rutinas y catálogo, y guarda, edita y elimina rutinas con la confirmación del usuario, el REST de rutinas bajo `/routines` y el envío opcional de métricas de uso a PostHog. La app móvil existe, con pantallas de chat y de rutinas que llaman al servidor en la URL base guardada en el dispositivo. La conexión por Tailscale está descrita como diseño.

## Uso previsto y fuera de uso

- **Uso previsto:** gestionar las rutinas propias, que el asistente las recuerde y que dé consejos orientativos sobre lo que el usuario cuenta.
- **Usuarios:** una sola persona, el propio usuario, con una demostración al evaluador del proyecto.
- **Fuera de uso:** consejo médico o diagnóstico, uso por varias personas, despliegue en la nube y decisiones sobre personas.

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11)

## Modelos y datos

El sistema usa un modelo de lenguaje de terceros ejecutado en local con Ollama. No hay modelo ni datos de entrenamiento propios, así que no hay model card ni data card. Los datos del sistema son las rutinas del usuario y un catálogo propio de ejercicios en SQLite; el chat consulta los dos y guarda, edita y elimina rutinas con la confirmación del usuario. El catálogo solo se consulta. Con consentimiento, el servidor envía a PostHog el resultado de cada petición, sin texto de la conversación; qué envía está en [dpia.md](dpia.md).

El modelo por defecto es `qwen3.5:4b` en Ollama, con 4.2B parámetros, cuantización Q4_K_M, licencia Apache 2.0 y capacidad de funciones (*tools*). La variable de entorno `MANGO_OLLAMA_MODEL` lo cambia por otro modelo descargado en Ollama, que tiene que admitir funciones: si no las admite, `POST /chat` responde 503 con un mensaje que lo dice. Un modelo de nube reenviaría la conversación a ollama.com, así que el servidor no arranca si el nombre del modelo acaba en `:cloud` o en `-cloud`. Arrancar Ollama con `OLLAMA_NO_CLOUD=1` desactiva sus funciones de nube y cubre los modelos de nube con otro nombre.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; entrevista (2026-12-11); src-server/app/application.py y src-server/app/telemetry/model/posthog_telemetry.py; `ollama show qwen3.5:4b`; documentación de Ollama (FAQ, «How do I disable Ollama's cloud features?»)

> **Hueco:** Faltan la versión y el proveedor del modelo por defecto: `ollama show` solo da la etiqueta `qwen3.5:4b`.

## Evaluación

Las ocho funciones que el agente puede ejecutar llevan tests: la consulta de la rutina de un día y la del catálogo, y las seis de escritura, que guardan, editan y eliminan rutinas y ejercicios. Los tests cubren que un cambio sin confirmación no llega a la base, que un «no» nunca escribe, el día ocupado, los nombres ambiguos o inexistentes, los argumentos no válidos y una sola escritura por mensaje. El agente no memoriza lo que el usuario cuenta de su cuerpo.

Fuente: docs/CONSTITUTION.md, sección «Principios»; src-server/app/services/tests/test_chat_tools.py, src-server/app/services/tests/test_routine_apply.py, src-server/app/services/tests/test_routine_confirmation.py, src-server/app/services/tests/test_chat_changes.py, src-server/app/services/tests/test_chat_reply.py, src-server/app/services/tests/test_chat_safety.py y src-server/app/database/model/tests/test_sqlite_training_writer.py

> **Hueco:** No hay métricas ni pruebas de calidad de los consejos. El registro local de trazas no está activo (la fuente es .env.example, que solo trae variables comentadas).

## Limitaciones y riesgos

- Un modelo local puede equivocarse. Sus consejos son orientativos y no sustituyen a un profesional.
- Las respuestas dependen del modelo que se elija y de lo que el equipo pueda ejecutar. El servidor pide al modelo que no razone y a Ollama que lo mantenga cargado 30 minutos después de cada respuesta. Con `qwen3.5:9b` solo en CPU, una ventana de 16384 tokens y la misma conversación de prueba, `POST /chat` tardaba 580,62 s con el modelo sin cargar y 581,57 s justo después cuando el modelo razonaba. Sin razonamiento y con el prompt de sistema que aún no pedía brevedad ni trataba el dolor, tardaba 115,12 s con el modelo sin cargar, 128,79 s justo después y 93,84 s a los 6 minutos, sin volver a cargar el modelo. Con `llama3.2`, un modelo sin razonamiento, y ese mismo prompt, respondió en 48,45 s. Los tiempos con el prompt que ya pedía brevedad y trataba el dolor están en el punto siguiente.
- El prompt de sistema pide respuestas breves y directas, con más detalle solo cuando el usuario lo pide. Siempre que el usuario menciona dolor o una lesión, aunque pida otra cosa, como una rutina, pide empezar diciendo que pare el ejercicio que duele y consulte a un profesional, sin proponer seguir haciéndolo. Con `qwen3.5:9b` solo en CPU, sin razonamiento, una ejecución por prompt y tres preguntas fijas (un ejercicio para isquiotibiales, una rutina de cuerpo completo para principiante y dolor de rodilla en la sentadilla), con el prompt que no pedía brevedad ni trataba el dolor el modelo respondía en 110,2 s, 343,8 s y 160,5 s, con 199, 718 y 358 palabras (1302, 4281 y 2343 caracteres). Con el prompt que ya pedía brevedad y trataba el dolor, antes de añadir las funciones, respondía en 44,1 s, 55,9 s y 30,2 s, con 39, 95 y 60 palabras (273, 601 y 378 caracteres). A una cuarta pregunta, una rutina de pecho para mañana con dolor de hombro en el press de banca, respondía en 62,4 s, con 148 palabras (944 caracteres). El tiempo de la primera pregunta incluye la carga del modelo.
- Cuando el modelo pide alguna función, el servidor hace una segunda llamada al modelo con los resultados, sin funciones, y esa llamada suma su tiempo al de la respuesta. El servidor ejecuta como mucho cuatro llamadas a funciones por mensaje y descarta el resto.
- La app deja de esperar la respuesta de `POST /chat` a los 120 s. Con las funciones, en un equipo con Ollama solo en CPU (AMD Ryzen 5 con gráfica integrada y 15 GB de RAM), con base de datos temporal y tres mensajes seguidos, `qwen3.5:9b` tardó 207,7 s en responder al saludo del primer mensaje, más que ese límite; 38,2 s en responder a la petición de guardar una rutina, sin llamar a la función que la guarda; y 23,3 s en la consulta de rutinas. Con `qwen3.5:4b`, el modelo por defecto, tardó 87,8 s, 49,3 s llamando a `save_routine` y 16,1 s.
- El modelo decide si llama a las funciones y con qué argumentos. Puede responder sin consultar la rutina o el catálogo, o no pasar la articulación a evitar aunque el usuario mencione dolor; entonces el catálogo no la excluye.
- El modelo elige también los argumentos de las funciones de escritura: puede proponer un cambio distinto del que pidió el usuario o no repetir la llamada tras la confirmación. El servidor solo escribe el cambio que el usuario ve y confirma; si tras la confirmación no se guarda nada, la respuesta lo dice.
- El prompt no pide al modelo el aviso de que sus consejos no sustituyen a un profesional. El servidor añade al final de la respuesta un aviso fijo de consultar a un profesional solo cuando consulta el catálogo evitando al menos una articulación y el modelo no lo ha escrito ya, así que el aviso depende de que el modelo pase esa articulación. En el resto de respuestas de `POST /chat` no está garantizado y la app tendrá que mostrarlo de forma fija. En la medición anterior a las funciones, el modelo solo lo escribió por su cuenta en la respuesta sobre el hombro.
- Cumplir el prompt no garantiza respuestas correctas. En esa medición, las dos respuestas sobre dolor pidieron parar el ejercicio y consultar a un profesional sin proponer el ejercicio que duele, pero la del hombro propuso fondos y flexiones, que también cargan el hombro. Las cuatro respuestas tenían errores en nombres de ejercicios, en la elección de ejercicios o en la redacción.
- El servidor pide a Ollama una ventana de contexto de 16384 tokens. Una conversación más larga no llega entera al modelo, que responde sin ver todo el historial.
- El asistente no toma decisiones sobre personas.

Consulta la clasificación en [ai-act.md](ai-act.md), la evaluación de impacto en [dpia.md](dpia.md) y el análisis de amenazas en [security.md](security.md).

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); medición de `POST /chat` en este equipo con una conversación de prueba fija, antes y después de desactivar el razonamiento; medición de `POST /chat` en este equipo con preguntas fijas, tres con el prompt que no pedía brevedad ni trataba el dolor y cuatro con el que ya los trataba, antes de las funciones; medición de `POST /chat` con las funciones, `qwen3.5:9b` y `qwen3.5:4b` (2026-12-16); src_mobile/src/api/chatClient.ts; src-server/app/llm/model/ollama_chat.py; src-server/app/services/chat/; src-server/app/services/chat_tools/

> **Hueco:** Faltan por documentar los errores conocidos del modelo elegido.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
