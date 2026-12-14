from collections.abc import Sequence
from datetime import date

from app.services.chat_tools import build_tools, call_tool, weekday_for
from app.services.data_model.chat_message import ChatMessage
from app.services.model.chat_model import ChatModel
from app.services.model.training_reader import TrainingReader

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
    "las funciones que tienes. No puedes crear, editar ni eliminar rutinas; "
    "si te lo piden, avisa de ello. No inventes ninguna rutina guardada ni "
    "recomiendes ejercicios que no haya devuelto el catálogo. Si el usuario "
    "menciona dolor en una articulación, pasa esa articulación como "
    "articulación a evitar al consultar el catálogo."
)
PROFESSIONAL_NOTICE = (
    "Aviso: antes de entrenar con molestias en una articulación, consulta a un "
    "profesional."
)
MAX_TOOL_CALLS = 4


def reply_to_chat(
    chat_model: ChatModel,
    training_reader: TrainingReader,
    messages: Sequence[ChatMessage],
    today: date,
) -> ChatMessage:
    tools = build_tools(training_reader.get_catalog_filters())
    system_prompt = f"{SYSTEM_PROMPT} Hoy es {weekday_for(today)}."
    conversation = [ChatMessage("system", system_prompt), *messages]
    first = chat_model.chat(conversation, tools)
    if not first.tool_calls:
        return ChatMessage("assistant", first.content)

    calls = first.tool_calls[:MAX_TOOL_CALLS]
    results = [call_tool(training_reader, call, today) for call in calls]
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
    return ChatMessage("assistant", content)
