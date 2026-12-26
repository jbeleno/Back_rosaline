"""pedidos: entrega con fecha, precios y contacto congelados, historial, pagos aparte y carrito sin copias

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1

"""

import sqlalchemy as sa
from alembic import op

revision = "a7b8c9d0e1f2"
down_revision = "f6a7b8c9d0e1"
branch_labels = None
depends_on = None

ESTADOS = {
    "pendiente": "pendiente",
    "Pago confirmado": "confirmado",
    "En preparación": "en_preparacion",
    "Listo para recoger": "listo",
    "En domicilio": "en_camino",
    "Entregado": "entregado",
}


def _traducir(columna: str) -> str:
    casos = " ".join(f"WHEN '{antes}' THEN '{ahora}'" for antes, ahora in ESTADOS.items())
    return f"CASE {columna} {casos} ELSE 'pendiente' END"


def upgrade() -> None:
    _catalogo()
    _carrito()
    _pedidos()
    _lineas()
    _historial()
    _pagos()
    op.create_table(
        "cierres",
        sa.Column("fecha", sa.Date(), primary_key=True),
        sa.Column("motivo", sa.String(120)),
    )


def _catalogo() -> None:
    op.execute(
        """
        DROP INDEX ix_categorias_estado, ix_categorias_id_categoria, ix_productos_estado, ix_productos_id_producto,
            idx_producto_categoria_estado;
        ALTER TABLE categorias DROP CONSTRAINT check_categoria_estado, ADD activa boolean;
        UPDATE categorias SET activa = coalesce(estado, 'activo') = 'activo';
        ALTER TABLE categorias DROP estado, ALTER activa SET NOT NULL;

        ALTER TABLE productos RENAME cantidad TO existencias;
        ALTER TABLE productos RENAME CONSTRAINT check_cantidad_no_negativa TO check_existencias_no_negativas;
        ALTER TABLE productos DROP CONSTRAINT check_producto_estado, ADD activo boolean,
            ADD dias_antelacion integer NOT NULL DEFAULT 0, ADD imagen_anchos smallint[],
            ALTER precio TYPE numeric(12, 2), ALTER imagen_url TYPE varchar(500),
            ADD CONSTRAINT check_dias_antelacion CHECK (dias_antelacion BETWEEN 0 AND 30);
        UPDATE productos SET activo = coalesce(estado, 'activo') = 'activo';
        ALTER TABLE productos DROP estado, ALTER activo SET NOT NULL, ALTER dias_antelacion DROP DEFAULT;
        """
    )


def _carrito() -> None:
    op.create_table(
        "lineas_carrito",
        sa.Column("id_usuario", sa.Integer(), sa.ForeignKey("usuarios.id_usuario", ondelete="CASCADE")),
        sa.Column("id_producto", sa.Integer(), sa.ForeignKey("productos.id_producto", ondelete="CASCADE")),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id_usuario", "id_producto"),
        sa.CheckConstraint("cantidad BETWEEN 1 AND 100", name="check_linea_carrito_cantidad"),
    )
    op.create_index("ix_lineas_carrito_id_producto", "lineas_carrito", ["id_producto"])
    # Solo sigue vivo el último carrito abierto de cada cliente; los demás quedan en la auditoría
    op.execute(
        """
        CREATE TEMP TABLE carrito_vivo ON COMMIT DROP AS
            SELECT DISTINCT ON (id_cliente) id_carrito, id_cliente FROM carrito
            WHERE estado = 'activo' ORDER BY id_cliente, id_carrito DESC;

        INSERT INTO lineas_carrito (id_usuario, id_producto, cantidad)
            SELECT c.id_usuario, d.id_producto, least(sum(d.cantidad), 100)
            FROM carrito_vivo v
            JOIN clientes c USING (id_cliente)
            JOIN detalle_carrito d USING (id_carrito)
            GROUP BY c.id_usuario, d.id_producto;

        INSERT INTO audit_log (tabla_nombre, registro_id, accion, datos_anteriores, fecha_accion)
            SELECT 'carrito', k.id_carrito, 'DELETE',
                to_jsonb(k) || jsonb_build_object('lineas', coalesce(
                    (SELECT jsonb_agg(to_jsonb(d)) FROM detalle_carrito d WHERE d.id_carrito = k.id_carrito), '[]'
                )),
                now()
            FROM carrito k WHERE NOT EXISTS (SELECT 1 FROM carrito_vivo v WHERE v.id_carrito = k.id_carrito);

        DROP TABLE detalle_carrito, carrito;
        """
    )


