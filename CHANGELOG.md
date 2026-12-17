# Historial de cambios

Cambios del proyecto por fecha. Aún no hay versiones publicadas.

## Sin publicar

### Añadido

- 2026-12-11: esquemas de la base de datos de rutinas y ejercicios, y funciones para guardar, editar, eliminar y consultar rutinas y ejercicios.
- 2026-12-13: `POST /chat`, que responde con el modelo local de Ollama.
- 2026-12-14: catálogo propio de ejercicios y funciones del modelo para consultar rutinas y recomendar ejercicios.
- 2026-12-15: cambios de rutinas desde el chat, guardados solo tras la confirmación del usuario.
- 2026-12-15: entrevista antes de recomendar una rutina y versión más suave de la rutina del día.
- 2026-12-15: app móvil con Tauri 2, con pantallas de chat y de rutinas.
- 2026-12-16: detección de intención en el chat, con formularios, botones y bloqueo de la escritura mientras hay un flujo abierto.
- 2026-12-16: formulario de rutina recomendada, popup para confirmar la eliminación y revisión de los cambios uno a uno.
- 2026-12-16: ajuste temporal de la rutina, con la opción de dejarlo fijo.
- 2026-12-16: añadir ejercicios sin sustituir la rutina, guía de peso por nivel y más ejercicios en el catálogo.
- 2026-12-16: Docker para el servidor, en desarrollo y en despliegue.
- 2026-12-16: métricas de uso del agente en PostHog (UE), solo con consentimiento.
- 2026-12-17: límites de uso del asistente: tamaño del mensaje, peticiones por minuto, longitud de la respuesta y tiempo máximo.

### Cambiado

- 2026-12-11: el código de la base de datos pasa a su propia carpeta.
- 2026-12-14: respuestas del chat más rápidas y base de datos reorganizada con una raíz de composición.
- 2026-12-16: el modelo por defecto pasa a ser `qwen3.5:4b`.
- 2026-12-16: nuevo diseño de la app móvil, con la navegación en un menú superior.
- 2026-12-16: el servidor se organiza en cuatro capas: presentación, aplicación, dominio e infraestructura.
- 2026-12-17: la app abre en la tabla de la rutina de hoy, y se limitan las cargas que propone la IA.
- 2026-12-17: carpetas reestructuradas y ficheros con varias responsabilidades separados por capa.

### Eliminado

- 2026-12-16: el registro local del consumo de tokens por chat, sustituido por las métricas de PostHog.

### Corregido

- 2026-12-16: los cambios de rutina confirmados no se guardaban.
- 2026-12-16: las propuestas de rutina incluían ejercicios que cargaban las articulaciones a evitar.
- 2026-12-17: las preguntas por alternativas a un ejercicio abrían un flujo de rutina; ahora responden con datos del catálogo.
- 2026-12-17: las alternativas se limitan al mismo músculo, y el asistente deja de proponer ejercicios si el dolor se repite.
