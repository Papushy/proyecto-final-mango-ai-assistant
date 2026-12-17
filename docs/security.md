<!-- setup-compliance sha256=16dde3afc01c477b5335e01dbf0e81bb06e8f7196c3679f518bc0cb256374c9e -->
# Threat model

Fecha: 2026-12-11.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Rutinas de entrenamiento | Base de datos SQLite en el ordenador del usuario, en `src-server/app/database/data/mango.db`, fuera del repositorio | Son los únicos datos personales que se guardan |
| Métricas de uso | Se envían a PostHog (UE) solo con consentimiento | Salen del ordenador; llevan resultado, acción, código de error y duración, sin texto ni identificadores |
| Clave de PostHog | `MANGO_POSTHOG_KEY` en el `.env` de la raíz o en el entorno del servidor | Permite enviar eventos al proyecto |
| Conversación con el agente | Memoria del servidor y del modelo durante la conversación; Ollama puede conservar el contexto en memoria hasta 30 minutos después de la última respuesta | Puede contener datos de salud |
| Modelo local y su configuración | Ollama en el ordenador del usuario | De él dependen las respuestas y las funciones que ejecuta |
| Acceso remoto | Tailscale entre el móvil y el ordenador | Es la vía para llegar al servidor desde fuera de casa |
| Fichero .env | Raíz del proyecto, en el ordenador del usuario | Lleva el token del forge |

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11); src-server/app/database/sqlite/initialize.py y .gitignore; src-server/app/telemetry/model/posthog_telemetry.py; el plazo de 30 minutos en memoria, src-server/app/llm/model/ollama_chat.py

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Usuario | App móvil y ordenador | Gestionar sus rutinas |
| Evaluador del proyecto | Demostración | Valorar el proyecto |
| Persona con acceso al móvil o al ordenador | Físico o remoto | Ver o cambiar datos ajenos |
| Atacante en la red | Red local o internet | Llegar al servidor si está expuesto |
| Texto no fiable | Contenido que entra en la conversación | Manipular al agente |

Fuente: entrevista (2026-12-11)

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones | Rutinas y funciones del agente | Implementada en el servidor: el agente tiene dos funciones de consulta, la rutina de un día y el catálogo, y seis de escritura sobre rutinas y ejercicios, y no tiene acceso a ficheros ni a la red. Todas validan sus argumentos: con un nombre desconocido o un argumento no válido, devuelven un error al modelo; las de consulta no ejecutan la consulta y las de escritura no proponen ni escriben nada. Las de consulta abren la base en modo solo lectura. Las de escritura no escriben a la primera: el servidor muestra el cambio completo y lo guarda solo si el mensaje del asistente justo anterior contiene la propuesta completa de ese cambio con el mismo texto, salvo los espacios y los saltos de línea, el siguiente mensaje del usuario es una confirmación de la lista cerrada, sin la palabra «no» ni signo de interrogación (`?` o `¿`), y el modelo repite la misma llamada. El servidor ejecuta como mucho cuatro llamadas a funciones por mensaje y una sola de escritura |
| T-02 | Fuga de datos por las respuestas | Conversación y rutinas | Implementada en el servidor: el servidor no guarda la conversación, y ni sus registros ni sus respuestas de error llevan el texto de los mensajes ni los argumentos de las funciones del agente. Los errores de las funciones de escritura y del REST no repiten los valores recibidos, los candidatos de un nombre ambiguo o inexistente salen de la base, y el registro de un cambio guardado lleva solo el nombre de la operación. Las funciones de escritura del agente solo guardan día, nombre de rutina y, por ejercicio, nombre, series, repeticiones y peso, y el usuario ve esos valores antes de confirmar. Las llamadas a funciones y sus resultados no llegan al cliente. Los eventos de PostHog pasan por una lista cerrada de propiedades, sin texto de la conversación, y si el envío falla el registro anota solo el tipo de error. El servidor solo admite hosts de PostHog en la UE. Implementada en la app: las peticiones van solo a la URL base que el usuario configura; el cliente no añade proxies ni llama a terceros |
| T-03 | Envenenamiento de datos | Rutinas | Implementada en el servidor: los cambios del chat pasan por las funciones validadas del agente, con confirmación; los del REST pasan por los mismos adaptadores de escritura con validación Pydantic y un cambio por petición en una sola transacción. Implementada en la app: las pantallas de rutinas usan el REST, sin invocar herramientas del agente |
| T-04 | Acceso no autorizado al servidor desde internet | Acceso remoto y rutinas | Hoy el servidor solo escucha en el propio ordenador (`127.0.0.1`); con Docker, el puerto se publica solo en `127.0.0.1` del anfitrión (`src-server/compose.yaml`). Prevista: con la conexión remota, el servidor solo escucha en la interfaz de Tailscale y no se expone a internet |
| T-07 | Consumo excesivo del modelo | Modelo local y disponibilidad del asistente | Implementada en el servidor: mensajes de hasta 2000 caracteres, respuestas de hasta 1024 tokens, 180 segundos por llamada al modelo y 10 peticiones por minuto |
| T-05 | Robo o pérdida del móvil | Rutinas y conversación | Sin mitigación decidida |
| T-06 | Pérdida de las rutinas | Rutinas | Sin mitigación decidida |

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); src-server/app/api/chat.py, src-server/app/telemetry/model/posthog_telemetry.py y src-server/app/application.py; src-server/app/services/chat.py, src-server/app/services/chat_tools.py, src-server/app/services/routine_changes.py, src-server/app/database/model/sqlite_training_reader.py y src-server/app/database/model/sqlite_training_writer.py

> **Hueco:** T-05 y T-06 no tienen mitigación. T-01, T-02 y T-03 están implementadas en el servidor (agente y REST) y en la app móvil (`src_mobile/`). T-04 y la conexión remota por Tailscale en el servidor siguen sin implementar: el servidor solo escucha en `127.0.0.1` y la app usa una URL base HTTP configurable.

## Riesgo residual

El diseño deja sin mitigar el robo del móvil y la pérdida de datos. Mientras no existan, la persona responsable del proyecto es quien acepta ese riesgo.

Fuente: entrevista (2026-12-11)

> **Hueco:** Falta que la persona responsable confirme qué riesgo acepta.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
