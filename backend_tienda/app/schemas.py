"""
Data validation and serialization schemas using Pydantic for the API.

Includes the models for user, client, category, product, order, cart, and their details.
Main dependencies: Pydantic, typing, datetime
"""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, constr, field_validator
from typing import Optional
from datetime import datetime
from enum import Enum

class UsuarioBase(BaseModel):
    correo: EmailStr = Field(..., description="Correo electrónico del usuario")
    rol: Optional[str] = Field(default="cliente")

class UsuarioCreate(UsuarioBase):
    contraseña: constr(min_length=8, max_length=100) = Field(
        ...,
        description="Contraseña del usuario (mínimo 8 caracteres)",
        examples=["miPassword123"]
    )
    
    @field_validator('contraseña')
    @classmethod
    def validar_contraseña(cls, v):
        if len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v
    
    @field_validator('rol')
    @classmethod
    def validar_rol(cls, v):
        if v and v not in ['cliente', 'admin', 'super_admin']:
            raise ValueError('El rol debe ser "cliente", "admin" o "super_admin"')
        return v or 'cliente'
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "correo": "cliente@ejemplo.com",
                "contraseña": "miPassword123",
                "rol": "cliente"
            }
        }
    )

class UsuarioUpdate(BaseModel):
    correo: Optional[EmailStr] = Field(None, description="Correo electrónico del usuario")
    contraseña: Optional[constr(min_length=8, max_length=100)] = Field(
        None,
        description="Contraseña del usuario (mínimo 8 caracteres). Si se proporciona, se actualizará.",
        examples=["miPassword123"]
    )
    rol: Optional[str] = Field(None, description="Rol del usuario")
    email_verificado: Optional[str] = Field(None, description="Estado de verificación de email (S, N). Solo super_admin puede modificar esto.")
    
    @field_validator('contraseña')
    @classmethod
    def validar_contraseña(cls, v):
        if v and len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v
    
    @field_validator('rol')
    @classmethod
    def validar_rol(cls, v):
        if v and v not in ['cliente', 'admin', 'super_admin']:
            raise ValueError('El rol debe ser "cliente", "admin" o "super_admin"')
        return v
    
    @field_validator('email_verificado')
    @classmethod
    def validar_email_verificado(cls, v):
        if v and v not in ['S', 'N']:
            raise ValueError('email_verificado debe ser "S" o "N"')
        return v
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "correo": "nuevo@correo.com",
                "contraseña": "miPassword123",
                "rol": "admin",
                "email_verificado": "S"
            }
        }
    )

class Usuario(UsuarioBase):
    id_usuario: int
    fecha_creacion: datetime
    email_verificado: Optional[str] = "N"
    model_config = ConfigDict(from_attributes=True)

# Schemas para confirmación de cuenta
class ConfirmarCuentaRequest(BaseModel):
    correo: EmailStr = Field(..., description="Correo electrónico del usuario")
    pin: constr(min_length=6, max_length=6, pattern=r'^\d{6}$') = Field(..., description="PIN de 6 dígitos recibido por email")

class ConfirmarCuentaResponse(BaseModel):
    mensaje: str
    email_verificado: bool

# Schemas para recuperación de contraseña
class SolicitarRecuperacionRequest(BaseModel):
    correo: EmailStr = Field(..., description="Correo electrónico del usuario")

class SolicitarRecuperacionResponse(BaseModel):
    mensaje: str

class ValidarPinRequest(BaseModel):
    correo: EmailStr = Field(..., description="Correo electrónico del usuario")
    pin: constr(min_length=6, max_length=6, pattern=r'^\d{6}$') = Field(..., description="PIN de 6 dígitos")

class ValidarPinResponse(BaseModel):
    valido: bool
    mensaje: str

class CambiarContraseñaRequest(BaseModel):
    correo: EmailStr = Field(..., description="Correo electrónico del usuario")
    pin: constr(min_length=6, max_length=6, pattern=r'^\d{6}$') = Field(..., description="PIN de 6 dígitos")
    nueva_contraseña: constr(min_length=8, max_length=100) = Field(..., description="Nueva contraseña")
    
    @field_validator('nueva_contraseña')
    @classmethod
    def validar_contraseña(cls, v):
        if len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v

