"""Instrucciones del modelo y catálogo con el que se comprueba su respuesta."""

import re
from collections.abc import Sequence
from datetime import date

from app.domain.data_model.training import CatalogExerciseSummary
from app.domain.joint_safety import allowed_list
from app.domain.model.training_reader import TrainingReader
from app.domain.wording import normalize_text
from app.services.chat.prompts import BEGINNER_PROMPT, SYSTEM_PROMPT
from app.services.chat_flows import flow_prompt
from app.services.chat_tools.execution import weekday_for
from app.services.data_model.chat_flow import ChatFlow
from app.services.data_model.chat_instructions import ChatInstructions
from app.services.exercise_alternatives import AlternativesContext
from app.services.routine_review.extraction import ADAPT_CHAT_PROMPT

# Sobre el texto normalizado (ver normalize_text).
_ASKS_SWAP = re.compile(
    r"\b(recomiend\w*|alternativas?|en vez de|en lugar de|con que|sustitu\w*"
    r"|por otr[oa]s?|otr[oa]s? ejercicios?)\b"
)


def asks_for_swap(context: AlternativesContext | None, message: str) -> bool:
    """Indica si se pide cambiar un ejercicio, sin hablar de una rutina."""
    # Pedir el cambio de un ejercicio no es actuar sobre una rutina, y el
    # modelo local a veces abría un flujo en vez de contestar.
    said = normalize_text(message)
    return (
        context is not None
        and "rutina" not in said
        and _ASKS_SWAP.search(said) is not None
    )


def build_instructions(
    training_reader: TrainingReader,
    today: date,
    message: str,
    context: AlternativesContext | None,
    joints: Sequence[str],
    flow: ChatFlow | None,
    beginner: bool,
    reviewing: bool,
) -> ChatInstructions:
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
        and "rutina" not in normalize_text(message)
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
    if flow is not None:
        system_prompt += f" {flow_prompt(flow)}"
    if reviewing and flow.intent == "adapt":
        system_prompt += f" {ADAPT_CHAT_PROMPT}"
    return ChatInstructions(
        system_prompt, catalog, allowed, mentioned, swapping, tuple(joints)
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
