<!-- setup-compliance sha256=16dde3afc01c477b5335e01dbf0e81bb06e8f7196c3679f518bc0cb256374c9e -->
# Threat model

Fecha: 2026-12-11.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Rutinas de entrenamiento | Base de datos SQLite en el ordenador del usuario, en `src-server/app/database/create_database/data/mango.db`, fuera del repositorio | Son los únicos datos personales que se guardan |
| Conversación con el agente | Memoria del servidor y del modelo durante la conversación; Ollama puede conservar el contexto en memoria hasta 30 minutos después de la última respuesta | Puede contener datos de salud |
| Modelo local y su configuración | Ollama en el ordenador del usuario | De él dependen las respuestas y las funciones que ejecuta |
| Acceso remoto | Tailscale entre el móvil y el ordenador | Es la vía para llegar al servidor desde fuera de casa |
| Fichero .env | Raíz del proyecto, en el ordenador del usuario | Lleva el token del forge |

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11); src-server/app/database/create_database/initialize.py y .gitignore; el plazo de 30 minutos en memoria, src-server/app/llm/ollama_chat.py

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
| T-01 | Inyección de instrucciones | Rutinas y funciones del agente | Prevista: el agente solo puede ejecutar funciones sobre rutinas, con validación de los parámetros, y no tiene acceso a ficheros ni a la red |
| T-02 | Fuga de datos por las respuestas | Conversación y rutinas | Parcial: el servidor no guarda la conversación, y ni sus registros ni sus respuestas de error llevan el texto de los mensajes. Prevista: el agente solo consulta rutinas guardadas y no memoriza datos de salud |
| T-03 | Envenenamiento de datos | Rutinas | Prevista: solo el usuario edita las rutinas, y los cambios pasan por las funciones validadas del servidor |
| T-04 | Acceso no autorizado al servidor desde internet | Acceso remoto y rutinas | Hoy el servidor solo escucha en el propio ordenador (`127.0.0.1`). Prevista: con la conexión remota, el servidor solo escucha en la interfaz de Tailscale y no se expone a internet |
| T-05 | Robo o pérdida del móvil | Rutinas y conversación | Sin mitigación decidida |
| T-06 | Pérdida de las rutinas | Rutinas | Sin mitigación decidida |

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); src-server/app/api/chat.py y src-server/main.py

> **Hueco:** T-05 y T-06 no tienen mitigación. T-02 está implementada solo en la parte del servidor, y T-01, T-03 y T-04 siguen sin implementar: del sistema existen la base de datos y `POST /chat` del servidor, y el agente, la app y la conexión remota aún no existen.

## Riesgo residual

El diseño deja sin mitigar el robo del móvil y la pérdida de datos. Mientras no existan, la persona responsable del proyecto es quien acepta ese riesgo.

Fuente: entrevista (2026-12-11)

> **Hueco:** Falta que la persona responsable confirme qué riesgo acepta.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