class CambiarContraseñaResponse(BaseModel):
    mensaje: str

# Schema para cambio de contraseña de usuario autenticado
class CambiarContraseñaAutenticadoRequest(BaseModel):
    contraseña_actual: str = Field(..., description="Contraseña actual")
    nueva_contraseña: constr(min_length=8, max_length=100) = Field(..., description="Nueva contraseña")
    
    @field_validator('nueva_contraseña')
    @classmethod
    def validar_contraseña(cls, v):
        if len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v

class CambiarContraseñaAutenticadoResponse(BaseModel):
    mensaje: str

# Schema para reenviar email de confirmación
class ReenviarConfirmacionRequest(BaseModel):
    correo: EmailStr = Field(..., description="Correo electrónico del usuario")

class ReenviarConfirmacionResponse(BaseModel):
    mensaje: str

class ClienteBase(BaseModel):
    nombre: constr(min_length=1, max_length=100, strip_whitespace=True)
    apellido: constr(min_length=1, max_length=100, strip_whitespace=True)
    telefono: Optional[constr(max_length=20, pattern=r'^\+?[\d\s-]+$')] = None
    direccion: Optional[constr(max_length=255)] = None
    
    @field_validator('nombre', 'apellido')
    @classmethod
    def validar_nombre(cls, v):
        if not v or not v.strip():
            raise ValueError('El nombre y apellido son requeridos y no pueden estar vacíos')
        return v.strip()

class ClienteCreate(ClienteBase):
    id_usuario: int = Field(gt=0, description="ID del usuario asociado")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_usuario": 1,
                "nombre": "Juan",
                "apellido": "Pérez",
                "telefono": "+1234567890",
                "direccion": "Calle Principal 123"
            }
        }
    )

class Cliente(ClienteBase):
    id_cliente: int
    fecha_registro: datetime
    usuario: Usuario
    model_config = ConfigDict(from_attributes=True)

class CategoriaBase(BaseModel):
    descripcion_corta: constr(min_length=1, max_length=200, strip_whitespace=True)
    descripcion_larga: Optional[constr(max_length=1000)] = None
    estado: Optional[str] = Field(default="activo", pattern="^(activo|inactivo)$")
    nombre: constr(min_length=1, max_length=255, strip_whitespace=True)
    
    @field_validator('nombre', 'descripcion_corta')
    @classmethod
    def validar_campos_requeridos(cls, v):
        if not v or not v.strip():
            raise ValueError('Este campo es requerido y no puede estar vacío')
        return v.strip()
    
    @field_validator('estado')
    @classmethod
    def validar_estado(cls, v):
        if v and v not in ['activo', 'inactivo']:
            raise ValueError('El estado debe ser "activo" o "inactivo"')
        return v or 'activo'

class CategoriaCreate(CategoriaBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "Pasteles",
                "descripcion_corta": "Deliciosos pasteles artesanales",
                "descripcion_larga": "Nuestra selección de pasteles incluye opciones para todos los gustos",
                "estado": "activo"
            }
        }
    )

class Categoria(CategoriaBase):
    id_categoria: int
    model_config = ConfigDict(from_attributes=True)

class ProductoBase(BaseModel):
    id_categoria: int = Field(gt=0, description="ID de la categoría")
    nombre: constr(min_length=1, max_length=255, strip_whitespace=True)
    descripcion: constr(min_length=1, max_length=2000)
    cantidad: int = Field(ge=0, description="Cantidad en inventario")
    precio: float = Field(gt=0, le=999999.99, description="Precio del producto")
    imagen_url: Optional[constr(max_length=500)] = None
    estado: Optional[str] = Field(default="activo", pattern="^(activo|inactivo)$")
    
    @field_validator('nombre', 'descripcion')
    @classmethod
    def validar_campos_requeridos(cls, v):
        if not v or not v.strip():
            raise ValueError('Este campo es requerido y no puede estar vacío')
        return v.strip()
    
    @field_validator('precio')
    @classmethod
    def validar_precio(cls, v):
        if v <= 0:
            raise ValueError('El precio debe ser mayor a 0')
        if v > 999999.99:
            raise ValueError('El precio no puede exceder 999,999.99')
        return round(v, 2)
    
    @field_validator('cantidad')
    @classmethod
    def validar_cantidad(cls, v):
        if v < 0:
            raise ValueError('La cantidad no puede ser negativa')
        return v
    
    @field_validator('estado')
    @classmethod
    def validar_estado(cls, v):
        if v and v not in ['activo', 'inactivo']:
            raise ValueError('El estado debe ser "activo" o "inactivo"')
        return v or 'activo'

