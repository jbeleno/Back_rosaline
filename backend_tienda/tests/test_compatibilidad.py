"""
Credenciales generadas con passlib 1.7.4 (bcrypt) y python-jose 3.3.0: las cuentas
guardadas y las sesiones abiertas tienen que seguir validando.
"""

from pydantic import SecretStr

from app.nucleo.ajustes import ajustes
from app.usuarios import claves, tokens

HASH_GUARDADO = "$2b$12$b/mGjlb/AqHwYlJxMk4Lw.UPJXJkXpkNHqPKUSNr4CSEXNwjaIAmi"
CLAVE_LARGA = "clave-ñ" * 12
HASH_CLAVE_LARGA = "$2b$12$bEws4tNRrrntEG8T.DChNubiBpjiHBxuCpIKdTEBiGMNEsDsb90Em"
SECRETO_DE_PRUEBA = "probe-secret-probe-secret-probe-secret"
TOKEN_EMITIDO = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJzdWIiOiJhQGIuY28iLCJpZF91c3VhcmlvIjo3LCJyb2wiOiJhZG1pbiIsImV4cCI6NDk1MTg0ODE5Nn0."
    "rTMHyuh8joVoo8oz02D5cw3rYLVr6EbnzMhDPNQyYuI"
)


def test_hash_guardado_sigue_validando():
    assert claves.coincide("password123", HASH_GUARDADO)
    assert not claves.coincide("password124", HASH_GUARDADO)


def test_clave_de_mas_de_72_bytes_sigue_validando():
    assert len(CLAVE_LARGA.encode()) > 72
    assert claves.coincide(CLAVE_LARGA, HASH_CLAVE_LARGA)
    assert claves.coincide(CLAVE_LARGA, claves.cifrar(CLAVE_LARGA))


def test_token_emitido_sigue_validando(monkeypatch):
    monkeypatch.setattr(ajustes(), "secret_key", SecretStr(SECRETO_DE_PRUEBA))

    payload = tokens.leer(TOKEN_EMITIDO)

    assert (payload["sub"], payload["id_usuario"], payload["rol"]) == ("a@b.co", 7, "admin")


def test_token_firmado_con_otro_secreto_se_rechaza(monkeypatch):
    monkeypatch.setattr(ajustes(), "secret_key", SecretStr("otro-secreto-otro-secreto-otro-secreto"))

    assert tokens.leer(TOKEN_EMITIDO) is None
