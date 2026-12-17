# Seguridad

## Reportar una vulnerabilidad

El repositorio es privado y no tiene activado el reporte privado de vulnerabilidades de GitHub.

- Si el fallo permite leer o cambiar las rutinas de otra persona, o sacar datos de su ordenador, avisa primero a la persona responsable del repositorio, la cuenta de GitHub `Papushy`, por un canal privado. Hazlo antes de describir el fallo en una issue.
- Para el resto de fallos, abre una issue en el repositorio.

En el informe incluye la parte afectada (servidor, app móvil o Docker), los pasos para reproducir el fallo y qué permite hacer. No incluyas rutinas reales, conversaciones, datos de salud ni claves como `MANGO_POSTHOG_KEY`.

La respuesta llega en un plazo orientativo de 7 días.

## Alcance

Este documento cubre la rama `main` y la rama base `staging`. Incluye:

- el servidor de `src-server/`, ejecutado con `uvicorn` o con Docker;
- la app móvil de `src_mobile/`.

Las amenazas conocidas y sus mitigaciones están en el [modelo de amenazas](docs/security.md).

Quedan fuera:

- los fallos de Ollama, del modelo de lenguaje, de PostHog y de Tailscale, que se reportan a sus proyectos;
- exponer el servidor a la red fuera de `127.0.0.1` o de Tailscale, que el proyecto no admite.
