"""Guía de peso de partida según el nivel, el material y el grupo muscular."""

# Kilos con barra para nivel intermedio. Son orientativos.
_BARBELL_KG = {
    "pecho": 40,
    "espalda": 40,
    "hombros": 25,
    "biceps": 20,
    "triceps": 20,
    "antebrazos": 12.5,
    "abdomen": 15,
    "lumbar": 30,
    "gluteos": 60,
    "cuadriceps": 60,
    "isquiotibiales": 40,
    "aductores": 30,
    "gemelos": 50,
}
# El peso corporal y las bandas no llevan kilos. En mancuernas, por mancuerna.
_EQUIPMENT_FACTOR = {
    "barra": 1.0,
    "maquina": 1.1,
    "polea": 0.6,
    "kettlebell": 0.4,
    "mancuernas": 0.35,
}
_LEVEL_FACTOR = {"principiante": 0.6, "intermedio": 1.0, "avanzado": 1.5}
_STEP_KG = 2.5


def suggested_weight(muscle_group: str, equipment: str, level: str) -> float | None:
    factor = _EQUIPMENT_FACTOR.get(equipment)
    if factor is None:
        return None
    kilos = _BARBELL_KG[muscle_group] * factor * _LEVEL_FACTOR[level]
    return max(1, round(kilos / _STEP_KG)) * _STEP_KG
