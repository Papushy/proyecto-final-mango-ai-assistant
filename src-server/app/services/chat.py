import re
from collections.abc import Sequence
from datetime import date

from app.domain.data_model.training import CatalogExerciseSummary
from app.domain.joint_safety import (
    PROFESSIONAL_NOTICE,
    STOP_TRAINING_NOTICE,
    allowed_list,
    joints_in_message,
    joints_to_avoid,
    pain_again,
    proposes_exercises,
    unsafe_proposal,
)
from app.domain.load_policy import GUIDANCE_NOTE, dictated_weight
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.domain.wording import collapse_spaces, normalize_text
from app.services.chat_flows import ask_deletion, detect_flow, flow_prompt
from app.services.chat_tools import (
    GET_ROUTINE_FOR_DAY,
    build_tools,
    call_tool,
    weekday_for,
)
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolResult
from app.services.exercise_alternatives import alternatives_context
from app.services.model.chat_model import ChatModel
from app.services.model.pending_changes import PendingChanges
from app.services.routine_changes import (
    APPLIED_PREFIX,
    DELETE_EXERCISE,
    DELETE_ROUTINE,
    WRITE_TOOLS,
    allowed_fields,
    confirmation_for,
    handle_change,
    is_plain_confirmation,
    keep_added,
    limit_loads,
    proposal_text,
    recent_requests,
    rejected_write_result,
)
from app.services.routine_review import (
    ADAPT_CHAT_PROMPT,
    REVIEW_INTENTS,
    open_review,
    request_changes,
)

