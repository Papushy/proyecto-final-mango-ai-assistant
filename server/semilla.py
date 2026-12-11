"""Semilla de demo: llena una base sin rutinas con una semana de ejemplo.

Uso, desde ``server/``: ``python semilla.py [ruta]``.
"""

import sys

from mango.arranque import servicio_rutinas
from mango.infraestructura.base_de_datos import RUTA_POR_DEFECTO
from mango.servicios.rutinas import DatosRutina, Ejercicio, ServicioRutinas

SEMANA_DE_EJEMPLO: tuple[DatosRutina, ...] = (
    DatosRutina(
        dia="lunes",
        nombre="pierna",
        ejercicios=(
            Ejercicio("sentadillas", 3, 4, 100),
            Ejercicio("zancadas", 3, 12),
            Ejercicio("elevación de talones", 4, 15),
        ),
    ),
    DatosRutina(
        dia="martes",
        nombre="empuje",
        ejercicios=(
            Ejercicio("press de banca", 4, 8, 60),
            Ejercicio("press militar", 3, 10, 35),
            Ejercicio("flexiones", 3, 15),
        ),
    ),
    DatosRutina(
        dia="jueves",
        nombre="tirón",
        ejercicios=(
            Ejercicio("dominadas", 3, 8),
            Ejercicio("remo con barra", 4, 10, 50),
            Ejercicio("curl de bíceps", 3, 12, 15),
        ),
    ),
    DatosRutina(
        dia="sábado",
        nombre="cuerpo completo",
        ejercicios=(
            Ejercicio("peso muerto", 3, 5, 80),
            Ejercicio("fondos", 3, 10),
            Ejercicio("plancha", 3, 1),
        ),
    ),
)


def sembrar_semana_de_ejemplo(servicio: ServicioRutinas) -> int:
    """Crea la semana de ejemplo si no hay rutinas. Devuelve cuántas creó."""
    if servicio.consultar_semana():
        return 0
    for datos in SEMANA_DE_EJEMPLO:
        servicio.crear_rutina(datos)
    return len(SEMANA_DE_EJEMPLO)


def main() -> int:
    ruta = sys.argv[1] if len(sys.argv) > 1 else RUTA_POR_DEFECTO
    with servicio_rutinas(ruta) as servicio:
        creadas = sembrar_semana_de_ejemplo(servicio)
    if creadas == 0:
        print("La base no está vacía: no se ha creado ninguna rutina.", file=sys.stderr)
        return 1
    print(f"Rutinas de ejemplo creadas: {creadas}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
