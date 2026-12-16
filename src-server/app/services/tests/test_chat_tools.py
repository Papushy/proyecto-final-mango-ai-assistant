import ast
import json
from datetime import date
from pathlib import Path

import pytest

from app.database.dao.exercise_catalog import MUSCLE_GROUPS
from app.database.model.sqlite_training_reader import SqliteTrainingReader
from app.database.sqlite.initialize import initialize_database
from app.services.chat_tools import (
    GET_CATALOG_EXERCISES,
    GET_ROUTINE_FOR_DAY,
    MAX_CATALOG_RESULTS,
    TODAY,
    WEEKDAYS,
    build_tools,
    call_tool,
    weekday_for,
)
from app.services.data_model.chat_message import ToolCall
from app.services.data_model.training import (
    CatalogExerciseSummary,
    CatalogFilters,
    RoutineDetail,
    RoutineExercise,
)

MONDAY = date(2026, 12, 14)
SECRET_VALUE = "valor-secreto-rodilla"
FILTERS = CatalogFilters(
    muscle_groups=("pecho", "espalda"),
    equipment=("barra", "mancuernas"),
    levels=("principiante",),
    joints=("hombro", "rodilla"),
)


class FakeReader:
    """Lector en memoria; rechaza valores fuera de FILTERS como el puerto."""

    def __init__(self, routines=None, exercises=()):
        self.routines = routines or {}
        self.exercises = list(exercises)
        self.routine_queries = []
        self.catalog_queries = []

    def get_routine_for_weekday(self, weekday):
        self.routine_queries.append(weekday)
        return self.routines.get(weekday)

    def get_catalog_exercises(self, **filters):
        values = [
            (filters["muscle_group"], FILTERS.muscle_groups),
            (filters["equipment"], FILTERS.equipment),
            (filters["level"], FILTERS.levels),
            *((joint, FILTERS.joints) for joint in filters["excluded_joints"]),
        ]
        if any(v is not None and v not in allowed for v, allowed in values):
            raise ValueError("Valor no admitido")
        self.catalog_queries.append(filters)
        return self.exercises

    def get_catalog_filters(self):
        return FILTERS

    def get_routines(self):
        return list(self.routines.values())


