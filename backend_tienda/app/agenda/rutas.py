from collections.abc import Sequence
from datetime import date

from fastapi import APIRouter, status

from ..nucleo.base_datos import Sesion
from ..usuarios.identidad import Admin
from . import modelos, servicio
from .esquemas import Cierre, DatosCierre

rutas = APIRouter(prefix="/admin/cierres", tags=["Administración: pedidos"])


@rutas.get("", summary="Próximos días cerrados", response_model=list[Cierre])
def listar(_: Admin, db: Sesion) -> Sequence[modelos.Cierre]:
    return servicio.cierres(db)


@rutas.put("/{fecha}", summary="Cerrar un día", response_model=Cierre)
def cerrar(fecha: date, datos: DatosCierre, _: Admin, db: Sesion) -> modelos.Cierre:
    """No admite más pedidos para ese día. Los que ya tenga siguen en pie."""
    return servicio.cerrar(db, fecha, datos.motivo)


@rutas.delete("/{fecha}", status_code=status.HTTP_204_NO_CONTENT, summary="Volver a abrir un día")
def abrir(fecha: date, _: Admin, db: Sesion) -> None:
    servicio.abrir(db, fecha)
