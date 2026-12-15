# Mango AI Assistant

Asistente de IA móvil para gestionar rutinas de entrenamiento por conversación, con el modelo y la base de datos en el ordenador del usuario.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): mapa de capas, árbol de `src-server/app/` y criterios de ubicación de cada archivo.

## Comandos

Stack: app Tauri 2 con frontend en TypeScript, y servidor local en Python con FastAPI, SQLite y Ollama. Del servidor existen la base de datos (`src-server/app/database/`) y la API, con `POST /chat` y el agente con funciones de consulta de rutinas y del catálogo, y de escritura de rutinas y ejercicios; el chat entrevista preferencias antes de recomendar una rutina completa y puede adaptar el entreno del día en la conversación sin tocar la rutina guardada hasta que el usuario confirme un cambio permanente; la app aún no existe. Los comandos que faltan se fijan al crear cada parte:

- Servidor, desde `src-server/`: crear el entorno con `python -m venv .venv`, instalar con `.venv/Scripts/python -m pip install -r requirements.txt` y probar con `.venv/Scripts/python -m pytest -q`. Arrancar con `.venv/Scripts/python -m uvicorn main:app`, con Ollama en marcha. La raíz de composición y el resto de rutas las fija [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). En Linux y macOS, el intérprete es `.venv/bin/python`.
- App móvil (prevista): instalar, probar y arrancar con `npm install`, `npm test` y `npm run tauri android dev`.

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
