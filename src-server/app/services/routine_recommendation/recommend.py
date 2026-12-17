"""Rutina recomendada a partir de los datos del formulario.

El servidor decide qué ejercicios se admiten y comprueba lo que elige el
modelo. Las lesiones solo sirven para filtrar: no llegan al modelo ni se
guardan.
"""

from collections.abc import Sequence

from app.domain.data_model.training import RoutineDetail
from app.domain.joint_safety import joints_to_avoid
from app.domain.model.training_reader import TrainingReader
from app.domain.routine_rules import MAX_ROUTINE_EXERCISES
from app.domain.wording import describe_routine
from app.services.data_model.chat_message import ChatMessage
from app.services.data_model.recommendation import (
    Recommendation,
    RecommendationCriteria,
)
from app.services.model.chat_model import ChatModel
from app.services.routine_recommendation.candidates import (
    find_candidates,
    without_previous,
)
from app.services.routine_recommendation.completion import complete
from app.services.routine_recommendation.loads import (
    requested_loads,
    with_loads,
    with_weights,
)
from app.services.routine_recommendation.proposal import ask_model
from app.services.routine_recommendation.texts import (
    NOT_SAVED_PREFIX,
    NO_ALTERNATIVE,
    NO_EXERCISES,
    WEIGHT_NOTE,
    group_label,
    routine_name,
    with_injury_notice,
)

MIN_EXERCISES = 5


def recommend_routine(
    chat_model: ChatModel,
    training_reader: TrainingReader,
    messages: Sequence[ChatMessage],
    criteria: RecommendationCriteria,
) -> Recommendation:
    # A las articulaciones marcadas se suman las ya mencionadas en el chat.
    joints = tuple(
        dict.fromkeys((*criteria.injured_joints, *joints_to_avoid(messages)))
    )
    candidates = find_candidates(training_reader, criteria, joints)
    injured = bool(joints or criteria.injured_muscles)
    if not candidates:
        return Recommendation(with_injury_notice(NO_EXERCISES, injured))
    fresh = without_previous(candidates, criteria.previous)
    groups = tuple(
        group
        for group in criteria.muscle_groups
        if any(e.primary_muscle_group == group for e in fresh)
    )
    target = min(
        max(len(groups), MIN_EXERCISES), len(fresh), MAX_ROUTINE_EXERCISES
    )
    chosen = ask_model(chat_model, criteria, fresh, target)
    exercises = with_loads(
        with_weights(
            complete(chosen, criteria.objective, groups, fresh, target),
            fresh,
            # El ajuste de la app manda sobre el nivel del formulario.
            "principiante" if criteria.beginner else criteria.level,
        ),
        requested_loads(criteria, messages),
    )
    routine = RoutineDetail(criteria.day, routine_name(criteria, groups), exercises)

    content = f"{NOT_SAVED_PREFIX}\n{describe_routine(routine)}"
    if any(e.weight_kg is not None for e in exercises):
        content += f"\n\n{WEIGHT_NOTE}"
    missing = [g for g in criteria.muscle_groups if g not in groups]
    if missing:
        content += (
            "\n\nSin ejercicios admitidos para: "
            f"{', '.join(group_label(g) for g in missing)}."
        )
    if criteria.previous and {e.name for e in exercises} == set(criteria.previous):
        content += f"\n\n{NO_ALTERNATIVE}"
    return Recommendation(with_injury_notice(content, injured), routine)