SYSTEM_PROMPT = (
    "Eres Mango AI Assistant, un asistente de entrenamiento. "
    "Responde de forma breve y directa: solo lo esencial de lo que se te "
    "pregunta, sin introducciones, repeticiones ni resúmenes finales. "
    "Da más detalle solo cuando el usuario lo pida. La brevedad no quita "
    "datos: si pide un plan concreto, incluye todo lo que pide. "
    "No propongas series, repeticiones ni peso, ni en tus respuestas ni en "
    "las rutinas que crees, cambies o recomiendes, salvo que el usuario los "
    "pida expresamente: deja esos datos vacíos. Todo peso que propongas es "
    "orientativo y lo dices. Los valores que el usuario escribe o dicta se "
    "guardan tal cual, y los de sus rutinas guardadas se dicen cuando las "
    "consulta. "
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
    "acordes y propone solo ejercicios que devuelva. "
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
    "no los pongas en argumentos de escritura ni en nombres guardados. "
    "Si el usuario pide cambiar o sustituir un ejercicio concreto, o una "
    "alternativa a él, recomienda solo lo que digan sobre ese ejercicio estas "
    "instrucciones. Si no dicen nada de él, responde que no sabes qué "
    "ejercicio es y que por eso no puedes recomendarle una alternativa, y "
    "pídele que lo nombre de otra forma."
)
CORRECTION = (
    "Corrige tu respuesta anterior: propone ejercicios que no puedes. Usa solo "
    "ejercicios de la lista de admitidos, con su nombre exacto, y no nombres "
    "ningún otro. Si un grupo muscular pedido no tiene ejercicios admitidos, "
    "dilo."
)
# La opción puede cargar la articulación que duele: no se dice lo contrario.
SWAP_FALLBACK = (
    "Solo puedo proponerte esto para ese cambio. Si carga la zona que te duele, "
    "baja considerablemente el peso y para si notas dolor."
)
FALLBACK = (
    "Solo puedo proponerte estos ejercicios del catálogo, que no cargan las "
    "articulaciones que quieres evitar. Dime cuáles quieres en tu rutina."
)
# Con solo estas llamadas la respuesta habla de lo guardado, no propone.
READ_OR_DELETE = (GET_ROUTINE_FOR_DAY, DELETE_ROUTINE, DELETE_EXERCISE)
BEGINNER_PROMPT = (
    "El usuario es principiante: puedes proponer series, repeticiones y peso "
    "aunque no los pida, usa el peso de principiante y dices que es "
    "orientativo."
)
_KILOS = re.compile(r"\d\s*(kg|kilo)", re.IGNORECASE)
# Sobre el texto normalizado (ver normalize_text).
_ASKS_SWAP = re.compile(
    r"\b(recomiend\w*|alternativas?|en vez de|en lugar de|con que)\b"
)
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
    detect_intent: bool = False,
    flow: ChatFlow | None = None,
    beginner: bool = False,
) -> ChatMessage:
    loads = allowed_fields(messages, beginner)
    confirmation = confirmation_for(messages)
    plain = confirmation is not None and is_plain_confirmation(
        messages[-1].content
    )
    joints = joints_to_avoid(messages)
    # Con el dolor repetido la respuesta es fija: el modelo seguía proponiendo
    # ejercicios, a veces con nombres que el control no reconoce.
    if pain_again(messages):
        return ChatMessage("assistant", STOP_TRAINING_NOTICE)
    # Eliminar una rutina se decide con botones: el modelo no interviene.
    if flow is not None and flow.intent == "delete" and flow.day:
        return _with_notice(
            ask_deletion(training_reader, flow.day), joints, messages
        )
    # Un «sí» sin más aplica el cambio recordado sin depender del modelo. Si
    # no se puede aplicar tal como se propuso, la conversación sigue con él.
    if plain:
        call = pending_changes.take(confirmation)
        if call is not None:
            result = handle_change(
                training_reader,
                training_writer,
                call,
                today,
                confirmation,
                joints,
            )
            if result.applied_change:
                return ChatMessage(
                    "assistant",
                    f"{APPLIED_PREFIX}\n{result.applied_change}",
                )
    context = None
    if confirmation is None:
        context = alternatives_context(
            training_reader, messages[-1].content, joints
        )
    said = normalize_text(messages[-1].content)
    # Pedir el cambio de un ejercicio no es actuar sobre una rutina, y el
    # modelo local a veces abría un flujo en vez de contestar.
    asks_swap = (
        context is not None
        and "rutina" not in said
        and _ASKS_SWAP.search(said) is not None
    )
    # Una respuesta a una propuesta sigue con ella, no abre un flujo.
    if detect_intent and confirmation is None and not asks_swap:
        opened = detect_flow(chat_model, training_reader, messages, today)
        if opened is not None:
            return _with_notice(opened, joints, messages)
    tools = build_tools(training_reader.get_catalog_filters())
    system_prompt = f"{SYSTEM_PROMPT} Hoy es {weekday_for(today)}."
    if beginner:
        system_prompt += f" {BEGINNER_PROMPT}"
    catalog: list[CatalogExerciseSummary] = []
    allowed: list[CatalogExerciseSummary] = []
    # Los ejercicios que nombra el usuario se pueden citar sin proponerlos.
    mentioned: list[CatalogExerciseSummary] = []
    if context is not None:
        system_prompt += f" {context.prompt}"
        mentioned = [context.exercise]
    # Al cambiar un ejercicio, el modelo solo ve los del mismo músculo: con la
    # lista entera proponía otros. Para montar una rutina la necesita entera.
    swapping = (
        context is not None
        and flow is None
        and "rutina" not in said
    )
    if joints:
        catalog = _catalog(training_reader, ())
        if swapping:
            allowed = list(context.options)
        else:
            allowed = _catalog(training_reader, joints)
        system_prompt += (
            f" El usuario evita estas articulaciones: {', '.join(joints)}. "
            "Únicos ejercicios admitidos para proponer o guardar:\n"
            f"{allowed_list(allowed)}"
        )
    reviewing = (
        flow is not None
        and flow.intent in REVIEW_INTENTS
        and confirmation is None
    )
    if flow is not None:
        system_prompt += f" {flow_prompt(flow)}"
    if reviewing and flow.intent == "adapt":
        system_prompt += f" {ADAPT_CHAT_PROMPT}"
    if reviewing:
        opened = _open_review(
            training_reader,
            request_changes(chat_model, training_reader, messages, flow, tools),
            today,
            flow,
            messages,
            joints,
            loads,
        )
        if opened is not None:
            return opened
    conversation = [ChatMessage("system", system_prompt), *messages]
    first = chat_model.chat(conversation, tools)
    calls = first.tool_calls[:MAX_TOOL_CALLS]
    if any(call.name in WRITE_TOOLS for call in calls):
        routines = training_reader.get_routines()
        calls = tuple(
            limit_loads(routines, call, loads)
            for call in keep_added(routines, calls, messages[-1].content, today)
        )
    results: list[ToolResult] = []
    content = first.content
    if reviewing:
        opened = _open_review(
            training_reader, calls, today, flow, messages, joints, loads
        )
        if opened is not None:
            return opened
    if calls:
        write_processed = False
        for call in calls:
            if call.name in WRITE_TOOLS and write_processed:
                results.append(rejected_write_result())
                continue
            write_processed = write_processed or call.name in WRITE_TOOLS
            results.append(
                call_tool(
                    training_reader,
                    training_writer,
                    call,
                    today,
                    confirmation,
                    joints,
                    "weight_kg" in loads,
                )
            )
        conversation += [
            ChatMessage("assistant", first.content, tool_calls=calls),
            *(
                ChatMessage("tool", result.content, tool_name=call.name)
                for call, result in zip(calls, results)
            ),
        ]
        content = chat_model.chat(conversation).content
        # El adaptador admite texto vacío si la respuesta trae llamadas; aquí
        # ya no se ejecutan, así que no queda respuesta.
        if not content.strip():
            raise RuntimeError("El modelo devolvió una respuesta sin contenido")
        for call, result in zip(calls, results):
            if result.proposed_change:
                pending_changes.remember(
                    proposal_text(result.proposed_change), call
                )
    # Sin llamada de escritura no hay nada guardado: el texto del modelo podría
    # afirmar lo contrario.
    if plain and not any(call.name in WRITE_TOOLS for call in calls):
        content = ASK_AGAIN

    only_saved = bool(calls) and all(c.name in READ_OR_DELETE for c in calls)
    checked = [e for e in catalog if e not in mentioned]
    if joints and not only_saved and unsafe_proposal(content, allowed, checked):
        content = chat_model.chat(
            [
                *conversation,
                ChatMessage("assistant", content),
                ChatMessage("user", CORRECTION),
            ]
        ).content
        # Último recurso si el modelo insiste en proponer lo que no puede.
        if not content.strip() or unsafe_proposal(content, allowed, checked):
            fallback = SWAP_FALLBACK if swapping else FALLBACK
            content = f"{fallback}\n{allowed_list(allowed)}"

    # El modelo puede copiar el aviso de una respuesta anterior del historial.
    avoided = any(result.avoids_joints for result in results)
    if joints and (
        avoided
        or _just_declared(messages)
        or proposes_exercises(content, catalog)
    ):
        content = content.replace(PROFESSIONAL_NOTICE, "").strip()
        content = f"{PROFESSIONAL_NOTICE}\n\n{content}"
    elif avoided and PROFESSIONAL_NOTICE not in content:
        content = f"{content}\n\n{PROFESSIONAL_NOTICE}"
    # Un peso que no dictó el usuario ni está guardado es una propuesta.
    reads = any(call.name == GET_ROUTINE_FOR_DAY for call in calls)
    content = _with_guidance(content, messages, reads)
    # El flujo sigue por escrito hasta que se guarda un cambio.
    applied = any(result.applied_change for result in results)
    return ChatMessage(
        "assistant",
        _add_notices(content, results, confirmation),
        flow=None if flow is None or applied else ChatFlow(flow.intent, "text", flow.day),
    )


