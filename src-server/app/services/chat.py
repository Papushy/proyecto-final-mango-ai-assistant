from collections.abc import Sequence
from datetime import date

from app.services.chat_tools import build_tools, call_tool, weekday_for
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ToolResult
from app.services.model.chat_model import ChatModel
from app.services.model.training_reader import TrainingReader
from app.services.model.training_writer import TrainingWriter
from app.services.routine_changes import (
    WRITE_TOOLS,
    confirmation_for,
    normalize_text,
    rejected_write_result,
)

SYSTEM_PROMPT = (
    "Eres Mango AI Assistant, un asistente de entrenamiento. "
    "Responde de forma breve y directa: solo lo esencial de lo que se te "
    "pregunta, sin introducciones, repeticiones ni resúmenes finales. "
    "Da más detalle solo cuando el usuario lo pida. La brevedad no quita "
    "datos: si pide un plan concreto, incluye todo lo que pide, como las "
    "series y repeticiones de cada ejercicio. "
    "Siempre que el usuario mencione dolor o una lesión, aunque pida otra "
    "cosa, como una rutina, empieza la respuesta diciendo que pare el "
    "ejercicio que duele y que consulte a un profesional, sin esperar a ver si "
    "el dolor sigue o empeora. No propongas seguir haciendo ese ejercicio ni "
    "lo incluyas en la rutina o el plan que pida, tampoco con menos carga, sin "
    "peso o con la barra vacía. "
    "Responde siempre en español y solo sobre entrenamiento; si te preguntan "
    "por otra cosa, di que solo puedes ayudar con el entrenamiento. "
    "No des consejos médicos ni diagnósticos. "
    "Puedes consultar las rutinas guardadas y el catálogo de ejercicios con "
    "las funciones que tienes. También puedes guardar, editar y eliminar "
    "rutinas y ejercicios con las funciones de escritura. Una función de "
    "escritura nunca guarda a la primera: el servidor enseña el cambio al "
    "usuario y espera su confirmación; no repitas esa descripción. Cuando el "
    "usuario confirme, vuelve a llamar a la misma función con los mismos "
    "argumentos. No digas que algo se ha guardado, cambiado o eliminado "
    "sin un resultado de guardado. Si el día está ocupado o el nombre es "
    "ambiguo, pregunta al usuario qué hacer. Si recomiendas ejercicios del "
    "catálogo y el usuario los acepta, guárdalos como rutina con la función "
    "de guardar rutina. No escribas dolor, lesiones ni otros datos de salud "
    "en los nombres de rutinas y ejercicios. No inventes ninguna rutina "
    "guardada ni recomiendes ejercicios que no haya devuelto el catálogo. Si "
    "el usuario menciona dolor en una articulación, pasa esa articulación "
    "como articulación a evitar al consultar el catálogo."
)
PROFESSIONAL_NOTICE = (
    "Aviso: antes de entrenar con molestias en una articulación, consulta a un "
    "profesional."
)
PROPOSAL_PREFIX = "Cambio propuesto (todavía no está guardado):"
PROPOSAL_REQUEST = "Responde sí para confirmarlo o no para cancelarlo."
APPLIED_PREFIX = "Cambio guardado:"
NOTHING_SAVED = "No se ha guardado nada."
MAX_TOOL_CALLS = 4


def reply_to_chat(
    chat_model: ChatModel,
    training_reader: TrainingReader,
    training_writer: TrainingWriter,
    messages: Sequence[ChatMessage],
    today: date,
) -> ChatMessage:
    tools = build_tools(training_reader.get_catalog_filters())
    system_prompt = f"{SYSTEM_PROMPT} Hoy es {weekday_for(today)}."
    conversation = [ChatMessage("system", system_prompt), *messages]
    confirmation = confirmation_for(messages)
    first = chat_model.chat(conversation, tools)
    if not first.tool_calls:
        return ChatMessage(
            "assistant", _add_notices(first.content, [], confirmation)
        )

    calls = first.tool_calls[:MAX_TOOL_CALLS]
    results = []
    write_processed = False
    for call in calls:
        if call.name in WRITE_TOOLS and write_processed:
            results.append(rejected_write_result())
            continue
        write_processed = write_processed or call.name in WRITE_TOOLS
        results.append(
            call_tool(
                training_reader, training_writer, call, today, confirmation
            )
        )
    final = chat_model.chat(
        [
            *conversation,
            ChatMessage("assistant", first.content, tool_calls=calls),
            *(
                ChatMessage("tool", result.content, tool_name=call.name)
                for call, result in zip(calls, results)
            ),
        ]
    )
    # El adaptador admite texto vacío si la respuesta trae llamadas; aquí ya
    # no se ejecutan, así que no queda respuesta.
    content = final.content
    if not content.strip():
        raise RuntimeError("El modelo devolvió una respuesta sin contenido")
    # El modelo puede copiar el aviso de una respuesta anterior del historial.
    avoided = any(result.avoids_joints for result in results)
    if avoided and PROFESSIONAL_NOTICE not in content:
        content = f"{content}\n\n{PROFESSIONAL_NOTICE}"
    return ChatMessage("assistant", _add_notices(content, results, confirmation))


def _add_notices(
    content: str, results: Sequence[ToolResult], confirmation: str | None
) -> str:
    # El servidor añade la descripción del cambio; si el modelo ya la copió, no
    # se repite.
    proposed = next((r.proposed_change for r in results if r.proposed_change), None)
    applied = next((r.applied_change for r in results if r.applied_change), None)
    notices = []
    if proposed:
        notices.append(f"{PROPOSAL_PREFIX}\n{proposed}\n{PROPOSAL_REQUEST}")
    if applied:
        notices.append(f"{APPLIED_PREFIX}\n{applied}")
    elif confirmation is not None:
        notices.append(NOTHING_SAVED)
    for notice in notices:
        if normalize_text(notice) not in normalize_text(content):
            content = f"{content}\n\n{notice}"
    return content
