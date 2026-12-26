from typing import Annotated, Any

from fastapi import APIRouter, Query

from ..nucleo.base_datos import Sesion
from ..nucleo.paginacion import Listado, Pagina
from ..nucleo.tipos import UNA_LINEA, Id
from ..usuarios.identidad import Admin
from . import consultas, modelos
from .esquemas import ClienteConCuenta, DatosCliente

rutas = APIRouter(prefix="/admin/clientes", tags=["Administración: clientes"])


@rutas.get("", summary="Listar clientes", response_model=Listado[ClienteConCuenta])
def listar(
    _: Admin,
    db: Sesion,
    pagina: Pagina,
    buscar: Annotated[
        str | None, Query(max_length=100, pattern=UNA_LINEA, description="Nombre, correo o teléfono")
    ] = None,
) -> dict[str, Any]:
    return consultas.listar(db, pagina, buscar)


@rutas.put("/{id_cliente}", summary="Corregir los datos de un cliente", response_model=ClienteConCuenta)
def corregir(id_cliente: Id, datos: DatosCliente, _: Admin, db: Sesion) -> modelos.Cliente:
    cliente = consultas.obtener(db, id_cliente)
    cliente.nombre, cliente.apellido, cliente.telefono = datos.nombre, datos.apellido, datos.telefono
    db.commit()
    return cliente
