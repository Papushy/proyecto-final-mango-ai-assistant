# Mango AI Assistant

Asistente de IA móvil que guarda, edita, elimina y consulta rutinas de entrenamiento por conversación. La app Tauri 2 corre en el móvil; el servidor, la base de datos y el modelo de IA corren en tu ordenador, y el móvil se conecta a él también fuera de casa.

> **Estado:** el proyecto está en fase de diseño. Todavía no hay código, así que los requisitos y el arranque describen el stack previsto.

## Requisitos

- [Node.js](https://nodejs.org) 24 o superior y [Rust](https://www.rust-lang.org/tools/install), para la app Tauri 2.
- [Android Studio](https://developer.android.com/studio) con el SDK de Android, para compilar la app móvil.
- [Python](https://www.python.org/downloads/) 3.12 o superior, para el servidor local con FastAPI y SQLite.
- [Ollama](https://ollama.com/download) con un modelo que admita tool calling, para el agente de IA.
- [Tailscale](https://tailscale.com/download) en el ordenador y en el móvil, para conectarlos fuera de casa.

## Arranque

El arranque se completará cuando exista el código. El orden previsto es:

### 1. Servidor local

Instalar las dependencias de Python, descargar el modelo con Ollama y arrancar FastAPI en el ordenador.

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
- [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md): cómo proponer cambios.
- [`AGENTS.md`](AGENTS.md): reglas para agentes de IA.

## Desarrollo con agentes

El proyecto usa el paquete `venturars/delivery-workflow`, declarado en [`apm.yml`](apm.yml). Las tareas se llevan con `/delivery-workflow`, con `staging` como rama base. Las reglas para los agentes están en [`AGENTS.md`](AGENTS.md).
