"""Qué días y a qué horas se puede entregar. Sin base de datos: recibe lo que necesita saber."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from ..nucleo.ajustes import ajustes

# Lo que hace falta para preparar algo de la vitrina antes de que acabe la franja
MARGEN = timedelta(hours=1)

type Hueco = tuple[date, time]


@dataclass(frozen=True, slots=True)
class Franja:
    desde: time
    hasta: time
    disponible: bool


@dataclass(frozen=True, slots=True)
class Dia:
    fecha: date
    franjas: list[Franja]


def ultimo_dia(hoy: date) -> date:
    return hoy + timedelta(days=ajustes().dias_para_encargar)


def dias_abiertos(
    ahora: datetime, dias_antelacion: int, cierres: Collection[date], ocupacion: Mapping[Hueco, int]
) -> list[Dia]:
    """Los días en que abre la tienda dentro del plazo. Una franja llena sale como no disponible."""
    conf = ajustes()
    hoy = ahora.date()
    dias = []
    for lejos in range(dias_antelacion, conf.dias_para_encargar + 1):
        fecha = hoy + timedelta(days=lejos)
        if fecha.weekday() in conf.cerrados or fecha in cierres:
            continue
        franjas = [
            Franja(desde, hasta, ocupacion.get((fecha, desde), 0) < conf.cupo_por_franja)
            for desde, hasta in conf.horario
            if datetime.combine(fecha, hasta, ahora.tzinfo) - MARGEN >= ahora
        ]
        if franjas:
            dias.append(Dia(fecha, franjas))
    return dias
