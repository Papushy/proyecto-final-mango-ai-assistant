# Mango AI Assistant

Asistente de IA móvil que guarda, edita, elimina y consulta rutinas de entrenamiento por conversación. La app Tauri 2 corre en el móvil; el servidor, la base de datos y el modelo de IA corren en tu ordenador, y el móvil se conecta a él también fuera de casa.

> **Estado:** del servidor existen la base de datos y la API. La base de datos tiene los esquemas de las tablas de rutinas y ejercicios, del catálogo de ejercicios y del consumo de tokens por chat (`consumo_chats`), la función que crea el fichero y las funciones que guardan, editan, eliminan y consultan rutinas y ejercicios. La API tiene `POST /chat`, que responde a una conversación con el modelo local de Ollama; el modelo consulta las rutinas guardadas y el catálogo de ejercicios; antes de recomendar una rutina completa recoge en la conversación lo que falte de objetivo, material, nivel y grupos musculares; si el usuario está cansado o mal hoy puede proponer una versión más suave solo en el chat sin cambiar la rutina guardada; y guarda, edita y elimina rutinas y ejercicios cuando el usuario confirma el cambio. Además expone rutinas por REST bajo `/routines` (consultar, guardar, editar y eliminar rutinas y ejercicios sin pasar por el agente) y mide el consumo de tokens de cada chat, que se consulta bajo `/usage`. Existe la app móvil en `src_mobile/` (Tauri 2, Android): chat, pantallas de rutinas y URL base del servidor configurable en el dispositivo. La conexión remota por Tailscale entre móvil y servidor aún no está implementada en el servidor.

## Requisitos

