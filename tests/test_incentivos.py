import re

import pytest
from fastapi.testclient import TestClient

from app import archivos, db
from app.errores import ErrorDominio, NoAutorizado
from app.modules.compromisos import service as compromisos
from app.modules.incentivos import service as incentivos
from app.modules.perfiles import service as perfiles
from tests.conftest import aportar, entrar, nueva_necesidad, primera_tarea

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _cumplido(tarea_id, persona, admin):
    cid = aportar(tarea_id, persona, admin)
    compromisos.declarar_cumplido(cid, persona["id"], "cumplido")
    compromisos.confirmar_cumplimiento(cid, admin["id"], "cumplido")
    return cid


def _gracias(iniciativa, admin, persona, compromiso_id=1):
    return incentivos.registrar_reconocimiento(
        compromiso_id,
        admin["id"],
        persona["id"],
        iniciativa,
        "Gracias por venir",
        "Sembramos 40 plantas",
    )


def test_registrar_y_ver_bitacora_propia(iniciativa, admin_iniciativa, persona):
    _gracias(iniciativa, admin_iniciativa, persona)
    entradas = incentivos.bitacora(usuario_id=persona["id"], visor_id=persona["id"])
    assert entradas[0]["efecto"] == "Sembramos 40 plantas"
    assert set(entradas[0]) >= {"nota_gratitud", "efecto", "relato_persona", "creado"}
    assert not any(k in entradas[0] for k in ("puntos", "puntaje", "nivel", "total"))


def test_bitacora_privada_no_se_muestra_a_otras(
    iniciativa, admin_iniciativa, persona, otra_persona
):
    _gracias(iniciativa, admin_iniciativa, persona)
    assert incentivos.bitacora(usuario_id=persona["id"], visor_id=otra_persona["id"]) is None


def test_bitacora_publica_se_muestra(iniciativa, admin_iniciativa, persona, otra_persona):
    perfiles.actualizar_perfil(
        persona["id"], {"nombre_publico": "Ana", "bitacora_visibilidad": "publica"}
    )
    _gracias(iniciativa, admin_iniciativa, persona)
    assert len(incentivos.bitacora(usuario_id=persona["id"], visor_id=otra_persona["id"])) == 1


def test_bitacora_de_iniciativa_no_nombra_a_quien_la_tiene_privada(
    iniciativa, admin_iniciativa, persona
):
    _gracias(iniciativa, admin_iniciativa, persona)
    incentivos.agregar_relato(
        1, persona["id"], "Aprendí a trasplantar.", "Trasplantar sin dañar la raíz"
    )
    entrada = incentivos.bitacora(iniciativa_id=iniciativa)[0]
    assert entrada["nombre_publico"] == "Una persona de la comunidad"
    assert entrada["relato_persona"] is None and entrada["aprendizaje"] is None


def test_lo_que_aprendi_queda_en_la_bitacora_propia(iniciativa, admin_iniciativa, persona):
    rid = _gracias(iniciativa, admin_iniciativa, persona)
    incentivos.agregar_relato(rid, persona["id"], None, "Hacer compost en capas")
    entrada = incentivos.bitacora(usuario_id=persona["id"], visor_id=persona["id"])[0]
    assert entrada["aprendizaje"] == "Hacer compost en capas"


def test_solo_la_receptora_escribe_su_relato(iniciativa, admin_iniciativa, persona, otra_persona):
    rid = _gracias(iniciativa, admin_iniciativa, persona)
    with pytest.raises(NoAutorizado):
        incentivos.agregar_relato(rid, otra_persona["id"], "No es mío")


def test_gracias_vacias_falla(iniciativa, admin_iniciativa, persona):
    with pytest.raises(ErrorDominio):
        incentivos.registrar_reconocimiento(
            1, admin_iniciativa["id"], persona["id"], iniciativa, "", ""
        )


def test_gracias_dos_veces_falla(iniciativa, admin_iniciativa, persona):
    _gracias(iniciativa, admin_iniciativa, persona)
    with pytest.raises(ErrorDominio):
        _gracias(iniciativa, admin_iniciativa, persona)


def test_solo_admin_da_las_gracias(iniciativa, persona, otra_persona):
    with pytest.raises(NoAutorizado):
        _gracias(iniciativa, otra_persona, persona)


# --- Constancias (H-4, K-27) -------------------------------------------------------------


