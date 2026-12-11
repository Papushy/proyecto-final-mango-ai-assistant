# Mango AI Assistant

Asistente de IA móvil para gestionar rutinas de entrenamiento por conversación, con el modelo y la base de datos en el ordenador del usuario.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): mapa de capas, rutas, catálogo de errores y verificación de fronteras.

## Comandos

Stack: app Tauri 2 con frontend en TypeScript, y servidor local en Python con FastAPI, SQLite y Ollama. Hoy solo existe la base de datos de rutinas del servidor, en `server/`; la app, la API y el agente aún no existen.

Servidor, con los comandos lanzados desde `server/` y un entorno virtual en `server/.venv/`:

- Instalar: `pip install -r requirements.txt`.
- Probar: `pytest`.
- Comprobar las fronteras entre capas: `lint-imports`.
- Llenar una base sin rutinas con la semana de ejemplo de la demo: `python semilla.py [ruta]`. Sin ruta usa `server/data/mango.db`.

En Windows, sin activar el entorno: `.venv/Scripts/python -m pytest -q` y `.venv/Scripts/lint-imports`.

Previstos, se fijan al crear cada parte:

- Instalar, probar y arrancar la app móvil: `npm install`, `npm test` y `npm run tauri android dev`.
- Arrancar la API del servidor: `uvicorn main:app`.

## Cómo se trabaja

Modo `team`, con `staging` como rama base. Cada tarea va en una rama propia, con su issue y su pull request contra `staging`.

## Idioma

Documentación y respuestas en español. Commits en inglés.
