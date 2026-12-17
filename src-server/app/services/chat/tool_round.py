"""Las llamadas del modelo: corrección, revisión uno a uno y ejecución."""

from collections.abc import Sequence
from datetime import date

from app.domain.joint_safety import PROFESSIONAL_NOTICE
from app.domain.model.training_reader import TrainingReader
from app.domain.model.training_writer import TrainingWriter
from app.services.chat.notices import just_declared, with_guidance
from app.services.chat_tools.execution import call_tool
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ToolResult
from app.services.routine_changes.apply import rejected_write_result
from app.services.routine_changes.corrections import keep_added, limit_loads
from app.services.routine_changes.tool_names import WRITE_TOOLS
from app.services.routine_review.steps import open_review


def correct_calls(
    training_reader: TrainingReader,
    calls: tuple[ToolCall, ...],
    message: str,
    today: date,
    loads: frozenset[str],
) -> tuple[ToolCall, ...]:
    """Quita de las escrituras lo que el usuario no pidió."""
    if not any(call.name in WRITE_TOOLS for call in calls):
        return calls
    routines = training_reader.get_routines()
    return tuple(
        limit_loads(routines, call, loads)
        for call in keep_added(routines, calls, message, today)
    )


def open_requested_review(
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
    content = with_guidance(opened.content, messages, False)
    if joints and just_declared(messages):
        content = f"{PROFESSIONAL_NOTICE}\n\n{content}"
    return ChatMessage("assistant", content, flow=opened.flow)


def run_calls(
    training_reader: TrainingReader,
    training_writer: TrainingWriter,
    calls: Sequence[ToolCall],
    today: date,
    confirmation: str | None,
    joints: Sequence[str],
    suggest_weight: bool,
) -> list[ToolResult]:
    """Ejecuta las llamadas; de las de escritura, solo la primera."""
    results: list[ToolResult] = []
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
                suggest_weight,
            )
        )
    return results
