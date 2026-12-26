"""keep password hashes, PINs and attempt counters out of audit_log

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
"""
from typing import Sequence, Union

from alembic import op

revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SECRETOS = "ARRAY['contraseña', 'token_confirmacion', 'token_reset']"
CONTADORES = (
    "ARRAY['login_intentos', 'login_bloqueado_hasta', 'intentos_confirmacion', "
    "'intentos_reset', 'pin_fallos', 'pin_bloqueado_hasta']"
)


def upgrade() -> None:
    op.execute(f"""
        CREATE FUNCTION audit_log_sin_secretos() RETURNS TRIGGER AS $$
        BEGIN
            IF TG_OP = 'INSERT' AND NEW.tabla_nombre = 'usuarios' AND NEW.cambios - {CONTADORES} = '{{}}' THEN
                RETURN NULL;
            END IF;
            NEW.datos_anteriores := NEW.datos_anteriores - {SECRETOS};
            NEW.datos_nuevos := NEW.datos_nuevos - {SECRETOS};
            NEW.cambios := NEW.cambios - {SECRETOS};
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER sin_secretos BEFORE INSERT OR UPDATE ON audit_log
        FOR EACH ROW EXECUTE FUNCTION audit_log_sin_secretos();
    """)
    # Pasa por el trigger las filas que ya estaban guardadas
    op.execute("UPDATE audit_log SET tabla_nombre = tabla_nombre WHERE tabla_nombre = 'usuarios'")


def downgrade() -> None:
    op.execute("DROP TRIGGER sin_secretos ON audit_log")
    op.execute("DROP FUNCTION audit_log_sin_secretos()")