def test_constancia_llega_a_la_galeria_si_hay_formato(
    iniciativa, admin_iniciativa, tarea_id, persona
):
    incentivos.subir_formato(admin_iniciativa["id"], iniciativa, PNG)
    cid = _cumplido(tarea_id, persona, admin_iniciativa)
    c = incentivos.constancia_de_compromiso(cid)
    assert c and c["usuario_id"] == persona["id"] and c["visible"] == 0
    assert c["tarea_titulo"] == "Jornada de siembra"
    assert not any(k in c for k in ("horas", "minutos", "total", "numero"))


def test_sin_formato_no_hay_constancia(tarea_id, persona, admin_iniciativa):
    cid = _cumplido(tarea_id, persona, admin_iniciativa)
    assert incentivos.constancia_de_compromiso(cid) is None


def test_formato_de_la_necesidad_prevalece(
    iniciativa, admin_iniciativa, necesidad, tarea_id, persona
):
    general = incentivos.subir_formato(admin_iniciativa["id"], iniciativa, PNG)
    propio = incentivos.subir_formato(admin_iniciativa["id"], iniciativa, PNG, necesidad)
    cid = _cumplido(tarea_id, persona, admin_iniciativa)
    assert incentivos.constancia_de_compromiso(cid)["formato_id"] == propio != general


def test_solo_admin_sube_formato(iniciativa, persona):
    from app.errores import NoAutorizado as NA

    with pytest.raises(NA):
        incentivos.subir_formato(persona["id"], iniciativa, PNG)


def test_constancia_privada_hasta_que_la_titular_la_muestra(
    iniciativa, admin_iniciativa, tarea_id, persona, otra_persona
):
    from app.errores import NoEncontrado

    incentivos.subir_formato(admin_iniciativa["id"], iniciativa, PNG)
    c = incentivos.constancia_de_compromiso(_cumplido(tarea_id, persona, admin_iniciativa))
    assert incentivos.ver_constancia(c["id"], persona["id"])["es_titular"]
    with pytest.raises(NoEncontrado):
        incentivos.ver_constancia(c["id"], otra_persona["id"])
    with pytest.raises(NoEncontrado):
        incentivos.cambiar_visibilidad(otra_persona["id"], "constancia", c["id"], True)
    incentivos.cambiar_visibilidad(persona["id"], "constancia", c["id"], True)
    assert incentivos.ver_constancia(c["id"], otra_persona["id"])["nombre"] == "Ana"
    assert [p["tipo"] for p in incentivos.galeria(persona["id"], otra_persona["id"])] == [
        "constancia"
    ]


# --- Diario y árbol (K-47, K-49) ---------------------------------------------------------


def test_diario_privado_por_defecto(persona, otra_persona):
    incentivos.crear_entrada_diario(persona["id"], "Aprendí a hacer compost", "huerta_comunitaria")
    assert len(incentivos.galeria(persona["id"], persona["id"])) == 1
    assert incentivos.galeria(persona["id"], otra_persona["id"]) == []


def test_foto_con_personas_sin_acuerdo_no_se_muestra(persona):
    with pytest.raises(ErrorDominio, match="están de acuerdo"):
        incentivos.crear_entrada_diario(persona["id"], "Minga", None, PNG, True, False, True)
    eid = incentivos.crear_entrada_diario(persona["id"], "Minga", None, PNG, True, False, False)
    with pytest.raises(ErrorDominio):
        incentivos.cambiar_visibilidad(persona["id"], "diario", eid, True)


def test_foto_del_diario_solo_si_es_visible(app, client, persona, otra_persona):
    eid = incentivos.crear_entrada_diario(persona["id"], "Las pacas", None, PNG)
    aid = incentivos.galeria(persona["id"], persona["id"])[0]["archivo_id"]
    otra = TestClient(app)
    entrar(otra, otra_persona["email"])
    assert otra.get(f"/archivos/{aid}").status_code == 404
    incentivos.cambiar_visibilidad(persona["id"], "diario", eid, True)
    assert otra.get(f"/archivos/{aid}").status_code == 200


def test_borrar_entrada_borra_su_foto(persona):
    eid = incentivos.crear_entrada_diario(persona["id"], "Las pacas", None, PNG)
    aid = incentivos.galeria(persona["id"], persona["id"])[0]["archivo_id"]
    incentivos.borrar_entrada_diario(persona["id"], eid)
    assert db.uno("SELECT 1 AS si FROM archivo WHERE id = ?", (aid,)) is None


