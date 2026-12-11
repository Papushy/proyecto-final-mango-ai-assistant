# Mango AI Assistant

Asistente de IA móvil que guarda, edita, elimina y consulta rutinas de entrenamiento por conversación. La app Tauri 2 corre en el móvil; el servidor, la base de datos y el modelo de IA corren en tu ordenador, y el móvil se conecta a él también fuera de casa.

> **Estado:** del servidor existe la base de datos: los esquemas de las tablas de rutinas y ejercicios, la función que crea el fichero y las funciones que guardan, editan, eliminan y consultan rutinas y ejercicios. La API, el agente y la app aún no existen, así que el resto de los requisitos y del arranque describe el stack previsto.

## Requisitos

- [Node.js](https://nodejs.org) 24 o superior y [Rust](https://www.rust-lang.org/tools/install), para la app Tauri 2.
- [Android Studio](https://developer.android.com/studio) con el SDK de Android, para compilar la app móvil.
- [Python](https://www.python.org/downloads/) 3.12 o superior, para el servidor local con FastAPI y SQLite.
- [Ollama](https://ollama.com/download) con un modelo que admita tool calling, para el agente de IA.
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

La base de datos es el fichero `src-server/app/database/create_database/data/mango.db`, que no se sube al repositorio. Lo crea la función `initialize_database` de `app/database/create_database/initialize.py` si no existe, y no toca uno que ya existe. El servidor la llamará al arrancar; hoy la usan los tests.

Los módulos `app/database/routines.py` y `app/database/exercises.py` guardan, editan, eliminan y consultan rutinas y ejercicios. Cada función recibe como primer parámetro una conexión SQLite abierta y no confirma la transacción: la confirma quien la llama. Eliminar una rutina elimina también sus ejercicios. `get_routine_by_name` devuelve una lista con todas las rutinas de ese nombre, vacía si no hay ninguna.

Falta descargar el modelo con Ollama y arrancar FastAPI en el ordenador: esa parte aún no existe.

### 2. App móvil

Instalar las dependencias de Node y ejecutar la app en un móvil Android con Tauri 2.

### 3. Conexión desde fuera de casa

Iniciar sesión con Tailscale en el ordenador y en el móvil, y apuntar la app a la dirección Tailscale del ordenador.

### 4. Variables de entorno

El fichero `.env` es local y no se sube al repositorio. [`.env.example`](.env.example) lista las variables que el proyecto lee.

## Cuando algo falla

| Síntoma | Qué hacer |
| --- | --- |
| La app no conecta con el servidor | Comprueba que el servidor está arrancado y que Tailscale está activo en el ordenador y en el móvil. |
| El agente no responde | Comprueba que Ollama está en marcha y que el modelo está descargado. |

## Documentación

- [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): mapa de capas y dónde va cada archivo.
- [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md): cómo proponer cambios.
- [`AGENTS.md`](AGENTS.md): reglas para agentes de IA.

## Desarrollo con agentes

El proyecto usa el paquete `venturars/delivery-workflow`, declarado en [`apm.yml`](apm.yml). Las tareas se llevan con `/delivery-workflow`, con `staging` como rama base. Las reglas para los agentes están en [`AGENTS.md`](AGENTS.md).
