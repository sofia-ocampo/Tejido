"""Preparación del servidor (D-066): acuerdos sin cuentas y semilla de la clase con clave propia."""

import pytest

from app import db, preparar
from app.modules.gobernanza import service as gobernanza
from app.modules.perfiles import service as perfiles
from app.modules.tablero import service as tablero
from app.modules.verificacion import service as verificacion


@pytest.fixture
def base_vacia(app):
    db.ejecutar("DELETE FROM aceptacion_acuerdo")
    db.ejecutar("DELETE FROM acuerdo_red")


def test_carga_acuerdos_una_vez_y_sin_cuentas(base_vacia):
    assert preparar.cargar_acuerdos() is True
    assert preparar.cargar_acuerdos() is False
    assert gobernanza.acuerdo_vigente()["version"] == 1
    assert "medicamentos" in gobernanza.acuerdo_vigente()["texto"]
    assert db.uno("SELECT COUNT(*) AS n FROM usuario")["n"] == 0


def test_sin_clave_no_hay_semilla(base_vacia, monkeypatch):
    monkeypatch.delenv("SEMILLA_CLAVE", raising=False)
    preparar.preparar()
    assert db.uno("SELECT COUNT(*) AS n FROM iniciativa")["n"] == 0


def test_clave_corta_se_rechaza(base_vacia, monkeypatch):
    monkeypatch.setenv("SEMILLA_CLAVE", "corta")
    with pytest.raises(SystemExit):
        preparar.preparar()


def test_semilla_de_la_clase(base_vacia, monkeypatch):
    monkeypatch.setenv("SEMILLA_CLAVE", "clave-del-equipo-2026")
    hecho = preparar.preparar()
    assert "iniciativas semilla de la clase" in hecho
    assert preparar.sembrar_clase("clave-del-equipo-2026") is False  # idempotente
    iniciativas = db.todos("SELECT id, nombre FROM iniciativa ORDER BY id")
    assert len(iniciativas) == 3
    estados = [verificacion.estado_iniciativa(i["id"]) for i in iniciativas]
    assert estados == ["confirmada", "confirmada", "sin_confirmar"]
    assert len(tablero.listar_necesidades({})[0]) == 4
    uid = perfiles.autenticar("semilla.huerta@talleria.co", "clave-del-equipo-2026")["id"]
    assert gobernanza.puede_participar(uid)
    assert db.uno("SELECT COUNT(*) AS n FROM formato_constancia")["n"] == 3
    # Una persona nueva ve las necesidades en el tablero.
    nueva = perfiles.registrar("ana@unal.edu.co", "clave-segura-1", "Ana")
    gobernanza.aceptar_acuerdo(nueva, 1)
    assert tablero.siguiente_para(nueva) is not None


def test_formato_png_es_imagen_valida():
    from app import archivos

    assert archivos.tipo_por_firma(preparar.formato_png(200, 120)) == "image/png"
