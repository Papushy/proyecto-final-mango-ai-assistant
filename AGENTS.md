# Mango AI Assistant

Asistente de IA móvil para gestionar rutinas de entrenamiento por conversación, con el modelo y la base de datos en el ordenador del usuario.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): mapa de capas, árbol de `src-server/app/` y `src_mobile/`, y criterios de ubicación de cada archivo.

## Comandos

Stack: app Tauri 2 con frontend en TypeScript (`src_mobile/`), y servidor local en Python con FastAPI, SQLite y Ollama. Del servidor existen la base de datos (`src-server/app/database/`) y la API: `POST /chat` con el agente, la detección de intención que abre flujos en el chat (formularios y botones), `POST /chat/recommendation` para la rutina recomendada desde un formulario, un identificador de chat y funciones de consulta de rutinas y del catálogo y de escritura con confirmación en la conversación; REST de rutinas bajo `/routines` para consultar, guardar, editar y eliminar rutinas y ejercicios sin el agente; y la consulta del consumo de tokens por chat bajo `/usage`. Del cliente móvil existen pantallas de chat, de rutinas y de consumo de tokens (la app reenvía el `chat_id`), un menú desplegable para cambiar entre ellas, clientes HTTP y la URL base del servidor persistida en el dispositivo. La conexión remota por Tailscale en el servidor sigue pendiente. Del consumo de tokens quedan pendientes: dos tests de API (una respuesta sin recuentos de Ollama guarda 0 tokens y 1 llamada, y una petición rechazada con 422 no guarda consumo) y corregir `docs/system-card.md`, que aún dice que la app es solo diseño. El consumo no se borra sin borrar `mango.db`: está decidido y recogido en la DPIA, y solo se revisa si la app se distribuye a otras personas.

- Servidor, desde `src-server/`: crear el entorno con `python -m venv .venv`, instalar con `.venv/Scripts/python -m pip install -r requirements.txt` y probar con `.venv/Scripts/python -m pytest -q`. Arrancar con `.venv/Scripts/python -m uvicorn main:app`, con Ollama en marcha. La raíz de composición y el resto de rutas las fija [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). En Linux y macOS, el intérprete es `.venv/bin/python`.
- Servidor con Docker, desde `src-server/`: `docker compose up -d --build` (despliegue) o `docker compose -f compose.yaml -f compose.dev.yaml up --build` (desarrollo), con Ollama en marcha en el ordenador. Detalle en [README.md](README.md).
- App móvil, desde `src_mobile/`: `npm install`, `npm test` y `npm run tauri android dev` (primera vez Android: `npm run tauri android init` si hace falta).

## Cómo se trabaja

Modo `team`, con `staging` como rama base. Cada tarea va en una rama propia, con su issue y su pull request contra `staging`.

## Idioma

Documentación y respuestas en español. Commits en inglés.

<!-- delivery-workflow:context7 -->
## Context7

Antes de escribir código o configuración con estas librerías, consulta su documentación actual con Context7 (use context7) y respeta la versión que usa el proyecto:

- fastapi
- httpx
- httpx2
- ollama
- pytest
- uvicorn

Context7 envía el nombre de la librería y la pregunta a un servicio de terceros: no incluyas secretos, datos personales ni código privado en una consulta.
<!-- /delivery-workflow:context7 -->