def test_arbol_tamano_fijo(persona):
    """Tensión 1: una hoja por enfoque, nunca por aporte; el tamaño no crece."""
    vacio = incentivos.arbol(persona["id"], persona["id"])
    for _ in range(5):
        incentivos.crear_entrada_diario(persona["id"], "Otra jornada", "huerta_comunitaria")
    uno = incentivos.arbol(persona["id"], persona["id"])
    incentivos.crear_entrada_diario(persona["id"], "Siembra nativa", "microbosque")
    dos = incentivos.arbol(persona["id"], persona["id"])
    assert vacio.count("<ellipse") == 0 and uno.count("<ellipse") == 1
    assert dos.count("<ellipse") == 2
    for svg in (vacio, uno, dos):
        assert 'viewBox="0 0 240 200"' in svg


def test_sin_conteos(app, client, persona):
    for i in range(3):
        incentivos.crear_entrada_diario(persona["id"], f"Jornada {i}", "huerta_comunitaria")
    entrar(client, persona["email"])
    html = client.get("/galeria").text
    assert not re.search(r"\b3 (entradas|aportes|piezas)\b", html)
    assert "puntos" not in html.lower() and "nivel" not in html.lower()


def test_cerrar_cuenta_borra_diario_y_fotos(app, persona):
    from app import cuenta
    from tests.conftest import CLAVE

    incentivos.crear_entrada_diario(persona["id"], "Las pacas", None, PNG)
    cuenta.cerrar(persona["id"], CLAVE)
    assert incentivos.galeria(persona["id"], persona["id"]) == []
    assert archivos.de_usuario(persona["id"]) == []


# --- Espacios y cuestionario (H-5, K-44) -------------------------------------------------


def test_espacios_sin_umbral(persona, otra_persona):
    espacio = incentivos.espacios(persona["id"])[0]
    with pytest.raises(NoAutorizado):
        incentivos.publicar_en_espacio(persona["id"], espacio["id"], "Hola")
    incentivos.unirse(persona["id"], espacio["id"])  # sin aportes previos
    incentivos.publicar_en_espacio(persona["id"], espacio["id"], "¿Quién sabe de lombricompost?")
    vista = incentivos.ver_espacio(espacio["id"], otra_persona["id"])
    assert vista["publicaciones"][0]["autora"] == "Ana"
    assert "miembros" not in vista and not any("total" in k for k in vista)


def test_publicacion_oculta_por_terna(persona, otra_persona):
    from app.modules.gobernanza import service as gobernanza
    from tests.conftest import decidir_por_terna

    eid = incentivos.espacios(None)[0]["id"]
    incentivos.unirse(persona["id"], eid)
    pid = incentivos.publicar_en_espacio(persona["id"], eid, "Vendo semillas a 5000")
    rid = gobernanza.reportar(otra_persona["id"], "publicacion", pid, "Está vendiendo")
    decidir_por_terna(rid, "ocultar", "Aquí nada se vende")
    assert incentivos.ver_espacio(eid, None)["publicaciones"] == []


def test_cuestionario_anonimo_y_minimo_5(iniciativa, admin_iniciativa):
    from tests.conftest import nueva_persona, tarea

    nid = nueva_necesidad(iniciativa, admin_iniciativa, tareas=[tarea("Regar", cupo=6)])
    tid = primera_tarea(nid)
    personas = [nueva_persona(f"q{i}@unal.edu.co", f"Q{i}") for i in range(5)]
    for i, p in enumerate(personas):
        cid = _cumplido(tid, p, admin_iniciativa)
        compromisos.responder_cuestionario(cid, p["id"], "mucho", "si", f"Comentario {i}")
        if i == 0:
            with pytest.raises(ErrorDominio, match="Ya respondiste"):
                compromisos.responder_cuestionario(cid, p["id"], "poco", "no", None)
        if i < 4:
            assert incentivos.resumen_cuestionarios(iniciativa) is None
    resumen = incentivos.resumen_cuestionarios(iniciativa)
    assert resumen["satisfaccion"][0] == ("Me sentí muy bien", 100)
    columnas = {c["name"] for c in db.todos("PRAGMA table_info(cuestionario_respuesta)")}
    assert not columnas & {"usuario_id", "compromiso_id", "autor_id"}
    assert all(
        len(f["creado"]) == 10 for f in db.todos("SELECT creado FROM cuestionario_respuesta")
    )


def test_cuestionario_solo_quien_aporto_y_cumplido(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    with pytest.raises(ErrorDominio, match="cumplido"):
        compromisos.responder_cuestionario(cid, persona["id"], "mucho", "si", None)
    compromisos.declarar_cumplido(cid, persona["id"], "cumplido")
    compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "cumplido")
    with pytest.raises(NoAutorizado):
        compromisos.responder_cuestionario(cid, admin_iniciativa["id"], "mucho", "si", None)
