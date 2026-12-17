import pytest

from app.domain.load_policy import requested_fields


@pytest.mark.parametrize(
    "message, fields",
    [
        ("añade press banca", set()),
        ("hazme una rutina sin peso ni series", set()),
        ("añade press banca 3x10", {"sets", "reps"}),
        ("ponle 60kg a la sentadilla", {"weight_kg"}),
        ("¿cuántas series y repeticiones hago?", {"sets", "reps"}),
        ("quiero repetir la rutina", set()),
    ],
)
def test_only_what_the_user_asks_or_dictates(message, fields):
    assert requested_fields([message]) == fields


def test_beginner_gets_every_field():
    assert requested_fields([], beginner=True) == {"sets", "reps", "weight_kg"}
