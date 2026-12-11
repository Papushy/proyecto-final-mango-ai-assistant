"""Pruebas del servicio de rutinas con un repositorio en memoria y con SQLite."""

import pytest

from mango.servicios.errores import ErrorDeDominio, Kind
from mango.servicios.rutinas import (
    DatosRutina,
    DiaSemana,
    Ejercicio,
    ServicioRutinas,
)
from tests.servicios.repositorio_en_memoria import RepositorioRutinasEnMemoria

EJERCICIO = Ejercicio("sentadillas", 3, 4, 100)


@pytest.fixture
def repo():
    return RepositorioRutinasEnMemoria()


@pytest.fixture
def svc(repo):
    return ServicioRutinas(repo)


def _datos(dia="lunes", nombre="pierna", ejercicios=(EJERCICIO,)):
    return DatosRutina(dia=dia, nombre=nombre, ejercicios=ejercicios)


def test_crear_rutina_devuelve_la_rutina_con_sus_ejercicios_en_orden(
    servicio, datos_pierna
):
    creada = servicio.crear_rutina(datos_pierna)
    assert isinstance(creada.id, int)
    assert creada.dia == DiaSemana.LUNES
    assert creada.nombre == "pierna"
    assert creada.ejercicios == (
        Ejercicio("sentadillas", 3, 4, 100.0),
        Ejercicio("dominadas", 3, 8, None),
    )
    assert servicio.consultar_rutina(creada.id) == creada


def test_crear_normaliza_nombre_dia_y_peso(svc):
    creada = svc.crear_rutina(
        _datos(nombre="  pierna  ", ejercicios=(Ejercicio(" sentadilla ", 3, 4, 100),))
    )
    assert creada.nombre == "pierna"
    assert creada.ejercicios[0].nombre == "sentadilla"
    assert isinstance(creada.ejercicios[0].peso_kg, float)
    assert isinstance(creada.dia, DiaSemana)


def test_datos_rutina_acepta_lista_y_la_guarda_como_tupla():
    datos = DatosRutina("lunes", "x", [EJERCICIO])
    assert datos.ejercicios == (EJERCICIO,)


def test_editar_rutina_sustituye_dia_nombre_y_ejercicios(servicio, datos_pierna):
    original = servicio.crear_rutina(datos_pierna)
    nuevos = (
        Ejercicio("a", 1, 1),
        Ejercicio("b", 2, 2, 5),
        Ejercicio("c", 3, 3, 7.5),
    )
    servicio.editar_rutina(original.id, DatosRutina("martes", "pierna y glúteo", nuevos))
    editada = servicio.consultar_rutina(original.id)
    assert editada.dia == DiaSemana.MARTES
    assert editada.nombre == "pierna y glúteo"
    assert editada.ejercicios == (
        Ejercicio("a", 1, 1, None),
        Ejercicio("b", 2, 2, 5.0),
        Ejercicio("c", 3, 3, 7.5),
    )
    assert servicio.consultar_rutina_del_dia("lunes") is None


def test_eliminar_rutina_la_quita(svc):
    creada = svc.crear_rutina(_datos())
    assert svc.eliminar_rutina(creada.id) is None
    with pytest.raises(ErrorDeDominio) as info:
        svc.consultar_rutina(creada.id)
    assert info.value.code == "rutina.missing"


def test_consultar_semana_ordena_de_lunes_a_domingo(svc):
    svc.crear_rutina(_datos(dia="viernes", nombre="v"))
    svc.crear_rutina(_datos(dia="lunes", nombre="l"))
    svc.crear_rutina(_datos(dia="domingo", nombre="d"))
    svc.crear_rutina(_datos(dia="miércoles", nombre="m"))
    assert [r.dia for r in svc.consultar_semana()] == [
        DiaSemana.LUNES,
        DiaSemana.MIERCOLES,
        DiaSemana.VIERNES,
        DiaSemana.DOMINGO,
    ]


def test_consultar_rutina_del_dia_libre_no_devuelve_nada(svc):
    svc.crear_rutina(_datos(dia="lunes"))
    assert svc.consultar_rutina_del_dia("domingo") is None
    assert svc.consultar_rutina_del_dia(DiaSemana.DOMINGO) is None
    assert svc.consultar_rutina_del_dia("lunes").nombre == "pierna"


def test_consultar_rutina_del_dia_invalido_falla(svc):
    with pytest.raises(ErrorDeDominio) as info:
        svc.consultar_rutina_del_dia("funday")
    assert info.value.code == "rutina.dia.invalid"


@pytest.mark.parametrize("operacion", ["consultar", "editar", "eliminar"])
def test_rutina_inexistente_falla_con_rutina_missing(svc, repo, operacion):
    svc.crear_rutina(_datos())
    antes = svc.consultar_semana()
    escrituras = repo.escrituras
    with pytest.raises(ErrorDeDominio) as info:
        if operacion == "consultar":
            svc.consultar_rutina(999)
        elif operacion == "editar":
            svc.editar_rutina(999, _datos(dia="martes"))
        else:
            svc.eliminar_rutina(999)
    assert info.value.kind == Kind.NOT_FOUND
    assert info.value.code == "rutina.missing"
    assert svc.consultar_semana() == antes
    assert repo.escrituras == escrituras


