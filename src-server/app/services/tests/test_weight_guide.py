from app.services.weight_guide import suggested_weight


def test_weight_grows_with_level():
    weights = [
        suggested_weight("triceps", "polea", level)
        for level in ("principiante", "intermedio", "avanzado")
    ]
    assert weights == sorted(set(weights))
    assert all(weight > 0 for weight in weights)


def test_bodyweight_and_bands_have_no_kilos():
    for equipment in ("peso_corporal", "banda_elastica"):
        assert suggested_weight("pecho", equipment, "avanzado") is None