class ProductoCreate(ProductoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_categoria": 1,
                "nombre": "Pastel de Chocolate",
                "descripcion": "Delicioso pastel de chocolate con crema",
                "cantidad": 10,
                "precio": 25.99,
                "imagen_url": "https://ejemplo.com/pastel-chocolate.jpg",
                "estado": "activo"
            }
        }
    )

class Producto(ProductoBase):
    id_producto: int
    categoria: Categoria
    model_config = ConfigDict(from_attributes=True)

class EstadoPedido(str, Enum):
    pendiente = "pendiente"
    pago_confirmado = "Pago confirmado"
    en_preparacion = "En preparación"
    en_domicilio = "En domicilio"
    listo_para_recoger = "Listo para recoger"
    entregado = "Entregado"

class MetodoPago(str, Enum):
    paypal = "PayPal"
    tarjeta = "Tarjeta"
    efectivo = "Efectivo"

class PedidoBase(BaseModel):
    id_cliente: int = Field(gt=0, description="ID del cliente")
    estado: Optional[str] = Field(default="pendiente")
    direccion_envio: constr(min_length=5, max_length=500, strip_whitespace=True)
    metodo_pago: Optional[str] = Field(default="PayPal")
    
    @field_validator('estado')
    @classmethod
    def validar_estado(cls, v):
        estados_validos = ["pendiente", "Pago confirmado", "En preparación", 
                          "En domicilio", "Listo para recoger", "Entregado"]
        if v and v not in estados_validos:
            raise ValueError(f'El estado debe ser uno de: {", ".join(estados_validos)}')
        return v or "pendiente"
    
    @field_validator('direccion_envio')
    @classmethod
    def validar_direccion(cls, v):
        if not v or len(v.strip()) < 5:
            raise ValueError('La dirección de envío debe tener al menos 5 caracteres')
        return v.strip()
    
    @field_validator('metodo_pago')
    @classmethod
    def validar_metodo_pago(cls, v):
        metodos_validos = ["PayPal", "Tarjeta", "Efectivo"]
        if v and v not in metodos_validos:
            raise ValueError(f'El método de pago debe ser uno de: {", ".join(metodos_validos)}')
        return v or "PayPal"

class PedidoCreate(PedidoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_cliente": 1,
                "estado": "pendiente",
                "direccion_envio": "Calle Principal 123, Ciudad",
                "metodo_pago": "PayPal"
            }
        }
    )

class Pedido(PedidoBase):
    id_pedido: int
    fecha_pedido: datetime
    cliente: Cliente
    model_config = ConfigDict(from_attributes=True)

class DetallePedidoBase(BaseModel):
    id_pedido: int = Field(gt=0, description="ID del pedido")
    id_producto: int = Field(gt=0, description="ID del producto")
    cantidad: int = Field(gt=0, le=1000, description="Cantidad del producto")
    precio_unitario: float = Field(gt=0, le=999999.99, description="Precio unitario")
    
    @field_validator('cantidad')
    @classmethod
    def validar_cantidad(cls, v):
        if v <= 0:
            raise ValueError('La cantidad debe ser mayor a 0')
        if v > 1000:
            raise ValueError('La cantidad no puede exceder 1000 unidades')
        return v
    
    @field_validator('precio_unitario')
    @classmethod
    def validar_precio_unitario(cls, v):
        if v <= 0:
            raise ValueError('El precio unitario debe ser mayor a 0')
        if v > 999999.99:
            raise ValueError('El precio unitario no puede exceder 999,999.99')
        return round(v, 2)

