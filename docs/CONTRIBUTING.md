# Cómo contribuir a Mango AI Assistant

## Contexto

Mango AI Assistant es un asistente de IA móvil para gestionar rutinas de entrenamiento, con el modelo y la base de datos en el ordenador del usuario. Léelo antes de contribuir: [README.md](../README.md), [AGENTS.md](../AGENTS.md) y [docs/CONSTITUTION.md](CONSTITUTION.md).

## Reglas que no se rompen

- Todo cambio parte de una issue.
- La rama base es `staging`. No se trabaja directamente en `main` ni en `staging`.
- Los commits van en inglés, con formato conventional commit.
- Los datos de entrenamiento y las conversaciones no salen del ordenador del usuario.
- La base de datos guarda solo rutinas, nunca comentarios sobre lesiones, dolor o estado físico.
- No se sube el fichero `.env`.

## Qué cambios se aceptan

- Correcciones de errores, mejoras acotadas, documentación y tests.
- Un cambio que altere el alcance o los principios de [docs/CONSTITUTION.md](CONSTITUTION.md) necesita una issue aprobada antes.

## Flujo de trabajo

1. Abre una issue con `/delivery-workflow`.
2. Escribe la spec, el plan y las tareas en la issue.
3. Trabaja en la rama de la issue, creada desde `staging`.
4. Desarrolla y escribe los tests de cada ronda.
5. Abre la pull request contra `staging`.
6. Atiende la revisión hasta que se apruebe.

## Comprobaciones antes de pedir revisión

Antes de pedir revisión, los tests pasan y la documentación afectada está al día.

- Servidor: desde `src-server/`, `.venv/Scripts/python -m pytest -q` (en Linux y macOS, `.venv/bin/python -m pytest -q`). El entorno se prepara como dice el [`README.md`](../README.md).
- App móvil: desde `src_mobile/`, `npm install` la primera vez y después `npm test`.

## Licencia

El proyecto usa la licencia MIT de [LICENSE](../LICENSE). Conserva el fichero [NOTICE](../NOTICE) si reutilizas el proyecto.
