<!-- setup-compliance sha256=aa871dc6cbb5afea5f11d652cf3bb20e12df44025295a60eeb570dc23f1b59cd -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-11.

## Sistema evaluado

- **Descripción:** Asistente de IA móvil que guarda, edita, elimina y consulta rutinas de entrenamiento por conversación y da consejos orientativos sobre lo que el usuario comenta. Usa un modelo de lenguaje local (Ollama) en el ordenador del usuario, con funciones (tool calling) sobre una base de datos SQLite.
- **Rol de la persona responsable:** proveedor y responsable del despliegue a la vez: construye el sistema y lo usa.
- **Modelo:** `qwen3.5:4b` en Ollama, con 4.2B parámetros, cuantización Q4_K_M, licencia Apache 2.0 y capacidad de funciones (*tools*). Es el modelo por defecto; `MANGO_OLLAMA_MODEL` lo cambia por otro, que tiene que admitir funciones.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo» y «Alcance»; entrevista (2026-12-11); src-server/app/application.py; `ollama show qwen3.5:4b`

> **Hueco:** Falta la versión del modelo: `ollama show` solo da la etiqueta `qwen3.5:4b`.

## Categoría propuesta

- **Categoría:** riesgo limitado (etiqueta de la guía; el art. 50 no usa ese nombre).
- **Motivo:** Es un chatbot que interactúa directamente con una persona física, así que le aplican las obligaciones de transparencia del art. 50. No cae en prácticas prohibidas ni en alto riesgo.
- **Artículos y anexos:** art. 50.1; arts. 5 y 6 y anexos I y III descartados en la entrevista.

Propuesta pendiente de confirmación por la persona responsable. Fuente: entrevista (2026-12-11)

## Recorrido de la clasificación

| Paso | Pregunta | Respuesta | Artículo |
| --- | --- | --- | --- |
| 1 | Prácticas prohibidas | No aplica. El agente no manipula, no puntúa personas, no usa biometría ni infiere emociones. | art. 5 |
| 2 | Producto del anexo I | No. No es componente de seguridad de un producto regulado. | art. 6.1, anexo I |
| 3 | Ámbito del anexo III | No. No decide sobre empleo, educación, crédito, seguros ni otros casos del anexo. | art. 6.2, anexo III |
| 4 | Excepciones | No aplica: el paso 3 no dio alto riesgo. | art. 6.3 y 6.4 |
| 5 | Transparencia | Aplica el apartado 1: es un chatbot. La app indicará en la interfaz que es una IA. | art. 50 |

Fuente: entrevista (2026-12-11)

> **Hueco:** El art. 50.2 pide que las salidas de un sistema que genera texto sintético estén marcadas en formato legible por máquina, salvo excepciones. No está decidido si aplica a las respuestas del asistente ni cómo se marcaría. Hay que revisarlo antes de dar la app por terminada.

## Obligaciones asociadas

- Informar a la persona de que interactúa con un sistema de IA, de forma clara y a más tardar en la primera interacción (art. 50.1 y 50.5). La app lo hará con una etiqueta o un mensaje de bienvenida; queda como requisito para la spec.
- Revisar si el marcado legible por máquina de las salidas de texto (art. 50.2) aplica al sistema.
- Alfabetización en IA y códigos de conducta voluntarios, que la guía asocia al riesgo limitado y al mínimo.

Este documento no afirma que el proyecto cumpla estas obligaciones: las lista para que la persona las revise.

Fuente: Reglamento (UE) 2024/1689, arts. 50.1, 50.2 y 50.5

> **Hueco:** La app se usa a título personal, con una demostración al evaluador. Falta decidir si eso limita las obligaciones que aplican. Es una cuestión jurídica que decide la persona responsable.

## Siguiente revisión

Hay que volver a clasificar si el asistente empieza a decidir sobre personas, si lo usan terceros fuera de la demostración, si se publica o se distribuye, o si cambia el modelo por uno con otras capacidades.

Fuente: entrevista (2026-12-11)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