- [Node.js](https://nodejs.org) 24 o superior y [Rust](https://www.rust-lang.org/tools/install), para la app Tauri 2.
- [Android Studio](https://developer.android.com/studio) con el SDK de Android, para compilar la app móvil.
- [Python](https://www.python.org/downloads/) 3.12 o superior, para el servidor local con FastAPI y SQLite.
- [Ollama](https://ollama.com/download) con un modelo que admita tool calling, para el agente de IA.
- [Docker](https://docs.docker.com/get-started/get-docker/), opcional, para ejecutar el servidor en un contenedor.
- [Tailscale](https://tailscale.com/download) en el ordenador y en el móvil, para conectarlos fuera de casa.

## Arranque

El arranque se completa a medida que se crea cada parte. El orden es:

### 1. Servidor local

Para instalar las dependencias del servidor y ejecutar sus tests, desde `src-server/`:

```sh
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q
```

En Linux y macOS, el intérprete del entorno es `.venv/bin/python`.

La base de datos es el fichero `src-server/app/database/data/mango.db`, que no se sube al repositorio. El servidor crea o actualiza la base al arrancar, antes de atender peticiones, llamando a `initialize_database` de `app/database/sqlite/initialize.py` desde el ciclo de vida de FastAPI. Crear la app sin arrancarla no crea el fichero. La versión del esquema va en la propia base (`PRAGMA user_version`). Una base existente recibe los esquemas SQL pendientes en `app/database/sqlite/query/` sin perder rutinas ni ejercicios; una base al día no se modifica. Dónde va cada archivo lo fija [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

Los módulos `app/database/dao/routines.py` y `app/database/dao/exercises.py` guardan, editan, eliminan y consultan rutinas y ejercicios. Cada función recibe como primer parámetro una conexión SQLite abierta y no confirma la transacción: la confirma quien la llama. Eliminar una rutina elimina también sus ejercicios. `get_routine_by_name` devuelve una lista con todas las rutinas de ese nombre, vacía si no hay ninguna.

`app/database/dao/exercise_catalog.py` consulta el catálogo de ejercicios (solo lectura). Admite filtros opcionales por grupo muscular principal, material y nivel, y por articulaciones a evitar. Expone el vocabulario admitido en constantes. Si un filtro lleva un valor desconocido, lanza un error que nombra el filtro y no repite el valor recibido. El chat la usa con la función de consulta del catálogo.

Para conversar con el modelo, descarga con Ollama el modelo por defecto, `qwen3.5:4b`, y arranca el servidor desde `src-server/` con Ollama en marcha:

```sh
ollama pull qwen3.5:4b
.venv/Scripts/python -m uvicorn main:app
```

El servidor escucha solo en el propio ordenador, en `http://127.0.0.1:8000`, el valor por defecto de `uvicorn`. La conexión desde el móvil por Tailscale aún no existe. El servidor habla con Ollama en `http://127.0.0.1:11434`: ni `OLLAMA_HOST` ni las variables de proxy del entorno cambian ese destino; `MANGO_OLLAMA_HOST` solo admite direcciones del propio ordenador. Para usar otro modelo, consulta «Variables de entorno».

`POST /chat` recibe la conversación entera, de la más antigua a la más reciente, y devuelve la respuesta del modelo. El servidor no guarda la conversación: cada petición lleva el historial completo.

Para responder, el modelo puede usar dos funciones de consulta: consultar la rutina guardada de un día de la semana o de `hoy`, y consultar el catálogo con filtros por grupo muscular principal, material, nivel y articulaciones a evitar. `hoy` es la fecha del ordenador del servidor en el momento de la petición, y el servidor dice al modelo qué día de la semana es. Los días, filtros y articulaciones se aceptan con mayúsculas y tildes. La consulta del catálogo devuelve como mucho 13 ejercicios y cuántos cumplían los filtros; antes de ese corte reparte los ejercicios entre los grupos musculares principales, uno de cada grupo por turno, para que no queden grupos fuera. Las funciones de consulta abren la base en modo solo lectura. El servidor ejecuta como mucho cuatro llamadas a funciones por mensaje; si el modelo pide alguna, hace una segunda llamada al modelo con los resultados para obtener la respuesta, que tarda más. Las llamadas a funciones y sus resultados no llegan al cliente.

Si pides recomendar o crear una rutina completa con ejercicios del catálogo, el modelo primero recoge en la conversación lo que falte de tu objetivo de entrenamiento, el material disponible, tu nivel y al menos un grupo muscular de interés; solo entonces consulta el catálogo y propone ejercicios concretos con series, repeticiones y peso cuando toque. Si el historial ya trae esas preferencias, no repite toda la entrevista.

El modelo tiene además seis funciones de escritura: guardar una rutina con sus ejercicios en un día, editar el nombre y el día de una rutina, eliminar una rutina con sus ejercicios, guardar un ejercicio al final de una rutina, editar un ejercicio y eliminar un ejercicio. Una rutina se señala por su día, por `hoy` o por su nombre, y un ejercicio por su nombre dentro de la rutina. Los nombres tienen como mucho 100 caracteres, una rutina nueva lleva de 1 a 20 ejercicios, las series y las repeticiones son enteros mayores que cero y el peso es un número no negativo o ninguno.

Ninguna función de escritura escribe a la primera: el servidor valida los argumentos, localiza la rutina y el ejercicio y añade al final de la respuesta el cambio completo (día, rutina y, por ejercicio, nombre, series, repeticiones y peso; en una edición, los valores de antes y los de después; al eliminar una rutina, sus ejercicios; al guardar un ejercicio, la posición que tomará en la rutina) con la petición de confirmarlo. El cambio se guarda solo si el mensaje del asistente justo anterior al tuyo contiene la propuesta completa de ese mismo cambio con el mismo texto, tu mensaje es una confirmación y el modelo repite la misma llamada. La comparación solo ignora los espacios y los saltos de línea: si el modelo cambia los argumentos, aunque solo quite ejercicios o cambie mayúsculas, tildes o signos de un nombre, el cambio nuevo se vuelve a proponer. Como la posición cambia al guardar un ejercicio, reenviar la misma confirmación vuelve a proponerlo y no lo guarda dos veces. El aviso de cambio guardado no es una propuesta: confirmarlo no vuelve a guardar el cambio. Un mensaje cuenta como confirmación solo si responde a una propuesta y empieza por sí, vale, ok, confirmo, adelante, de acuerdo, hazlo, dale, guárdalo, guárdala, bórralo, bórrala, elimínalo o elimínala, sin distinguir mayúsculas, tildes ni el resto de signos; un mensaje que contiene la palabra «no» o un signo de interrogación (`?` o `¿`) no confirma nada.

Al guardar, el servidor añade a la respuesta el cambio guardado; si confirmas una propuesta y no se guarda ningún cambio, añade que no se ha guardado nada. Un mensaje que no responde a una propuesta no lleva ese aviso. Si el día ya tiene otra rutina, o un nombre no existe o coincide con varias rutinas o ejercicios, la función no propone nada y el modelo te pregunta qué hacer; si eliges sustituir la rutina del día, el cambio dice qué rutina y qué ejercicios se eliminan. Las recomendaciones del catálogo que aceptas se guardan como rutina del mismo modo.

El servidor procesa como mucho una función de escritura por mensaje; las demás reciben un error y no proponen ni guardan nada. Las funciones de escritura abren la base en lectura y escritura sin crearla, y cada cambio se guarda entero o no se guarda. El registro del servidor anota cada cambio guardado solo con el nombre de la operación, en una línea que sale en la consola de `uvicorn main:app` sin configuración aparte. El servidor pone en nivel INFO solo su propio registro, el logger `app`, y no cambia el de las librerías ni el registro raíz.

Si dices que hoy te sientes cansado, agotado o mal en general, sin pedir diagnóstico, el modelo puede consultar la rutina de hoy y proponer en el chat una versión más suave para hoy, con menos series, repeticiones, peso o sustituciones del catálogo, sin llamar a funciones de escritura ni cambiar la rutina guardada. Para dejar ese cambio fijo en la rutina semanal usa el mismo flujo de propuesta y confirmación que el resto de escrituras. Si no hay rutina guardada para hoy, lo indica y ayuda sin inventar una guardada. Las preferencias de la entrevista y lo que cuentes sobre tu estado o tus sensaciones del día solo orientan la respuesta en esa conversación: no se guardan en la base, no van en los argumentos de las funciones de escritura ni en los nombres de rutinas o ejercicios.

El servidor pide al modelo respuestas breves y directas; para más detalle, pídeselo en la conversación. Siempre que menciones dolor o una lesión, aunque pidas otra cosa, como una rutina, le pide que diga primero que pares el ejercicio que duele y consultes a un profesional, y que pase la articulación que duele como articulación a evitar al consultar el catálogo. El modelo no siempre cumple estas instrucciones: sus consejos son orientativos. Si el servidor consulta el catálogo evitando al menos una articulación, añade al final de la respuesta un aviso fijo que recomienda consultar a un profesional, salvo que el modelo ya lo haya escrito. Ese aviso depende de que el modelo pase la articulación a evitar; en el resto de respuestas, el aviso de que los consejos no sustituyen a un profesional no está garantizado y la app tendrá que mostrarlo de forma fija.

El servidor pide a Ollama una ventana de contexto de 16384 tokens; una ventana mayor usaría más memoria del ordenador. Una conversación que no cabe en esa ventana no llega entera al modelo, aunque `/chat` responda 200.

El servidor pide al modelo que no razone y a Ollama que mantenga el modelo cargado 30 minutos después de cada respuesta, para que el siguiente mensaje no espere a que se cargue de nuevo. Solo las peticiones que llegan a Ollama vuelven a contar los 30 minutos: un mensaje que `/chat` rechaza con 422 no renueva el plazo. Mientras sigue cargado, el modelo ocupa memoria del ordenador; `ollama stop <modelo>` la libera antes. El plazo de 30 minutos está fijado en el código y no se cambia desde el entorno. Las dos opciones, sin razonamiento y con el modelo cargado, se aplican también cuando `MANGO_OLLAMA_MODEL` elige otro modelo.

- **Petición:** `{"chat_id": "...", "messages": [{"role": "user", "content": "..."}]}`. `chat_id` es opcional y, si va, es un UUID; sin él, el servidor abre un chat nuevo con un UUID aleatorio. Un `chat_id` que no es UUID da el 422 sin `code`. Cada mensaje tiene `role` (`user` o `assistant`) y `content` con al menos un carácter que no sea espacio, así que un mensaje en blanco da el 422 sin `code`; hay al menos un mensaje y el último es del usuario.
- **200:** `{"message": {"role": "assistant", "content": "..."}, "chat_id": "..."}`. `chat_id` es el recibido o el que el servidor ha generado; el cliente lo envía en los mensajes siguientes para que cuenten en el mismo chat. La app móvil aún no envía `chat_id`: hasta que lo reenvíe, cada mensaje desde la app cuenta como un chat nuevo, y en `GET /usage` solo es fiable el total de tokens y de llamadas, no el desglose por chat ni `chat_count`.
- **422 con `"code": "conversation_limit"`:** la conversación pasa de 50 mensajes. El servidor no llama al modelo y `detail` pide empezar una conversación nueva.
- **422 sin `code`:** la petición no tiene la forma de arriba. El servidor no llama al modelo y `detail` lista los errores sin repetir el texto enviado.
- **503:** Ollama no está en marcha, corta la conexión a media respuesta, no tiene el modelo descargado o el modelo no admite funciones. `detail` dice cuál de estas causas es.
- **500:** Ollama falla por otra causa, el modelo devuelve una respuesta vacía o el servidor no puede leer o escribir la base de datos. El cuerpo no lleva detalles internos; la causa queda en el registro del servidor, sin el texto de la conversación. Ante un fallo de Ollama, el registro guarda solo el código de estado que devolvió, no su mensaje, que puede llevar texto del modelo.

**Consumo de tokens:** en cada llamada a Ollama, el servidor lee los tokens del prompt y los generados (0 si Ollama no los trae). Al acabar cada `POST /chat` suma los de todas las llamadas de la petición, también las que siguen a una llamada a funciones, y los acumula en el chat de `chat_id` dentro de la base, donde siguen tras reiniciar el servidor. Si una llamada al modelo falla, se guardan las que acabaron antes; una petición rechazada con 422 no guarda nada. Por chat solo se guardan el identificador, los recuentos de tokens y de llamadas y la fecha UTC de la última actualización, nunca texto de la conversación. Si guardar el consumo falla, el chat responde igual y el registro anota solo el tipo de error. Qué se guarda y cuánto tiempo está en [`docs/dpia.md`](docs/dpia.md).

- **`GET /usage`:** `{"total": {...}, "chats": [...]}`. `total` lleva `prompt_tokens`, `completion_tokens`, `total_tokens`, `calls` y `chat_count` de todos los chats; `chats` lleva cada chat con esos recuentos (sin `chat_count`), su `chat_id` y `updated_at`, del más reciente al más antiguo. Sin consumo guardado, todo es 0 y la lista está vacía.
- **`GET /usage/{chat_id}`:** el consumo de un chat, con los mismos campos que cada elemento de `chats`. Responde 404 si el chat no tiene consumo guardado y 422 si `chat_id` no es un UUID.

**Eliminar una rutina desde el chat:** si pides eliminar una rutina, la app abre un popup que pregunta por su día y los músculos que trabaja, con «Sí» y «No»; sin decir el día, antes eliges uno de los que tienen rutina. «Sí» la elimina y «No» la conserva. Los músculos salen de los ejercicios que están en el catálogo; si no está ninguno, el popup nombra la rutina.

**REST de rutinas:** además de `/chat`, el servidor atiende operaciones bajo `/routines` que delegan en los mismos adaptadores de lectura y escritura que el agente, pero sin confirmación por conversación. La app móvil usa este REST en las pantallas de rutinas; el detalle de rutas y códigos HTTP está en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

#### Con Docker

Es una alternativa al entorno de Python. Ollama sigue en el ordenador, fuera de Docker, con el modelo descargado. Desde `src-server/`:

```sh
# Despliegue: se reinicia solo si falla
docker compose up -d --build
docker compose down

# Desarrollo: recoge los cambios de app/ sin reconstruir la imagen
docker compose -f compose.yaml -f compose.dev.yaml up --build
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps server python -m pytest -q
```

El servidor queda en `http://127.0.0.1:8000`, solo para el propio ordenador. Despliegue, desarrollo y `uvicorn` sin Docker usan ese puerto: arranca uno cada vez.

Cada modo tiene su base de datos. Despliegue y desarrollo la guardan en un volumen de Docker (`mango_data` y `mango-dev_data`), que empieza vacío y no es el fichero `mango.db` de la ejecución sin Docker. El volumen se conserva al recrear el contenedor; `docker compose down -v` lo borra con todas las rutinas.

En el contenedor de desarrollo se salta el test que comprueba que `git` ignora la base, porque no hay repositorio.

En Linux, Ollama escucha por defecto solo en `127.0.0.1` y el contenedor no llega a él: tiene que escuchar también en la interfaz de Docker (`OLLAMA_HOST`), sin abrirlo a la red. Este caso no está probado.

### 2. App móvil

Con el servidor en marcha, desde `src_mobile/`:

```sh
npm install
npm test
npm run tauri android dev
```

La primera compilación para Android puede requerir `npm run tauri android init` y el entorno de [Requisitos de Tauri 2 para Android](https://v2.tauri.app/start/prerequisites/#configure-for-mobile-targets). Opcionalmente, `npm run tauri dev` abre la app en escritorio.

En la app, el bloque **Servidor** guarda la URL base del backend en el dispositivo (`http://127.0.0.1:8000` por defecto, la misma que `uvicorn` en local). El chat llama a `POST /chat`; las pantallas de rutinas llaman al REST bajo `/routines`.

### 3. Conexión desde fuera de casa

Iniciar sesión con Tailscale en el ordenador y en el móvil, y apuntar la app a la dirección Tailscale del ordenador.

### 4. Variables de entorno

El fichero `.env` es local y no se sube al repositorio. [`.env.example`](.env.example) lista las variables que el proyecto lee.

`MANGO_OLLAMA_HOST` es la dirección de Ollama; sin ella, o vacía, es `http://127.0.0.1:11434`. Solo admite `http` con puerto en `127.0.0.1`, `localhost`, `[::1]` o `host.docker.internal`: con cualquier otra, el servidor no arranca. Los compose ya la ponen.

`MANGO_OLLAMA_MODEL` elige el modelo de Ollama que usa `/chat`; sin ella, o vacía, es `qwen3.5:4b`. El servidor no carga `.env`: la variable se pone en el entorno del proceso que arranca `uvicorn`, y el modelo tiene que estar descargado con `ollama pull` y admitir funciones (*tool calling*): con uno que no las admite, `/chat` responde 503 a todos los mensajes.

Con un modelo de nube, Ollama reenviaría la conversación a ollama.com y saldría del ordenador. Por eso el servidor no arranca si `MANGO_OLLAMA_MODEL` acaba en `:cloud` o en `-cloud`, sin distinguir mayúsculas. Para cubrir los modelos de nube con otro nombre, arranca Ollama con `OLLAMA_NO_CLOUD=1`, que desactiva sus funciones de nube.

## Cuando algo falla

| Síntoma | Qué hacer |
| --- | --- |
| La app no conecta con el servidor | Comprueba que el servidor está arrancado y que Tailscale está activo en el ordenador y en el móvil. |
| El servidor no arranca y el error dice que no se admiten modelos de nube | Pon en `MANGO_OLLAMA_MODEL` un modelo local descargado, o quita la variable para usar `qwen3.5:4b`, y vuelve a arrancar el servidor. |
| El servidor no arranca porque no reconoce la base de datos | El fichero `mango.db` no coincide con un esquema conocido, o tiene una versión de esquema mayor que la del código. Haz copia de seguridad del fichero y crea una base nueva, o restaura una copia compatible. |
| `/chat` responde 503 y dice que Ollama no está en marcha | Arranca Ollama, o comprueba que sigue en marcha si la respuesta se cortó a medias, y vuelve a intentarlo. |
| `/chat` responde 503 y dice que el modelo no está descargado | Descarga el modelo que nombra el mensaje con `ollama pull`, o pon en `MANGO_OLLAMA_MODEL` uno ya descargado y vuelve a arrancar el servidor. |
| `/chat` responde 503 y dice que el modelo no admite funciones | Pon en `MANGO_OLLAMA_MODEL` un modelo local que admita funciones (*tool calling*), o quita la variable para usar `qwen3.5:4b`, y vuelve a arrancar el servidor. |

## Documentación

- [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): mapa de capas, árboles de `src-server/app/` y `src_mobile/`, y criterios de ubicación de cada archivo.
- [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md): cómo proponer cambios.
- [`AGENTS.md`](AGENTS.md): reglas para agentes de IA.

## Desarrollo con agentes

El proyecto usa el paquete `venturars/delivery-workflow`, declarado en [`apm.yml`](apm.yml). Las tareas se llevan con `/delivery-workflow`, con `staging` como rama base. Las reglas para los agentes están en [`AGENTS.md`](AGENTS.md).
