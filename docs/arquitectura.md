# Arquitectura

API de una pastelería que vende lo que tiene en vitrina y lo que hornea por encargo. FastAPI, SQLAlchemy 2 y PostgreSQL. El contrato está en [`backend_tienda/openapi.json`](../backend_tienda/openapi.json).

## Módulos

Un paquete por dominio, cada uno con sus tablas (`modelos`), lo que entra y sale (`esquemas`), las lecturas (`consultas`), las reglas y las rutas. Un dominio solo conoce a los que tiene debajo; lo comprueba `lint-imports`.

```mermaid
flowchart TD
  main["main: monta la app"] --> auditoria & pedidos
  auditoria --> usuarios
  pedidos --> pagos & agenda & carritos
  carritos --> catalogo
  agenda --> usuarios
  catalogo --> usuarios
  pedidos --> clientes --> usuarios --> nucleo
  pagos --> nucleo
```

| Módulo | Qué decide |
|---|---|
| `nucleo` | Configuración, conexión, errores, correo, paginación |
| `usuarios` | Cuentas, sesión, código por correo, límites de intentos |
| `clientes` | Registro, perfil y direcciones |
| `catalogo` | Categorías, productos, existencias y fotos |
| `carritos` | Qué y cuánto; nunca el precio |
| `agenda` | Días y franjas de entrega, días cerrados |
| `pagos` | Hablar con PayPal (o su simulación) y anotar cobros |
| `pedidos` | La compra: reserva, estados, cobro, tablero del día |
| `auditoria` | Leer lo que anotan los triggers |

## La compra

```mermaid
sequenceDiagram
  participant N as Navegador
  participant A as API
  participant B as PostgreSQL
  participant P as PayPal
  N->>A: POST /pedidos (clave, líneas, total visto)
  A->>B: bloquea los productos, comprueba y descuenta
  A-->>N: pendiente, reservado 30 minutos
  N->>A: POST /pedidos/{codigo}/paypal
  A->>P: crea la orden con el total del pedido
  N->>P: quien compra la aprueba
  N->>A: POST /pedidos/{codigo}/paypal/captura
  A->>B: bloquea el pedido
  A->>P: captura
  A->>B: anota el cobro y confirma
  A-->>N: confirmado
```

- **Reservar antes de cobrar.** Nadie paga algo que ya no queda. Si se paga al recibir, el pedido nace confirmado.
- **La reserva son las líneas del pedido.** `reserva_expira` dice hasta cuándo valen. Una tabla de reservas repetiría esas mismas líneas.
- **El liberador** cancela cada minuto lo que venció y devuelve las existencias. Corre en cada proceso; `SKIP LOCKED` evita que dos cojan el mismo pedido, y uno que falla se aparta para no frenar a los demás.
- **Nadie cancela a ciegas.** Antes de cancelar o confirmar a mano un pedido con el pago a medias se le pregunta a PayPal, por si cobró y la respuesta se perdió; también si el pago estaba en revisión. Si cobró, el pedido sigue adelante o queda por devolver. Si no contesta, se espera; una captura sin respuesta (`pagos.sin_respuesta`) no se da por perdida hasta diez minutos después. A las seis horas sin saberlo, lo mira la tienda.
- **No cobrar dos veces.** El pedido queda bloqueado durante la captura, la petición a PayPal lleva clave de idempotencia y un índice único impide dos pagos cobrados en un pedido. Una captura lenta ocupa una conexión mientras PayPal responde; quien repite la petición recibe un 409 `en_curso` en vez de quedarse esperando con otra (`NOWAIT`), y hay un tope de intentos por red.
- **Doble clic.** El navegador manda una `clave` por compra; repetirla devuelve el mismo pedido. Las compras con la misma clave o de la misma persona van de una en una.
- **Orden de los bloqueos.** Clave, persona, productos por id y franja, siempre igual, para que dos compras no se esperen entre sí.
- **Un «no» se confirma.** Si PayPal rechaza la captura por un motivo que no está en la lista conocida, o dice que la orden no existe, se consulta la orden antes de dar el pago por no cobrado. Que PayPal ya no la encuentre solo vale como «no» si nunca se pidió cobrarla.
- **Lo dudoso se para.** Un pago retenido, devuelto en parte o que no cuadra deja el pedido `pendiente` y sin caducidad, señalado en el tablero para que lo mire la tienda. Al cancelar algo ya pagado, el tablero avisa de que hay dinero por devolver; se devuelve en PayPal a mano y se apunta en el pedido.

