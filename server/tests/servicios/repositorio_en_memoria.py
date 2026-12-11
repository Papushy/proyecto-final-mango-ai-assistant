"""Repositorio falso en memoria que implementa ``RepositorioRutinas``."""

from mango.servicios.rutinas import DatosRutina, DiaSemana, Rutina


class RepositorioRutinasEnMemoria:
    def __init__(self) -> None:
        self._rutinas: dict[int, Rutina] = {}
        self._siguiente = 1
        self.escrituras = 0

    def crear_rutina(self, datos: DatosRutina) -> Rutina:
        self.escrituras += 1
        rutina = Rutina(self._siguiente, datos.dia, datos.nombre, datos.ejercicios)
        self._rutinas[rutina.id] = rutina
        self._siguiente += 1
        return rutina

    def editar_rutina(self, rutina_id: int, datos: DatosRutina) -> Rutina:
        self.escrituras += 1
        rutina = Rutina(rutina_id, datos.dia, datos.nombre, datos.ejercicios)
        self._rutinas[rutina_id] = rutina
        return rutina

    def eliminar_rutina(self, rutina_id: int) -> None:
        self.escrituras += 1
        del self._rutinas[rutina_id]

    def consultar_rutina(self, rutina_id: int) -> Rutina | None:
        return self._rutinas.get(rutina_id)

    def consultar_rutina_del_dia(self, dia: DiaSemana) -> Rutina | None:
        for rutina in self._rutinas.values():
            if rutina.dia == dia:
                return rutina
        return None

    def consultar_semana(self) -> list[Rutina]:
        # Orden de inserción, a propósito: el servicio debe ordenar.
        return list(self._rutinas.values())