class FakeWriter:
    """Escritor en memoria que anota cada llamada."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def record(*args, **kwargs):
            self.calls.append((name, args, kwargs))

        return record


def summary(index):
    return CatalogExerciseSummary(
        f"ejercicio {index}", "pecho", "barra", "principiante", ("hombro",)
    )


def routine(weekday):
    return RoutineDetail(
        weekday,
        "Empuje",
        (
            RoutineExercise("Press banca", 4, 8, 60.0),
            RoutineExercise("Fondos", 3, 10, None),
        ),
    )


def run(reader, name, arguments, today=MONDAY):
    result = call_tool(reader, FakeWriter(), ToolCall(name, arguments), today, None)
    return json.loads(result.content), result.avoids_joints


@pytest.mark.parametrize("offset, weekday", list(enumerate(WEEKDAYS)))
def test_today_resolves_server_weekday(offset, weekday):
    today = date(2026, 12, 14 + offset)
    reader = FakeReader(routines={weekday: routine(weekday)})

    payload, avoids_joints = run(
        reader, GET_ROUTINE_FOR_DAY, {"day": TODAY}, today
    )

    assert weekday_for(today) == weekday
    assert reader.routine_queries == [weekday]
    assert payload == {
        "dia": weekday,
        "rutina": {
            "nombre": "Empuje",
            "ejercicios": [
                {
                    "nombre": "Press banca",
                    "series": 4,
                    "repeticiones": 8,
                    "peso_kg": 60.0,
                },
                {
                    "nombre": "Fondos",
                    "series": 3,
                    "repeticiones": 10,
                    "peso_kg": None,
                },
            ],
        },
    }
    assert not avoids_joints


def test_day_without_routine():
    payload, _ = run(FakeReader(), GET_ROUTINE_FOR_DAY, {"day": "jueves"})

    assert payload == {"dia": "jueves", "rutina": None}


@pytest.mark.parametrize("total", [0, 1, 13, 14, 25])
def test_catalog_result_is_capped_with_total(total):
    reader = FakeReader(exercises=[summary(i) for i in range(total)])

    payload, _ = run(reader, GET_CATALOG_EXERCISES, {})

    assert MAX_CATALOG_RESULTS == 13
    assert set(payload) == {"total", "ejercicios"}
    assert payload["total"] == total
    assert [e["nombre"] for e in payload["ejercicios"]] == [
        f"ejercicio {i}" for i in range(min(total, 13))
    ]
    for exercise in payload["ejercicios"]:
        assert exercise == {
            "nombre": exercise["nombre"],
            "grupo_principal": "pecho",
            "material": "barra",
            "nivel": "principiante",
            "articulaciones": ["hombro"],
            "peso_kg_orientativo": {
                "principiante": 25.0,
                "intermedio": 40.0,
                "avanzado": 60.0,
            },
        }


@pytest.mark.parametrize(
    "name, arguments",
    [
        (SECRET_VALUE, {}),
        (GET_ROUTINE_FOR_DAY, SECRET_VALUE),
        (GET_CATALOG_EXERCISES, [SECRET_VALUE]),
        (GET_CATALOG_EXERCISES, None),
        (GET_ROUTINE_FOR_DAY, {}),
        (GET_ROUTINE_FOR_DAY, {"day": SECRET_VALUE}),
        (GET_ROUTINE_FOR_DAY, {"day": [SECRET_VALUE]}),
        (GET_CATALOG_EXERCISES, {"muscle_group": SECRET_VALUE}),
        (GET_CATALOG_EXERCISES, {"equipment": SECRET_VALUE}),
        (GET_CATALOG_EXERCISES, {"level": [SECRET_VALUE]}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": [SECRET_VALUE]}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": SECRET_VALUE}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": {SECRET_VALUE: 1}}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": ["rodilla", 3]}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": 3}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": 0}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": False}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": {}}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": 0.0}),
        (GET_CATALOG_EXERCISES, {"excluded_joints": True}),
    ],
    ids=[
        "funcion_desconocida",
        "argumentos_cadena",
        "argumentos_lista",
        "argumentos_nulos",
        "dia_ausente",
        "dia_fuera_de_lista",
        "dia_lista",
        "grupo_desconocido",
        "material_desconocido",
        "nivel_no_cadena",
        "articulacion_desconocida",
        "articulacion_suelta_desconocida",
        "articulaciones_objeto",
        "articulaciones_con_numero",
        "articulaciones_numero",
        "articulaciones_cero",
        "articulaciones_falso",
        "articulaciones_objeto_vacio",
        "articulaciones_cero_decimal",
        "articulaciones_verdadero",
    ],
)
def test_invalid_calls_return_error_without_values(name, arguments):
    reader = FakeReader()

    result = call_tool(
        reader, FakeWriter(), ToolCall(name, arguments), MONDAY, None
    )

    payload = json.loads(result.content)
    assert set(payload) == {"error"}
    assert payload["error"].strip()
    assert SECRET_VALUE not in result.content
    assert not result.avoids_joints
    assert reader.routine_queries == []
    assert reader.catalog_queries == []


@pytest.mark.parametrize(
    "arguments, excluded, avoids",
    [
        ({"muscle_group": "", "equipment": "", "level": ""}, (), False),
        ({"excluded_joints": "rodilla"}, ("rodilla",), True),
        ({"excluded_joints": ""}, (), False),
        ({"excluded_joints": None}, (), False),
        ({"excluded_joints": []}, (), False),
        ({}, (), False),
        ({"otra": "clave"}, (), False),
    ],
    ids=[
        "vacias",
        "cadena_suelta",
        "cadena_vacia",
        "nulo",
        "lista_vacia",
        "ausentes",
        "clave_extra",
    ],
)
def test_lenient_arguments(arguments, excluded, avoids):
    reader = FakeReader()

    payload, avoids_joints = run(reader, GET_CATALOG_EXERCISES, arguments)

    assert payload == {"total": 0, "ejercicios": []}
    assert reader.catalog_queries == [
        {
            "muscle_group": None,
            "equipment": None,
            "level": None,
            "excluded_joints": excluded,
        }
    ]
    assert avoids_joints is avoids


def test_extra_key_in_routine_call_is_ignored():
    payload, _ = run(
        FakeReader(), GET_ROUTINE_FOR_DAY, {"day": "lunes", "otra": 1}
    )

    assert payload == {"dia": "lunes", "rutina": None}


def test_tool_definitions_carry_the_vocabulary():
    routine_tool, catalog_tool, *write_tools = build_tools(FILTERS)

    assert routine_tool.name == GET_ROUTINE_FOR_DAY
    assert routine_tool.parameters["required"] == ["day"]
    assert routine_tool.parameters["properties"]["day"]["enum"] == [
        "hoy",
        *WEEKDAYS,
    ]
    assert catalog_tool.name == GET_CATALOG_EXERCISES
    assert not catalog_tool.parameters.get("required")
    properties = catalog_tool.parameters["properties"]
    assert properties["muscle_group"]["enum"] == list(FILTERS.muscle_groups)
    assert properties["equipment"]["enum"] == list(FILTERS.equipment)
    assert properties["level"]["enum"] == list(FILTERS.levels)
    assert properties["excluded_joints"]["type"] == "array"
    assert properties["excluded_joints"]["items"]["enum"] == list(
        FILTERS.joints
    )


def test_write_tool_definitions_have_the_documented_arguments():
    tools = {tool.name: tool for tool in build_tools(FILTERS)}

    assert list(tools) == [
        GET_ROUTINE_FOR_DAY,
        GET_CATALOG_EXERCISES,
        "save_routine",
        "edit_routine",
        "delete_routine",
        "save_exercise",
        "edit_exercise",
        "delete_exercise",
    ]
    expected = {
        "save_routine": {"day", "name", "exercises", "replace"},
        "edit_routine": {"routine", "name", "day"},
        "delete_routine": {"routine"},
        "save_exercise": {"routine", "name", "sets", "reps", "weight_kg"},
        "edit_exercise": {
            "routine",
            "exercise",
            "position",
            "name",
            "sets",
            "reps",
            "weight_kg",
        },
        "delete_exercise": {"routine", "exercise", "position"},
    }
    for name, properties in expected.items():
        parameters = tools[name].parameters
        assert set(parameters["properties"]) == properties
        assert tools[name].description.strip()
        assert set(parameters["required"]) <= properties
    items = tools["save_routine"].parameters["properties"]["exercises"]["items"]
    assert set(items["properties"]) == {"name", "sets", "reps", "weight_kg"}


def test_write_calls_are_dispatched_to_the_change_use_case():
    writer = FakeWriter()
    call = ToolCall("delete_routine", {"routine": "lunes"})

    result = call_tool(
        FakeReader(routines={"lunes": routine("lunes")}),
        writer,
        call,
        MONDAY,
        None,
    )

    assert result.proposed_change
    assert result.applied_change is None
    assert writer.calls == []


def test_services_do_not_import_infrastructure():
    services = Path(__file__).resolve().parents[1]
    forbidden = ("app.database", "app.llm", "ollama", "fastapi", "sqlite3")
    modules = [
        path
        for path in services.rglob("*.py")
        if "tests" not in path.relative_to(services).parts
    ]
    assert modules

    for path in modules:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, path
                names = [f"{node.module}.{a.name}" for a in node.names]
            else:
                continue
            for name in names:
                assert not any(
                    name == f or name.startswith(f"{f}.") for f in forbidden
                ), (path, name)


def test_catalog_mixes_muscle_groups_before_the_cap():
    groups = ["espalda"] * 14 + ["gemelos"] * 2 + ["pecho"]
    exercises = [
        CatalogExerciseSummary(f"e{i}", group, "barra", "principiante", ())
        for i, group in enumerate(groups)
    ]

    payload, _ = run(
        FakeReader(exercises=exercises), GET_CATALOG_EXERCISES, {}
    )

    assert payload["total"] == 17
    # Uno por grupo en cada vuelta; dentro del grupo, el orden del catálogo.
    assert [e["nombre"] for e in payload["ejercicios"]] == (
        ["e0", "e14", "e16", "e1", "e15"] + [f"e{i}" for i in range(2, 10)]
    )


@pytest.mark.parametrize(
    "day", ["miércoles", "Miércoles", "MIÉRCOLES", "mie\u0301rcoles"]
)
def test_day_is_normalized(day):
    reader = FakeReader()

    payload, _ = run(reader, GET_ROUTINE_FOR_DAY, {"day": day})

    assert reader.routine_queries == ["miercoles"]
    assert payload == {"dia": "miercoles", "rutina": None}


def test_filters_and_joints_are_normalized(tmp_path):
    database_path = tmp_path / "mango.db"
    initialize_database(database_path)
    reader = SqliteTrainingReader(database_path)

    def query(**arguments):
        return run(reader, GET_CATALOG_EXERCISES, arguments)

    written = query(
        muscle_group="Cuádriceps",
        equipment="Máquina",
        level="Principiante",
        excluded_joints=["Muñeca", "RODILLA"],
    )
    expected = query(
        muscle_group="cuadriceps",
        equipment="maquina",
        level="principiante",
        excluded_joints=["muneca", "rodilla"],
    )

    assert "error" not in written[0]
    assert written == expected
    assert written[1]
    assert query(excluded_joints="muñeca") == query(excluded_joints=["muneca"])


@pytest.mark.parametrize(
    "arguments",
    [{}, {"excluded_joints": ["rodilla"]}],
    ids=["amplio", "sin_rodilla"],
)
def test_capped_catalog_reaches_every_muscle_group(tmp_path, arguments):
    database_path = tmp_path / "mango.db"
    initialize_database(database_path)
    reader = SqliteTrainingReader(database_path)
    matches = reader.get_catalog_exercises(
        muscle_group=None,
        equipment=None,
        level=None,
        excluded_joints=tuple(arguments.get("excluded_joints", ())),
    )
    groups = {e.primary_muscle_group for e in matches}

    payload, _ = run(reader, GET_CATALOG_EXERCISES, arguments)

    shown = payload["ejercicios"]
    assert payload["total"] == len(matches) > MAX_CATALOG_RESULTS
    assert len(shown) == MAX_CATALOG_RESULTS
    assert {e["grupo_principal"] for e in shown} == groups
    # Sin filtro entran todos los grupos del catálogo, y caben en el máximo.
    if not arguments:
        assert groups == set(MUSCLE_GROUPS)
    assert MAX_CATALOG_RESULTS == len(MUSCLE_GROUPS)
    assert len({e["nombre"] for e in shown}) == len(shown)
    for exercise in shown:
        assert not set(exercise["articulaciones"]) & set(
            arguments.get("excluded_joints", ())
        )
