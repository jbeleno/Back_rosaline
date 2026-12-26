from datetime import timedelta

from app.usuarios.claves import cifrar, coincide
from app.usuarios.tokens import emitir, leer


def test_cada_clave_cifrada_lleva_su_sal():
    primera, segunda = cifrar("misma-clave"), cifrar("misma-clave")

    assert primera != segunda
    assert coincide("misma-clave", primera)
    assert coincide("misma-clave", segunda)


def test_una_clave_distinta_no_coincide():
    assert not coincide("otra-clave", cifrar("misma-clave"))


def test_el_token_dice_quien_es():
    datos = leer(emitir(1, "test@example.com", "cliente"))

    assert datos is not None
    assert (datos["sub"], datos["id_usuario"], datos["rol"]) == ("test@example.com", 1, "cliente")
    assert "exp" in datos


def test_un_token_caducado_no_vale():
    assert leer(emitir(1, "test@example.com", "cliente", timedelta(seconds=-1))) is None


def test_un_token_inventado_no_vale():
    assert leer("esto-no-es-un-token") is None
