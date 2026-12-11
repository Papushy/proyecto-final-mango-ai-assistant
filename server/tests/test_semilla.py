"""Pruebas de la semilla de demo."""

import pytest

import semilla
from mango.arranque import servicio_rutinas
from mango.servicios.rutinas import DatosRutina, DiaSemana, Ejercicio


def test_semilla_llena_una_base_vacia(tmp_path):
    ruta = tmp_path / "mango.db"
    with servicio_rutinas(ruta) as servicio:
        creadas = semilla.sembrar_semana_de_ejemplo(servicio)
        semana = servicio.consultar_semana()
    assert creadas == len(semilla.SEMANA_DE_EJEMPLO) == len(semana) > 1
    lunes = semana[0]
    assert (lunes.dia, lunes.nombre) == (DiaSemana.LUNES, "pierna")
    assert Ejercicio("sentadillas", 3, 4, 100.0) in lunes.ejercicios
    assert any(
        e.peso_kg is None for rutina in semana for e in rutina.ejercicios
    )


def test_semilla_no_toca_una_base_con_rutinas(tmp_path):
    ruta = tmp_path / "mango.db"
    with servicio_rutinas(ruta) as servicio:
        servicio.crear_rutina(DatosRutina("domingo", "descanso activo", (Ejercicio("paseo", 1, 1),)))
        antes = servicio.consultar_semana()
        assert semilla.sembrar_semana_de_ejemplo(servicio) == 0
        assert servicio.consultar_semana() == antes


def test_semilla_termina_con_error_si_la_base_no_esta_vacia(tmp_path, monkeypatch, capsys):
    ruta = tmp_path / "mango.db"
    monkeypatch.setattr("sys.argv", ["semilla.py", str(ruta)])
    assert semilla.main() == 0
    capsys.readouterr()
    assert semilla.main() == 1
    salida = capsys.readouterr()
    assert salida.err.strip()
    assert salida.out == ""
    with servicio_rutinas(ruta) as servicio:
        assert len(servicio.consultar_semana()) == len(semilla.SEMANA_DE_EJEMPLO)


def test_arrancar_no_ejecuta_la_semilla(tmp_path):
    with servicio_rutinas(tmp_path / "mango.db") as servicio:
        assert servicio.consultar_semana() == []