def _open_review(
    training_reader: TrainingReader,
    calls: Sequence[ToolCall],
    today: date,
    flow: ChatFlow,
    messages: Sequence[ChatMessage],
    joints: Sequence[str],
    loads: frozenset[str],
) -> ChatMessage | None:
    writes = [call for call in calls if call.name in WRITE_TOOLS]
    if writes:
        routines = training_reader.get_routines()
        writes = [
            limit_loads(routines, call, loads, lighter=flow.intent == "adapt")
            for call in keep_added(
                routines, writes, messages[-1].content, today
            )
        ]
    if not writes and not (joints and flow.intent == "adapt"):
        return None
    opened = open_review(training_reader, writes, today, flow, joints)
    if opened is None:
        return None
    content = _with_guidance(opened.content, messages, False)
    if joints and _just_declared(messages):
        content = f"{PROFESSIONAL_NOTICE}\n\n{content}"
    return ChatMessage("assistant", content, flow=opened.flow)


def _with_guidance(
    content: str, messages: Sequence[ChatMessage], reads_saved: bool
) -> str:
    if (
        reads_saved
        or not _KILOS.search(content)
        or "orientativ" in content.lower()
        or dictated_weight(recent_requests(messages))
    ):
        return content
    return f"{content}\n\n{GUIDANCE_NOTE}"


def _with_notice(
    reply: ChatMessage,
    joints: Sequence[str],
    messages: Sequence[ChatMessage],
) -> ChatMessage:
    """Antepone el aviso si el último mensaje menciona una molestia."""
    if not (joints and _just_declared(messages)):
        return reply
    return ChatMessage(
        "assistant",
        f"{PROFESSIONAL_NOTICE}\n\n{reply.content}",
        flow=reply.flow,
    )


def _catalog(
    training_reader: TrainingReader, excluded_joints: Sequence[str]
) -> list[CatalogExerciseSummary]:
    return training_reader.get_catalog_exercises(
        muscle_group=None,
        equipment=None,
        level=None,
        excluded_joints=excluded_joints,
    )


def _just_declared(messages: Sequence[ChatMessage]) -> bool:
    if not messages or messages[-1].role != "user":
        return False
    previous = messages[-2].content if len(messages) > 1 else ""
    return bool(joints_in_message(messages[-1].content, previous))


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
