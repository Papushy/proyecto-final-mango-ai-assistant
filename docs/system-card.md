<!-- setup-compliance sha256=65a9957166c90373f8b645cf703b03866632f8652218ebf838225b356e035f40 -->
# System card

Fecha: 2026-12-11.

## Descripción del sistema

Asistente de IA móvil para gestionar rutinas de entrenamiento por conversación. Tiene tres componentes: una app móvil Tauri 2 con un frontend sencillo, un servidor local en Python con FastAPI y SQLite, y un agente de IA que corre en Ollama en el ordenador del usuario. El móvil se conecta al ordenador por Tailscale, también fuera de casa. El agente crea, edita, elimina y consulta rutinas mediante funciones.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo» y «Alcance»; entrevista (2026-12-11)

> **Hueco:** Solo existe la base de datos de rutinas del servidor. La app, la API con FastAPI y el agente aún no tienen código, así que están descritos como diseño.

## Uso previsto y fuera de uso

- **Uso previsto:** gestionar las rutinas propias, que el asistente las recuerde y que dé consejos orientativos sobre lo que el usuario cuenta.
- **Usuarios:** una sola persona, el propio usuario, con una demostración al evaluador del proyecto.
- **Fuera de uso:** consejo médico o diagnóstico, uso por varias personas, despliegue en la nube y decisiones sobre personas.

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11)

## Modelos y datos

El sistema usa un modelo de lenguaje de terceros ejecutado en local con Ollama. No hay modelo ni datos de entrenamiento propios, así que no hay model card ni data card. Los datos del sistema son las rutinas del usuario en SQLite.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; entrevista (2026-12-11)

> **Hueco:** El modelo no está elegido. Hay que anotar su nombre, versión, proveedor y licencia.

## Evaluación

Las funciones que el agente puede ejecutar sobre las rutinas llevan tests. El agente solo consulta rutinas guardadas y no memoriza lo que el usuario cuenta de su cuerpo.

Fuente: docs/CONSTITUTION.md, sección «Principios»

> **Hueco:** No hay métricas ni pruebas de calidad de los consejos. El registro local de trazas no está activo (la fuente es .env.example, que solo trae variables comentadas).

## Limitaciones y riesgos

- Un modelo local puede equivocarse. Sus consejos son orientativos y no sustituyen a un profesional.
- Las respuestas dependen del modelo que se elija y de lo que el equipo pueda ejecutar.
- El asistente no toma decisiones sobre personas.

Consulta la clasificación en [ai-act.md](ai-act.md), la evaluación de impacto en [dpia.md](dpia.md) y el análisis de amenazas en [security.md](security.md).

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11)

> **Hueco:** Faltan por documentar los errores conocidos del modelo elegido.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
