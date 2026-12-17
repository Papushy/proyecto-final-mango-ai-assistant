# Uso

Cómo se comporta el asistente en el día a día y qué contrato cumple `POST /chat`. La puesta en marcha está en el [README](../README.md); el REST de `/routines` y los flujos del chat por dentro, en [ARCHITECTURE.md](ARCHITECTURE.md).

## App móvil

La app abre en la rutina de hoy como una tabla (ejercicio, series, repeticiones y kg) que se edita a mano; cada fila se guarda al salir de ella. El botón + añade una fila vacía, la papelera elimina un ejercicio y «Duplicar rutina» copia la rutina. El selector de día permite ver las demás.

En el menú, **Opciones** guarda la URL base del servidor (por defecto `http://127.0.0.1:8000`) y **Mi nivel** el ajuste «Soy principiante». Las métricas de uso se activan en «Más información», con «Enviar métricas de uso».

## Conversar con el asistente

El servidor no guarda la conversación: cada petición lleva el historial completo. Las respuestas son breves; para más detalle, pídeselo.

- **Consultas.** El modelo consulta la rutina guardada de un día o de `hoy` (la fecha del ordenador del servidor) y el catálogo de ejercicios, filtrando por grupo muscular, material, nivel y articulaciones a evitar. Días y filtros se aceptan con mayúsculas y tildes.
- **Recomendar una rutina.** Antes de proponer ejercicios, el modelo recoge lo que falte de objetivo, material, nivel y al menos un grupo muscular. Si el historial ya lo trae, no repite la entrevista.
- **Series, repeticiones y peso.** El modelo no los propone salvo que los pidas o tengas activado «Soy principiante»; el servidor quita las cifras no pedidas. Todo peso es orientativo. Con ese ajuste, si pides en el formulario una rutina de otro nivel, la app pregunta si quieres desactivarlo.
- **Cansancio.** Si dices que hoy estás cansado o mal, el modelo puede proponer en el chat una versión más suave de la rutina de hoy, sin cambiar la guardada.
- **Dolor o lesión.** El modelo te pide parar el ejercicio que duele y consultar a un profesional, y evita esa articulación al buscar en el catálogo. Si la consulta evita alguna articulación, el servidor añade un aviso fijo. Los consejos son orientativos y el modelo no siempre cumple estas instrucciones.
- **Eliminar una rutina.** La app abre un popup con el día y los músculos que trabaja, con «Sí» y «No»; sin día, antes eliges uno de los que tienen rutina.

Las preferencias y lo que cuentes sobre cómo te sientes solo orientan esa conversación: no se guardan en la base.

### Cambios con confirmación

El modelo puede guardar, editar y eliminar rutinas y ejercicios, pero nada se escribe a la primera:

1. El servidor valida el cambio y lo añade completo al final de la respuesta, con la petición de confirmarlo.
2. El cambio se guarda solo si tu siguiente mensaje confirma esa misma propuesta y el modelo repite la misma llamada. Si los argumentos cambian, el cambio se vuelve a proponer.
3. Al guardar, la respuesta dice qué se ha guardado; si confirmas y no se guarda nada, también lo dice.

Un mensaje confirma si responde a una propuesta y empieza por sí, vale, ok, confirmo, adelante, de acuerdo, hazlo, dale, guárdalo/a, bórralo/a o elimínalo/a. Un mensaje con «no» o con `?`/`¿` no confirma. Si el día ya tiene rutina o un nombre es ambiguo, el modelo pregunta qué hacer. Se procesa como mucho un cambio por mensaje, y cada cambio se guarda entero o no se guarda.

## `POST /chat`

- **Petición:** `{"telemetry_consent": false, "messages": [{"role": "user", "content": "..."}]}`. `telemetry_consent` es opcional y por defecto `false`. `role` es `user` o `assistant`, `content` no puede estar en blanco, y el último mensaje es del usuario.
- **200:** `{"message": {"role": "assistant", "content": "..."}}`, con `flow` cuando hay un flujo abierto.

| Código | Causa |
| --- | --- |
| 422 `message_too_long` | Un mensaje del usuario pasa de 2000 caracteres. |
| 422 `conversation_limit` | La conversación pasa de 50 mensajes; empieza una nueva. |
| 422 sin `code` | La petición no tiene la forma de arriba. `detail` lista los errores sin repetir el texto. |
| 429 | Más de 10 peticiones por minuto a `/chat` y `/chat/recommendation`. Los botones de `/chat/changes` no cuentan. |
| 503 | Ollama no está en marcha, corta la conexión, no tiene el modelo o el modelo no admite funciones. `detail` dice cuál. |
| 504 | Una llamada al modelo pasa de 180 segundos. |
| 500 | Otro fallo de Ollama, respuesta vacía del modelo o error de la base. El cuerpo no lleva detalles; la causa queda en el registro del servidor, sin texto de la conversación. |

Cada respuesta del modelo tiene como máximo 1024 tokens. El servidor pide a Ollama una ventana de 16384 tokens: una conversación más larga no llega entera al modelo, aunque `/chat` responda 200. El modelo se mantiene cargado 30 minutos tras cada respuesta; `ollama stop <modelo>` libera la memoria antes.

## Métricas de uso

Si el servidor arranca con `MANGO_POSTHOG_KEY` y la petición lleva `telemetry_consent: true`, envía a PostHog (UE) el resultado (completada, fallida o cancelada), la acción, el código de error y la duración de `/chat`, `/chat/recommendation` y `/chat/changes`. No envía texto de la conversación, rutinas ni identificadores. Detalle en [dpia.md](dpia.md).