def _pedidos() -> None:
    op.execute(
        f"""
        DROP INDEX idx_pedido_cliente_estado, idx_pedido_fecha_estado, ix_pedidos_estado, ix_pedidos_fecha_pedido,
            ix_pedidos_id_cliente, ix_pedidos_id_pedido;
        ALTER TABLE pedidos DROP CONSTRAINT check_pedido_estado, DROP CONSTRAINT check_metodo_pago,
            DROP CONSTRAINT pedidos_id_cliente_fkey;
        ALTER TABLE pedidos RENAME direccion_envio TO direccion;
        ALTER TABLE pedidos
            ADD codigo varchar(12), ADD clave uuid, ADD nombre varchar(511), ADD correo varchar(255),
            ADD telefono varchar(20), ADD nota varchar(300), ADD modalidad varchar(10), ADD indicaciones varchar(255),
            ADD entrega_fecha date, ADD entrega_desde time, ADD entrega_hasta time, ADD moneda varchar(3),
            ADD subtotal numeric(12, 2), ADD costo_envio numeric(12, 2), ADD total numeric(12, 2),
            ADD reserva_expira timestamptz,
            ALTER id_cliente DROP NOT NULL, ALTER direccion DROP NOT NULL,
            ALTER fecha_pedido TYPE timestamptz USING coalesce(fecha_pedido AT TIME ZONE 'UTC', now());

        UPDATE pedidos p SET
            codigo = upper(left(replace(gen_random_uuid()::text, '-', ''), 12)),
            nombre = c.nombre || ' ' || c.apellido, correo = u.correo, telefono = c.telefono,
            modalidad = CASE WHEN p.estado = 'Listo para recoger' THEN 'recogida' ELSE 'domicilio' END,
            direccion = left(p.direccion, 500), moneda = 'USD', costo_envio = 0,
            -- La versión 1 dejaba pagar con PayPal un pedido que decía otra cosa
            metodo_pago = CASE WHEN p.paypal_order_id IS NULL THEN lower(coalesce(p.metodo_pago, 'PayPal'))
                ELSE 'paypal' END,
            estado = {_traducir("p.estado")}
        FROM clientes c JOIN usuarios u USING (id_usuario)
        WHERE c.id_cliente = p.id_cliente;
        -- Sin PayPal de por medio no hay pago que esperar: se cobra al recibirlo
        UPDATE pedidos SET estado = 'confirmado' WHERE estado = 'pendiente' AND metodo_pago <> 'paypal';

        UPDATE pedidos p SET subtotal = l.suma, total = l.suma
        FROM (SELECT x.id_pedido, coalesce(sum(d.cantidad * d.precio_unitario), 0) AS suma
              FROM pedidos x LEFT JOIN detalle_pedidos d USING (id_pedido) GROUP BY x.id_pedido) l
        WHERE l.id_pedido = p.id_pedido;

        ALTER TABLE pedidos
            ALTER codigo SET NOT NULL, ALTER nombre SET NOT NULL, ALTER modalidad SET NOT NULL,
            ALTER moneda SET NOT NULL, ALTER subtotal SET NOT NULL, ALTER costo_envio SET NOT NULL,
            ALTER total SET NOT NULL, ALTER estado SET NOT NULL, ALTER fecha_pedido SET NOT NULL,
            ALTER metodo_pago SET NOT NULL, ALTER metodo_pago TYPE varchar(10), ALTER direccion TYPE varchar(500),
            ADD CONSTRAINT pedidos_codigo_key UNIQUE (codigo),
            ADD CONSTRAINT pedidos_clave_key UNIQUE (clave),
            ADD CONSTRAINT pedidos_id_cliente_fkey FOREIGN KEY (id_cliente) REFERENCES clientes ON DELETE SET NULL,
            ADD CONSTRAINT check_pedido_estado CHECK (estado IN (
                'pendiente', 'confirmado', 'en_preparacion', 'listo', 'en_camino', 'entregado', 'cancelado')),
            ADD CONSTRAINT check_pedido_modalidad CHECK (modalidad IN ('recogida', 'domicilio')),
            ADD CONSTRAINT check_pedido_metodo_pago CHECK (metodo_pago IN ('paypal', 'efectivo', 'tarjeta')),
            ADD CONSTRAINT check_pedido_direccion CHECK (modalidad = 'recogida' OR direccion IS NOT NULL),
            ADD CONSTRAINT check_pedido_total CHECK (total = subtotal + costo_envio AND costo_envio >= 0),
            ADD CONSTRAINT check_pedido_reserva CHECK (reserva_expira IS NULL OR estado = 'pendiente');

        CREATE INDEX ix_pedidos_cliente_fecha ON pedidos (id_cliente, fecha_pedido DESC);
        CREATE INDEX ix_pedidos_correo ON pedidos (lower(correo));
        CREATE INDEX ix_pedidos_fecha ON pedidos (fecha_pedido DESC, id_pedido DESC);
        CREATE INDEX ix_pedidos_estado_fecha ON pedidos (estado, fecha_pedido DESC);
        CREATE INDEX ix_pedidos_entrega ON pedidos (entrega_fecha, entrega_desde);
        CREATE INDEX ix_pedidos_reserva ON pedidos (reserva_expira) WHERE reserva_expira IS NOT NULL;
        """
    )