class DetallePedidoCreate(DetallePedidoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_pedido": 1,
                "id_producto": 1,
                "cantidad": 2,
                "precio_unitario": 25.99
            }
        }
    )

class DetallePedido(DetallePedidoBase):
    id_detalle: int
    subtotal: float
    pedido: Pedido
    producto: Producto
    model_config = ConfigDict(from_attributes=True)

class CarritoBase(BaseModel):
    id_cliente: int = Field(gt=0, description="ID del cliente")
    estado: Optional[str] = Field(default="activo", pattern="^(activo|inactivo|completado)$")
    
    @field_validator('estado')
    @classmethod
    def validar_estado(cls, v):
        estados_validos = ['activo', 'inactivo', 'completado']
        if v and v not in estados_validos:
            raise ValueError(f'El estado debe ser uno de: {", ".join(estados_validos)}')
        return v or 'activo'

class CarritoCreate(CarritoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_cliente": 1,
                "estado": "activo"
            }
        }
    )

class Carrito(CarritoBase):
    id_carrito: int
    fecha_creacion: datetime
    cliente: Cliente
    model_config = ConfigDict(from_attributes=True)

class DetalleCarritoBase(BaseModel):
    id_carrito: int = Field(gt=0, description="ID del carrito")
    id_producto: int = Field(gt=0, description="ID del producto")
    cantidad: int = Field(gt=0, le=1000, description="Cantidad del producto")
    precio_unitario: float = Field(gt=0, le=999999.99, description="Precio unitario")
    subtotal: float = Field(ge=0, description="Subtotal calculado")
    
    @field_validator('cantidad')
    @classmethod
    def validar_cantidad(cls, v):
        if v <= 0:
            raise ValueError('La cantidad debe ser mayor a 0')
        if v > 1000:
            raise ValueError('La cantidad no puede exceder 1000 unidades')
        return v
    
    @field_validator('precio_unitario')
    @classmethod
    def validar_precio_unitario(cls, v):
        if v <= 0:
            raise ValueError('El precio unitario debe ser mayor a 0')
        if v > 999999.99:
            raise ValueError('El precio unitario no puede exceder 999,999.99')
        return round(v, 2)
    
    @field_validator('subtotal')
    @classmethod
    def validar_subtotal(cls, v, info):
        values = info.data
        # En Pydantic v1, values es un dict que puede no tener todos los campos
        cantidad = values.get('cantidad')
        precio_unitario = values.get('precio_unitario')
        
        if cantidad is not None and precio_unitario is not None:
            calculado = cantidad * precio_unitario
            if abs(v - calculado) > 0.01:  # Tolerancia para errores de punto flotante
                raise ValueError(f'El subtotal debe ser igual a cantidad × precio_unitario ({calculado:.2f})')
        
        if v is not None and v < 0:
            raise ValueError('El subtotal no puede ser negativo')
        
        return round(v, 2) if v is not None else v

class DetalleCarritoCreate(DetalleCarritoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_carrito": 1,
                "id_producto": 1,
                "cantidad": 2,
                "precio_unitario": 25.99,
                "subtotal": 51.98
            }
        }
    )

class DetalleCarrito(DetalleCarritoBase):
    id_detalle_carrito: int
    subtotal: float
    carrito: Carrito
    producto: Producto
    model_config = ConfigDict(from_attributes=True)

class AuditLogBase(BaseModel):
    tabla_nombre: str
    registro_id: int
    accion: str
    usuario_id: Optional[int] = None
    usuario_email: Optional[str] = None
    ip_address: Optional[str] = None
    endpoint: Optional[str] = None
    fecha_accion: datetime

class AuditLog(AuditLogBase):
    id_audit: int
    datos_anteriores: Optional[dict] = None
    datos_nuevos: Optional[dict] = None
    cambios: Optional[dict] = None
    metadatos_extra: Optional[dict] = None
    
    model_config = ConfigDict(from_attributes=True)