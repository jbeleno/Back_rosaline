"""
Credenciales generadas con passlib 1.7.4 (bcrypt) y python-jose 3.3.0: las cuentas
guardadas y las sesiones abiertas tienen que seguir validando.
"""

from app import auth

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
    assert auth.verify_password("password123", HASH_GUARDADO)
    assert not auth.verify_password("password124", HASH_GUARDADO)


def test_clave_de_mas_de_72_bytes_sigue_validando():
    assert len(CLAVE_LARGA.encode()) > 72
    assert auth.verify_password(CLAVE_LARGA, HASH_CLAVE_LARGA)
    assert auth.verify_password(CLAVE_LARGA, auth.hash_password(CLAVE_LARGA))


def test_token_emitido_sigue_validando(monkeypatch):
    monkeypatch.setattr(auth, "SECRET_KEY", SECRETO_DE_PRUEBA)

    payload = auth.verificar_token(TOKEN_EMITIDO)

    assert (payload["sub"], payload["id_usuario"], payload["rol"]) == ("a@b.co", 7, "admin")


def test_token_firmado_con_otro_secreto_se_rechaza(monkeypatch):
    monkeypatch.setattr(auth, "SECRET_KEY", "otro-secreto-otro-secreto-otro-secreto")

    assert auth.verificar_token(TOKEN_EMITIDO) is None
