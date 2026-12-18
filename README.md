# Mango AI Assistant

Asistente de IA móvil que guarda, edita, elimina y consulta rutinas de entrenamiento por conversación. La app Tauri 2 corre en el móvil; el servidor y la base de datos corren en tu ordenador, y el modelo de IA en la nube de [Groq](https://groq.com). La conversación y los datos de rutinas que usa el agente salen a Groq.

> **Estado:** funcionan el servidor (chat con Groq, REST de rutinas y métricas con consentimiento) y la app Android (chat y pantallas de rutinas). La conexión remota por Tailscale aún no está implementada en el servidor.

## Requisitos

- [Node.js](https://nodejs.org) 24 o superior y [Rust](https://www.rust-lang.org/tools/install), para la app Tauri 2.
- [Android Studio](https://developer.android.com/studio) con el SDK de Android, para compilar la app móvil.
- [Python](https://www.python.org/downloads/) 3.12 o superior, para el servidor local con FastAPI y SQLite.
- Una clave de [Groq](https://console.groq.com/keys) y conexión a internet, para el agente de IA.
- [Docker](https://docs.docker.com/get-started/get-docker/), opcional, para ejecutar el servidor en un contenedor.
- [Tailscale](https://tailscale.com/download) en el ordenador y en el móvil, para conectarlos fuera de casa.

## Arranque

### 1. Servidor local

Desde `src-server/`, instala las dependencias y ejecuta los tests:

```sh
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q
```

En Linux y macOS, el intérprete es `.venv/bin/python`.

Copia `.env.example` como `.env` en la raíz, pon tu clave en `MANGO_GROQ_API_KEY` y arranca el servidor:

```sh
.venv/Scripts/python -m uvicorn main:app
```

El servidor escucha en `http://127.0.0.1:8000`, solo para el propio ordenador. Al arrancar crea o actualiza la base `src-server/app/database/data/mango.db`, que no se sube al repositorio, sin perder rutinas.

#### Con Docker

Alternativa al entorno de Python. Desde `src-server/`:

```sh
# Despliegue: se reinicia solo si falla
docker compose --env-file ../.env up -d --build
docker compose down

# Desarrollo: recoge los cambios de app/ sin reconstruir la imagen
docker compose --env-file ../.env -f compose.yaml -f compose.dev.yaml up --build
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps server python -m pytest -q
```

Usa el mismo puerto que `uvicorn`: arranca un modo cada vez. Cada modo guarda su base en un volumen (`mango_data` y `mango-dev_data`), distinto del `mango.db` sin Docker; `docker compose down -v` lo borra con todas las rutinas.

### 2. App móvil

Con el servidor en marcha, desde `src_mobile/`:

```sh
npm install
npm test
npm run tauri android dev
```

La primera compilación para Android puede requerir `npm run tauri android init` y los [requisitos de Tauri 2 para Android](https://v2.tauri.app/start/prerequisites/#configure-for-mobile-targets). `npm run tauri dev` abre la app en escritorio. La URL del servidor se cambia en el menú, **Opciones**.

### 3. Conexión desde fuera de casa

Inicia sesión con Tailscale en el ordenador y en el móvil, y apunta la app a la dirección Tailscale del ordenador.

### 4. Variables de entorno

[`.env.example`](.env.example) lista las variables; cópialo como `.env`, que no se sube al repositorio.

| Variable | Por defecto | Para qué |
| --- | --- | --- |
| `MANGO_GROQ_API_KEY` | vacía | Clave de Groq. Sin ella el chat responde 503. |
| `MANGO_GROQ_MODEL` | `openai/gpt-oss-20b` | Modelo de Groq. Tiene que admitir funciones. |
| `MANGO_POSTHOG_KEY` | vacía | Activa las métricas de uso; sin clave no se envía nada. |
| `MANGO_POSTHOG_HOST` | `https://eu.i.posthog.com` | Servidor de PostHog en la UE (también `https://eu.posthog.com`). |

Todas se leen del `.env`; una variable del entorno tiene prioridad. Con Docker, añade `--env-file ../.env` a `docker compose`.

El nivel gratuito de Groq limita las peticiones y los tokens por minuto y por día, y cada mensaje del chat hace varias llamadas: consulta tus [límites](https://console.groq.com/settings/limits).

Para usar el asistente, consulta [`docs/USAGE.md`](docs/USAGE.md).

## Cuando algo falla

| Síntoma | Qué hacer |
| --- | --- |
| La app no conecta con el servidor | Comprueba que el servidor está arrancado y que Tailscale está activo en el ordenador y en el móvil. |
| El servidor no arranca: no reconoce la base de datos | Haz copia de `mango.db` y crea una base nueva, o restaura una copia compatible. |
| `/chat` responde 503: no se puede conectar con Groq | Comprueba la conexión a internet. |
| `/chat` responde 503: la clave falta o no es válida | Revisa `MANGO_GROQ_API_KEY` y reinicia el servidor. |
| `/chat` responde 503: el modelo no está disponible | Quita `MANGO_GROQ_MODEL` o pon un modelo vigente. |
| `/chat` responde 429 | Has llegado a un límite de Groq. Espera y vuelve a intentarlo. |

El resto de códigos de `/chat` está en [`docs/USAGE.md`](docs/USAGE.md#post-chat).

## Documentación

- [`docs/USAGE.md`](docs/USAGE.md): uso del asistente, cambios con confirmación y contrato de `POST /chat`.
- [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): mapa de capas, árboles de `src-server/app/` y `src_mobile/`, REST de `/routines` y flujos del chat.
- [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md): cómo proponer cambios.
- [`AGENTS.md`](AGENTS.md): reglas para agentes de IA.

## Desarrollo con agentes

El proyecto usa el paquete `venturars/delivery-workflow`, declarado en [`apm.yml`](apm.yml). Las tareas se llevan con `/delivery-workflow`, con `staging` como rama base. Las reglas para los agentes están en [`AGENTS.md`](AGENTS.md).
