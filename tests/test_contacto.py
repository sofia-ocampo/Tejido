import pytest

from app import db
from app.errores import ErrorDominio
from app.modules.contacto import service as contacto


def test_revelar_muestra_solo_a_la_otra_parte(persona, otra_persona):
    contacto.guardar_dato(persona["id"], "Teléfono", "300 000 0000")
    contacto.guardar_dato(otra_persona["id"], "Correo", "beto@unal.edu.co")
    contacto.revelar(7, persona["id"], otra_persona["id"], contacto.calcular_visible_hasta(None))
    vistos = contacto.contactos_visibles(7, persona["id"])
    assert [v["datos"][0]["valor"] for v in vistos] == ["beto@unal.edu.co"]
    assert contacto.contactos_visibles(8, persona["id"]) == []


def test_sin_revelacion_no_hay_contacto(persona, otra_persona):
    contacto.guardar_dato(otra_persona["id"], "Correo", "beto@unal.edu.co")
    assert contacto.contactos_visibles(7, persona["id"]) == []


def test_cerrar_oculta_el_contacto(persona, otra_persona):
    contacto.revelar(7, persona["id"], otra_persona["id"], contacto.calcular_visible_hasta(None))
    contacto.cerrar(7)
    assert contacto.contactos_visibles(7, persona["id"]) == []


def test_contacto_vencido_no_se_muestra(persona, otra_persona):
    contacto.revelar(7, persona["id"], otra_persona["id"], contacto.calcular_visible_hasta(None))
    db.ejecutar("UPDATE contacto_revelacion SET visible_hasta = '2000-01-01T00:00:00+00:00'")
    assert contacto.contactos_visibles(7, persona["id"]) == []


def test_visible_hasta_es_ventana_mas_14_dias():
    assert contacto.calcular_visible_hasta("2099-01-01T10:00").startswith("2099-01-15")


def test_maximo_de_canales(persona):
    for i in range(5):
        contacto.guardar_dato(persona["id"], f"Canal {i}", "dato")
    with pytest.raises(ErrorDominio):
        contacto.guardar_dato(persona["id"], "Sexto", "dato")
    contacto.guardar_dato(persona["id"], "Canal 0", "actualizado")  # editar sí se puede


def test_revelar_a_si_misma_falla(persona):
    with pytest.raises(ErrorDominio):
        contacto.revelar(7, persona["id"], persona["id"], contacto.calcular_visible_hasta(None))
