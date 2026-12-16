from collections.abc import Sequence
from datetime import date

from app.services.chat_tools import build_tools, call_tool, weekday_for
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.model_reply import ToolResult
from app.services.model.chat_model import ChatModel
from app.services.model.pending_changes import PendingChanges
from app.services.model.training_reader import TrainingReader
from app.services.model.training_writer import TrainingWriter
from app.services.routine_changes import (
    WRITE_TOOLS,
    collapse_spaces,
    confirmation_for,
    handle_change,
    is_plain_confirmation,
    proposal_text,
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
    "como articulación a evitar al consultar el catálogo. "
    "Antes de recomendar o crear una rutina completa con ejercicios del "
    "catálogo, comprueba en el historial si el usuario ya dio su objetivo de "
    "entrenamiento, el material disponible, su nivel y al menos un grupo "
    "muscular de interés. Si falta alguno, haz una entrevista breve y "
    "pregunta solo lo que falte; hasta entonces no propongas una rutina "
    "cerrada con ejercicios del catálogo ni llames a funciones de escritura. "
    "Cuando tengas esas preferencias, consulta el catálogo con filtros "
    "acordes y propone solo ejercicios que devuelva, con series, repeticiones "
    "y peso cuando toque. "
    "Si el usuario dice que hoy se siente cansado, agotado o mal en general, "
    "sin pedir diagnóstico, consulta su rutina de hoy si hace falta y propón "
    "en el chat una versión más suave para hoy, con menos series, "
    "repeticiones, peso o sustituciones del catálogo; esa adaptación no "
    "modifica la rutina guardada ni llama a funciones de escritura. Si pide "
    "que el cambio quede fijo en la rutina semanal, usa las funciones de "
    "escritura con el mismo flujo de propuesta y confirmación del servidor. "
    "Si no hay rutina guardada para hoy y pide adaptar por cansancio, dilo y "
    "ofrece ayuda acorde sin inventar una rutina guardada. Las sensaciones o "
    "el estado físico del día solo orientan la respuesta en esta conversación; "
    "no los pongas en argumentos de escritura ni en nombres guardados."
)
PROFESSIONAL_NOTICE = (
    "Aviso: antes de entrenar con molestias en una articulación, consulta a un "
    "profesional."
)
APPLIED_PREFIX = "Cambio guardado:"
NOTHING_SAVED = "No se ha guardado nada."
ASK_AGAIN = f"{NOTHING_SAVED} Vuelve a pedirme el cambio y te lo propondré."
MAX_TOOL_CALLS = 4


def reply_to_chat(
    chat_model: ChatModel,
    training_reader: TrainingReader,
    training_writer: TrainingWriter,
    messages: Sequence[ChatMessage],
    today: date,
    pending_changes: PendingChanges,
) -> ChatMessage:
    confirmation = confirmation_for(messages)
    plain = confirmation is not None and is_plain_confirmation(
        messages[-1].content
    )
    # Un «sí» sin más aplica el cambio recordado sin depender del modelo. Si
    # no se puede aplicar tal como se propuso, la conversación sigue con él.
    if plain:
        call = pending_changes.take(confirmation)
        if call is not None:
            result = handle_change(
                training_reader, training_writer, call, today, confirmation
            )
            if result.applied_change:
                return ChatMessage(
                    "assistant",
                    f"{APPLIED_PREFIX}\n{result.applied_change}",
                )
    tools = build_tools(training_reader.get_catalog_filters())
    system_prompt = f"{SYSTEM_PROMPT} Hoy es {weekday_for(today)}."
    conversation = [ChatMessage("system", system_prompt), *messages]
    first = chat_model.chat(conversation, tools)
    if not first.tool_calls:
        # Sin llamada de escritura no hay nada guardado: el texto del modelo
        # podría afirmar lo contrario.
        content = ASK_AGAIN if plain else first.content
        return ChatMessage(
            "assistant", _add_notices(content, [], confirmation)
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
    for call, result in zip(calls, results):
        if result.proposed_change:
            pending_changes.remember(
                proposal_text(result.proposed_change), call
            )
    if plain and not write_processed:
        content = ASK_AGAIN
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
        notices.append(proposal_text(proposed))
    if applied:
        notices.append(f"{APPLIED_PREFIX}\n{applied}")
    elif confirmation is not None:
        notices.append(NOTHING_SAVED)
    for notice in notices:
        if collapse_spaces(notice) not in collapse_spaces(content):
            content = f"{content}\n\n{notice}"
    return content
