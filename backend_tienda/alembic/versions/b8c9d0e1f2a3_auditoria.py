"""auditoria: el trigger anota quién y desde dónde con el contexto de la transacción

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2

"""

from alembic import op

revision = "b8c9d0e1f2a3"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None

CLAVES = {
    "usuarios": "id_usuario",
    "clientes": "id_cliente",
    "direcciones": "id_direccion",
    "categorias": "id_categoria",
    "productos": "id_producto",
    "pedidos": "id_pedido",
    "pagos": "id_pago",
}


def upgrade() -> None:
    op.execute(
        """
        DROP TRIGGER sin_secretos ON audit_log;
        DROP FUNCTION audit_log_sin_secretos();
        DROP FUNCTION audit_trigger_function();
        DROP INDEX ix_audit_log_accion, ix_audit_log_fecha_accion, ix_audit_log_id_audit, ix_audit_log_registro_id,
            ix_audit_log_tabla_nombre, ix_audit_log_usuario_id;
        ALTER TABLE audit_log DROP metadata, ALTER fecha_accion TYPE timestamptz;
        CREATE INDEX ix_audit_log_fecha ON audit_log (fecha_accion DESC, id_audit DESC);
        CREATE INDEX ix_audit_log_registro ON audit_log (tabla_nombre, registro_id, fecha_accion DESC);
        CREATE INDEX ix_audit_log_usuario ON audit_log (usuario_id, fecha_accion DESC);

        CREATE FUNCTION auditar() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            antes jsonb := CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) - 'contraseña' END;
            despues jsonb := CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) - 'contraseña' END;
            cambiado jsonb;
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                SELECT jsonb_object_agg(key, value) INTO cambiado
                    FROM jsonb_each(despues) WHERE value IS DISTINCT FROM antes -> key;
                -- Un cambio de contraseña se anota sin decir cuál
                IF cambiado IS NULL AND NOT (to_jsonb(OLD) IS DISTINCT FROM to_jsonb(NEW)) THEN
                    RETURN NULL;
                END IF;
            END IF;
            INSERT INTO audit_log (tabla_nombre, registro_id, accion, datos_anteriores, datos_nuevos, cambios,
                usuario_id, usuario_email, ip_address, endpoint, fecha_accion)
            VALUES (TG_TABLE_NAME, (coalesce(despues, antes) ->> TG_ARGV[0])::integer, TG_OP, antes, despues, cambiado,
                nullif(current_setting('app.usuario_id', true), '')::integer,
                nullif(current_setting('app.usuario_email', true), ''),
                nullif(current_setting('app.ip', true), ''),
                nullif(current_setting('app.endpoint', true), ''),
                clock_timestamp());
            RETURN NULL;
        END;
        $$;
        """
    )
    for tabla, clave in CLAVES.items():
        op.execute(
            f"CREATE TRIGGER auditar AFTER INSERT OR UPDATE OR DELETE ON {tabla} "
            f"FOR EACH ROW EXECUTE FUNCTION auditar('{clave}')"
        )


def downgrade() -> None:
    raise NotImplementedError("Depende de las tablas nuevas: para volver, restaura una copia")
