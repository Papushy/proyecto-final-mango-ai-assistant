from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.api.model.routines import MAX_ROUTINE_EXERCISES, RoutineOut


class MessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, pattern=r"\S")


Intent = Literal["recommend", "modify", "delete", "adapt"]
Weekday = Literal[
    "lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"
]


Objective = Literal["fuerza", "hipertrofia", "resistencia", "forma_general"]
Level = Literal["principiante", "intermedio", "avanzado"]
Equipment = Literal[
    "peso_corporal",
    "mancuernas",
    "barra",
    "kettlebell",
    "maquina",
    "polea",
    "banda_elastica",
]
MuscleGroup = Literal[
    "pecho",
    "espalda",
    "hombros",
    "biceps",
    "triceps",
    "antebrazos",
    "abdomen",
    "lumbar",
    "gluteos",
    "cuadriceps",
    "isquiotibiales",
    "aductores",
    "gemelos",
]
Joint = Literal[
    "hombro", "codo", "muneca", "columna", "cadera", "rodilla", "tobillo"
]


class FlowIn(BaseModel):
    intent: Intent
    day: Weekday | None = None


class ChangeItem(BaseModel):
    tool: Literal[
        "edit_exercise", "delete_exercise", "save_exercise", "edit_routine"
    ]
    arguments: dict[str, Any]


class FlowOut(BaseModel):
    intent: Intent
    step: Literal["confirm", "form", "text", "popup", "review", "offer"]
    day: Weekday | None
    days: list[Weekday]
    changes: list[ChangeItem] | None = None


class ChatRequest(BaseModel):
    # Consentimiento para enviar métricas de uso de esta petición.
    telemetry_consent: bool = False
    # Ajuste de la app: la IA puede proponer cifras sin que se pidan.
    beginner: bool = False
    messages: list[MessageIn] = Field(min_length=1)
    # El flujo abierto. Sin él, el servidor detecta la intención del mensaje.
    flow: FlowIn | None = None

    @field_validator("messages")
    @classmethod
    def _last_message_from_user(cls, messages: list[MessageIn]) -> list[MessageIn]:
        if messages and messages[-1].role != "user":
            raise ValueError("El último mensaje debe tener el rol user.")
        return messages


class MessageOut(BaseModel):
    role: Literal["assistant"]
    content: str


class ChatResponse(BaseModel):
    message: MessageOut
    flow: FlowOut | None = None


class ChangeRequest(BaseModel):
    # "review": respuesta sobre el primer cambio. "offer": si el ajuste queda fijo.
    intent: Literal["modify", "adapt"]
    step: Literal["review", "offer"] = "review"
    day: Weekday | None = None
    accept: bool
    telemetry_consent: bool = False
    changes: list[ChangeItem] = Field(min_length=1, max_length=10)


class ChangeResponse(BaseModel):
    message: MessageOut
    flow: FlowOut | None = None


class RecommendationRequest(BaseModel):
    telemetry_consent: bool = False
    beginner: bool = False
    # Casilla del formulario: el usuario pide series, repeticiones y peso.
    include_loads: bool = False
    # El historial solo sirve para las articulaciones que ya se mencionaron.
    messages: list[MessageIn] = Field(default_factory=list)
    day: Weekday
    objective: Objective
    equipment: list[Equipment] = Field(min_length=1)
    level: Level
    muscle_groups: list[MuscleGroup] = Field(min_length=1)
    # Las lesiones solo filtran esta recomendación; no se guardan.
    injured_muscles: list[MuscleGroup] = Field(default_factory=list)
    injured_joints: list[Joint] = Field(default_factory=list)
    # Ejercicios de la recomendación anterior, para proponer otra distinta.
    previous: list[str] = Field(
        default_factory=list, max_length=MAX_ROUTINE_EXERCISES
    )


class RecommendationResponse(BaseModel):
    message: MessageOut
    # Sin rutina no hay ejercicios que cumplan los datos.
    routine: RoutineOut | None = None