CASOS_NO_VALIDOS = [
    ("rutina.dia.invalid", {"dia": "funday"}, "funday"),
    ("rutina.dia.invalid", {"dia": "Lunes"}, "Lunes"),
    ("rutina.dia.invalid", {"dia": 3}, "3"),
    ("rutina.nombre.missing", {"nombre": ""}, None),
    ("rutina.nombre.missing", {"nombre": "   "}, None),
    ("rutina.ejercicios.missing", {"ejercicios": ()}, None),
    ("ejercicio.nombre.missing", {"ejercicios": (Ejercicio("  ", 3, 4),)}, None),
    ("ejercicio.series.invalid", {"ejercicios": (Ejercicio("x", 0, 4),)}, None),
    ("ejercicio.series.invalid", {"ejercicios": (Ejercicio("x", True, 4),)}, None),
    ("ejercicio.series.invalid", {"ejercicios": (Ejercicio("x", 2.5, 4),)}, "2.5"),
    ("ejercicio.series.invalid", {"ejercicios": (Ejercicio("x", "tres", 4),)}, "tres"),
    ("ejercicio.repeticiones.invalid", {"ejercicios": (Ejercicio("x", 3, -777),)}, "-777"),
    ("ejercicio.repeticiones.invalid", {"ejercicios": (Ejercicio("x", 3, False),)}, None),
    ("ejercicio.repeticiones.invalid", {"ejercicios": (Ejercicio("x", 3, 1.5),)}, "1.5"),
    ("ejercicio.repeticiones.invalid", {"ejercicios": (Ejercicio("x", 3, "ocho"),)}, "ocho"),
    ("ejercicio.peso_kg.invalid", {"ejercicios": (Ejercicio("x", 3, 4, 0),)}, None),
    ("ejercicio.peso_kg.invalid", {"ejercicios": (Ejercicio("x", 3, 4, -5),)}, "-5"),
    ("ejercicio.peso_kg.invalid", {"ejercicios": (Ejercicio("x", 3, 4, True),)}, None),
    ("ejercicio.peso_kg.invalid", {"ejercicios": (Ejercicio("x", 3, 4, "pesado"),)}, "pesado"),
]


@pytest.mark.parametrize("operacion", ["crear", "editar"])
@pytest.mark.parametrize("codigo,cambios,valor", CASOS_NO_VALIDOS)
def test_datos_no_validos_fallan_con_su_codigo(svc, operacion, codigo, cambios, valor):
    existente = svc.crear_rutina(_datos(dia="martes", nombre="base"))
    antes = svc.consultar_semana()
    campos = {"dia": "lunes", "nombre": "pierna", "ejercicios": (EJERCICIO,)}
    campos.update(cambios)
    datos = DatosRutina(**campos)
    with pytest.raises(ErrorDeDominio) as info:
        if operacion == "crear":
            svc.crear_rutina(datos)
        else:
            svc.editar_rutina(existente.id, datos)
    assert info.value.kind == Kind.VALIDATION
    assert info.value.code == codigo
    if valor:
        assert valor not in info.value.message
    assert svc.consultar_semana() == antes


def test_peso_vacio_es_valido_y_es_peso_corporal(svc):
    creada = svc.crear_rutina(_datos(ejercicios=(Ejercicio("flexiones", 3, 10, None),)))
    assert creada.ejercicios[0].peso_kg is None


def test_dia_ocupado_falla_con_rutina_dia_taken(svc):
    lunes = svc.crear_rutina(_datos(dia="lunes", nombre="l"))
    martes = svc.crear_rutina(_datos(dia="martes", nombre="m"))
    with pytest.raises(ErrorDeDominio) as info:
        svc.crear_rutina(_datos(dia="lunes", nombre="otra"))
    assert (info.value.kind, info.value.code) == (Kind.CONFLICT, "rutina.dia.taken")
    with pytest.raises(ErrorDeDominio) as info:
        svc.editar_rutina(martes.id, _datos(dia="lunes", nombre="m"))
    assert (info.value.kind, info.value.code) == (Kind.CONFLICT, "rutina.dia.taken")
    # Editar la del lunes sin cambiar su día no falla.
    editada = svc.editar_rutina(lunes.id, _datos(dia="lunes", nombre="l2"))
    assert editada.nombre == "l2"


def test_dia_ocupado_con_sqlite_real(servicio, datos_pierna):
    servicio.crear_rutina(datos_pierna)
    with pytest.raises(ErrorDeDominio) as info:
        servicio.crear_rutina(datos_pierna)
    assert info.value.code == "rutina.dia.taken"


def test_cada_operacion_hace_como_mucho_una_escritura(svc, repo):
    antes = repo.escrituras
    creada = svc.crear_rutina(_datos())
    assert repo.escrituras - antes == 1
    svc.editar_rutina(creada.id, _datos(nombre="otra"))
    assert repo.escrituras - antes == 2
    svc.eliminar_rutina(creada.id)
    assert repo.escrituras - antes == 3