def _lineas() -> None:
    op.execute(
        """
        ALTER TABLE detalle_pedidos RENAME TO lineas_pedido;
        ALTER TABLE lineas_pedido RENAME id_detalle TO id_linea;
        ALTER SEQUENCE detalle_pedidos_id_detalle_seq RENAME TO lineas_pedido_id_linea_seq;
        ALTER INDEX detalle_pedidos_pkey RENAME TO lineas_pedido_pkey;
        ALTER INDEX ix_detalle_pedidos_id_pedido RENAME TO ix_lineas_pedido_id_pedido;
        DROP INDEX ix_detalle_pedidos_id_detalle;
        CREATE INDEX ix_lineas_pedido_id_producto ON lineas_pedido (id_producto);
        ALTER TABLE lineas_pedido RENAME CONSTRAINT detalle_pedidos_id_pedido_fkey TO lineas_pedido_id_pedido_fkey;
        ALTER TABLE lineas_pedido RENAME CONSTRAINT detalle_pedidos_id_producto_fkey TO lineas_pedido_id_producto_fkey;
        ALTER TABLE lineas_pedido RENAME CONSTRAINT check_detalle_pedido_cantidad TO check_linea_pedido_cantidad;
        ALTER TABLE lineas_pedido RENAME CONSTRAINT check_detalle_pedido_precio TO check_linea_pedido_precio;
        ALTER TABLE lineas_pedido
            DROP CONSTRAINT check_detalle_pedido_cantidad_max, DROP subtotal,
            ALTER precio_unitario TYPE numeric(12, 2);
        ALTER TABLE lineas_pedido
            ADD subtotal numeric(12, 2) NOT NULL GENERATED ALWAYS AS (cantidad * precio_unitario) STORED,
            ADD nombre varchar(255), ADD descuenta_existencias boolean NOT NULL DEFAULT true;
        UPDATE lineas_pedido l SET nombre = p.nombre FROM productos p WHERE p.id_producto = l.id_producto;
        ALTER TABLE lineas_pedido ALTER nombre SET NOT NULL, ALTER descuenta_existencias DROP DEFAULT;
        """
    )


