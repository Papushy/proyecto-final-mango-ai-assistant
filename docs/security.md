<!-- setup-compliance sha256=16dde3afc01c477b5335e01dbf0e81bb06e8f7196c3679f518bc0cb256374c9e -->
# Threat model

Fecha: 2026-12-11.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Rutinas de entrenamiento | Base de datos SQLite en el ordenador del usuario | Son los únicos datos personales que se guardan |
| Conversación con el agente | Memoria del servidor y del modelo durante la conversación | Puede contener datos de salud |
| Modelo local y su configuración | Ollama en el ordenador del usuario | De él dependen las respuestas y las funciones que ejecuta |
| Acceso remoto | Tailscale entre el móvil y el ordenador | Es la vía para llegar al servidor desde fuera de casa |
| Fichero .env | Raíz del proyecto, en el ordenador del usuario | Lleva el token del forge |

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11)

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
| T-01 | Inyección de instrucciones | Rutinas y funciones del agente | Implementada en la capa de datos: el servidor valida los datos de cada rutina antes de guardarla y todas las consultas a SQLite usan parámetros, así que el texto de una rutina nunca se ejecuta como SQL. Prevista en el agente: solo puede ejecutar funciones sobre rutinas, con validación de los parámetros, y no tiene acceso a ficheros ni a la red |
| T-02 | Fuga de datos por las respuestas | Conversación y rutinas | Implementada en el servidor: no escribe ningún registro, así que tampoco el texto de la conversación. Prevista en el agente: solo consulta rutinas guardadas y no memoriza datos de salud |
| T-03 | Envenenamiento de datos | Rutinas | Implementada en la capa de datos: cada cambio pasa por el servicio de rutinas, que rechaza días, nombres, series, repeticiones y pesos no válidos antes de guardarlos. Prevista: solo el usuario edita las rutinas, a través de la API y del agente |
| T-04 | Acceso no autorizado al servidor desde internet | Acceso remoto y rutinas | Prevista: el servidor solo escucha en la interfaz de Tailscale y no se expone a internet |
| T-05 | Robo o pérdida del móvil | Rutinas y conversación | Sin mitigación decidida |
| T-06 | Pérdida de las rutinas | Rutinas | Sin mitigación decidida |

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); `server/mango/servicios/rutinas.py` y `server/mango/infraestructura/repositorio_rutinas_sqlite.py`

> **Hueco:** T-05 y T-06 no tienen mitigación. T-04, y la parte del agente de T-01, T-02 y T-03, siguen previstas: aún no existen la API, el agente ni la app.

## Riesgo residual

El diseño deja sin mitigar el robo del móvil y la pérdida de datos. Mientras no existan, la persona responsable del proyecto es quien acepta ese riesgo.

Fuente: entrevista (2026-12-11)

> **Hueco:** Falta que la persona responsable confirme qué riesgo acepta.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