Vitrina y encargo se distinguen por `dias_antelacion`: con 0, vender descuenta existencias; con más, lo que limita es la antelación y el cupo de cada franja.

```mermaid
stateDiagram-v2
  [*] --> pendiente: paga en línea
  [*] --> confirmado: paga al recibir
  pendiente --> confirmado: cobrado
  pendiente --> cancelado: vence o se cancela
  confirmado --> en_preparacion
  confirmado --> listo
  en_preparacion --> listo
  listo --> en_camino: a domicilio
  listo --> entregado
  en_camino --> entregado
```

La tienda puede deshacer un paso y cancelar cualquier pedido que no esté entregado.

## Datos

```mermaid
erDiagram
  usuarios ||--o| clientes : ""
  usuarios ||--o| pines : ""
  usuarios ||--o{ lineas_carrito : ""
  clientes ||--o{ direcciones : ""
  clientes |o--o{ pedidos : ""
  categorias ||--o{ productos : ""
  productos ||--o{ lineas_carrito : ""
  productos ||--o{ lineas_pedido : ""
  pedidos ||--|{ lineas_pedido : ""
  pedidos ||--o{ historial_pedidos : ""
  pedidos ||--o{ pagos : ""
  usuarios { int id_usuario PK
    varchar correo "único sin mirar mayúsculas"
    varchar contraseña "nula hasta confirmar"
    varchar rol
    bool verificado
    timestamptz sesiones_desde }
  pines { int id_usuario PK
    varchar huella "HMAC, no el PIN"
    timestamptz expira
    int fallos }
  clientes { int id_cliente PK
    int id_usuario UK
    varchar nombre
    varchar telefono }
  direcciones { int id_direccion PK
    varchar direccion
    bool principal "una por cliente" }
  categorias { int id_categoria PK
    bool activa }
  productos { int id_producto PK
    numeric precio
    int existencias "nunca negativas"
    int dias_antelacion "0 es de vitrina"
    smallint_array imagen_anchos }
  lineas_carrito { int id_usuario PK
    int id_producto PK
    int cantidad }
  pedidos { int id_pedido PK
    varchar codigo UK "la llave para seguirlo"
    uuid clave UK "idempotencia"
    varchar estado
    varchar modalidad
    date entrega_fecha
    time entrega_desde
    char moneda
    numeric total "subtotal + envío"
    timestamptz reserva_expira }
  lineas_pedido { int id_linea PK
    varchar nombre "copia"
    numeric precio_unitario "copia"
    numeric subtotal "calculado por la base" }
  historial_pedidos { int id_cambio PK
    varchar estado
    timestamptz fecha
    int id_usuario "quién" }
  pagos { int id_pago PK
    varchar estado
    numeric monto
    varchar orden UK
    varchar captura UK
    timestamptz sin_respuesta "captura en duda" }
```

Aparte: `cierres` (días sueltos sin entregas), `intentos` (límites por origen) y `audit_log`.

- **El pedido es una copia.** Contacto, dirección, nombre y precio se congelan. Borrar la cuenta no borra sus ventas (`ON DELETE SET NULL`).
- **Dinero** en `NUMERIC(12,2)` junto a su moneda. **Fechas** en `timestamptz`; el día y la hora de entrega son la hora de pared de la tienda y no llevan zona.
- **Índices** según las consultas: pedidos por cliente, por estado, por correo, por entrega y por reserva viva; auditoría por registro, por usuario y por fecha.

## Seguridad

- **Una cuenta es de quien recibe el correo.** Registrarse y recuperar la contraseña son lo mismo: un código de un solo uso, y quien lo escribe elige la contraseña. La API responde igual exista o no la cuenta.
- **Los límites van por origen y cuenta**, no solo por cuenta: fallar con el correo de otra persona no la deja fuera ni le anula su código.
- **Los correos no llevan nada escrito por quien compra**: la dirección pudo ponerla cualquiera.
- **Los tokens se revocan** al cambiar la contraseña, y el rol se lee de la base en cada petición.
- **Seguir un pedido** solo pide su código (60 bits). Sin entrar en la cuenta no se ven los datos de contacto.

## Auditoría

Cuentas, clientes, direcciones, catálogo, pedidos y pagos tienen un trigger que escribe en `audit_log`, así que recoge también lo que se cambie fuera de la API. Los pasos de un pedido están en su historial. Quién y desde dónde viaja en variables de la transacción (`set_config`), que pone `nucleo/autoria.py` antes de la primera escritura. La contraseña no se guarda.