def _historial() -> None:
    op.create_table(
        "historial_pedidos",
        sa.Column("id_cambio", sa.Integer(), primary_key=True),
        sa.Column(
            "id_pedido", sa.Integer(), sa.ForeignKey("pedidos.id_pedido", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("fecha", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("id_usuario", sa.Integer(), sa.ForeignKey("usuarios.id_usuario", ondelete="SET NULL")),
        sa.Column("nota", sa.String(300)),
    )
    # De los pedidos anteriores solo se sabe su estado actual; la fecha es la del último cambio auditado
    op.execute(
        """
        INSERT INTO historial_pedidos (id_pedido, estado, fecha)
        SELECT p.id_pedido, p.estado, coalesce(
            (SELECT max(a.fecha_accion)::timestamptz FROM audit_log a
             WHERE a.registro_id = p.id_pedido AND a.tabla_nombre = 'pedidos' AND a.cambios ? 'estado'),
            p.fecha_pedido)
        FROM pedidos p ORDER BY p.id_pedido
        """
    )
    op.create_index("ix_historial_pedidos_id_pedido", "historial_pedidos", ["id_pedido"])


def _pagos() -> None:
    op.create_table(
        "pagos",
        sa.Column("id_pago", sa.Integer(), primary_key=True),
        sa.Column(
            "id_pedido", sa.Integer(), sa.ForeignKey("pedidos.id_pedido", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("metodo", sa.String(10), nullable=False),
        sa.Column("estado", sa.String(15), nullable=False),
        sa.Column("monto", sa.Numeric(12, 2), nullable=False),
        sa.Column("moneda", sa.String(3), nullable=False),
        sa.Column("orden", sa.String(64)),
        sa.Column("captura", sa.String(64)),
        sa.Column("sin_respuesta", sa.TIMESTAMP(timezone=True)),
        sa.Column("creado", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("actualizado", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.UniqueConstraint("orden", name="uq_pagos_orden"),
        sa.UniqueConstraint("captura", name="uq_pagos_captura"),
        sa.CheckConstraint("metodo IN ('paypal', 'efectivo', 'tarjeta')", name="check_pago_metodo"),
        sa.CheckConstraint(
            "estado IN ('creado', 'en_revision', 'cobrado', 'anulado', 'devuelto')", name="check_pago_estado"
        ),
        sa.CheckConstraint("monto >= 0", name="check_pago_monto"),
    )
    # Uno de PayPal que seguía «pendiente» no lo llegó a verificar nadie: que lo mire la tienda.
    # Los demás se cobraron antes de avanzar, y los de efectivo o tarjeta, al entregarlos.
    op.execute(
        """
        INSERT INTO pagos (id_pedido, metodo, estado, monto, moneda, orden, creado, actualizado)
        SELECT id_pedido, metodo_pago, CASE WHEN estado = 'pendiente' THEN 'en_revision' ELSE 'cobrado' END,
            total, moneda, paypal_order_id, fecha_pedido, fecha_pedido
        FROM pedidos WHERE metodo_pago = 'paypal' OR estado = 'entregado' ORDER BY id_pedido;
        ALTER TABLE pedidos DROP paypal_order_id;
        """
    )
    op.create_index("ix_pagos_id_pedido", "pagos", ["id_pedido"])
    op.create_index(
        "uq_pagos_cobrado_por_pedido",
        "pagos",
        ["id_pedido"],
        unique=True,
        postgresql_where=sa.text("estado = 'cobrado'"),
    )


def downgrade() -> None:
    raise NotImplementedError("Los precios y el contacto ya no se recalculan: para volver, restaura una copia")
