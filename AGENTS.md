# Mango AI Assistant

Asistente de IA móvil para gestionar rutinas de entrenamiento por conversación, con el modelo y la base de datos en el ordenador del usuario.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.

## Comandos

El proyecto aún no tiene código. Stack previsto: app Tauri 2 con frontend en TypeScript, y servidor local en Python con FastAPI, SQLite y Ollama. Los comandos se fijan al crear cada parte:

- Instalar, probar y arrancar la app móvil: `npm install`, `npm test` y `npm run tauri android dev`.
- Instalar, probar y arrancar el servidor: `pip install -r requirements.txt`, `pytest` y `uvicorn main:app`.

## Cómo se trabaja

Modo `team`, con `staging` como rama base. Cada tarea va en una rama propia, con su issue y su pull request contra `staging`.

## Idioma

Documentación y respuestas en español. Commits en inglés.
