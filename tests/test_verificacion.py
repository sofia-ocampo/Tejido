import pytest
from fastapi.testclient import TestClient

from app import archivos
from app.errores import ErrorDominio, NoAutorizado
from app.modules.compromisos import service as compromisos
from app.modules.gobernanza import service as gobernanza
from app.modules.perfiles import service as perfiles
from app.modules.verificacion import service as verificacion
from tests.conftest import (
    aportar,
    crear_iniciativa,
    decidir_por_terna,
    entrar,
    nueva_necesidad,
    primera_tarea,
    verificar,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PROCESO = (
    "Sembramos en pacas desde 2019; nos reunimos los sábados y compostamos lo de la cafetería."
)


def _cumplido(tarea_id: int, persona: dict, admin: dict) -> int:
    cid = aportar(tarea_id, persona, admin)
    compromisos.declarar_cumplido(cid, persona["id"], "cumplido")
    compromisos.confirmar_cumplimiento(cid, admin["id"], "cumplido")
    return cid


def _resena(cid: int, persona: dict, confirma=True, permite=False, como="anonima") -> int:
    return compromisos.dejar_resena(
        cid, persona["id"], "Fue una jornada bien organizada.", confirma, permite, como
    )


def _proceso_y_foto(iid: int, admin: dict) -> None:
    verificacion.guardar_proceso(admin["id"], iid, PROCESO)
    verificacion.agregar_foto(admin["id"], iid, PNG, "Las pacas", False, False)


@pytest.fixture
def nueva(admin_iniciativa):
    """Iniciativa recién creada, sin confirmar, con una tarea de cupo 3."""
    iid = crear_iniciativa(admin_iniciativa, "Huerta Nueva")
    nid = nueva_necesidad(iid, admin_iniciativa, cupo=3)
    return iid, primera_tarea(nid)


def test_nueva_iniciativa_sin_confirmar_puede_publicar(nueva):
    iid, _ = nueva
    assert verificacion.estado_iniciativa(iid) == "sin_confirmar"
    assert verificacion.puede_publicar(iid)


def test_iniciativa_pausada_no_publica(iniciativa, admin_iniciativa):
    perfiles.cambiar_estado_iniciativa(admin_iniciativa["id"], iniciativa, "pausada")
    assert not verificacion.puede_publicar(iniciativa)


def test_confirmacion_por_pares(nueva, admin_iniciativa, persona, otra_persona):
    """K-58: proceso + foto + dos reseñas que confirman, de autoras distintas no miembros."""
    iid, tid = nueva
    _resena(_cumplido(tid, persona, admin_iniciativa), persona)
    _resena(_cumplido(tid, otra_persona, admin_iniciativa), otra_persona)
    req = verificacion.requisitos(iid)
    assert req["respaldo"] and not req["proceso"] and not req["fotos"]
    assert verificacion.estado_iniciativa(iid) == "sin_confirmar"
    _proceso_y_foto(iid, admin_iniciativa)
    assert verificacion.estado_iniciativa(iid) == "confirmada"


def test_una_autora_cuenta_una_vez(iniciativa, admin_iniciativa, persona):
    iid = crear_iniciativa(admin_iniciativa, "Huerta Nueva")
    _proceso_y_foto(iid, admin_iniciativa)
    for titulo in ("Uno", "Dos"):
        tid = primera_tarea(nueva_necesidad(iid, admin_iniciativa, titulo=titulo))
        _resena(_cumplido(tid, persona, admin_iniciativa), persona)
    assert verificacion.requisitos(iid)["resenas"] == 1
    assert verificacion.estado_iniciativa(iid) == "sin_confirmar"


def test_resena_que_no_confirma_no_cuenta(nueva, admin_iniciativa, persona, otra_persona):
    iid, tid = nueva
    _proceso_y_foto(iid, admin_iniciativa)
    _resena(_cumplido(tid, persona, admin_iniciativa), persona)
    _resena(_cumplido(tid, otra_persona, admin_iniciativa), otra_persona, confirma=False)
    assert verificacion.estado_iniciativa(iid) == "sin_confirmar"


def test_resena_sin_cumplido_falla(nueva, admin_iniciativa, persona):
    _, tid = nueva
    cid = aportar(tid, persona, admin_iniciativa)
    with pytest.raises(ErrorDominio, match="ambas partes"):
        _resena(cid, persona)


def test_solo_quien_aporto_resena_una_vez(nueva, admin_iniciativa, persona):
    _, tid = nueva
    cid = _cumplido(tid, persona, admin_iniciativa)
    with pytest.raises(NoAutorizado):
        compromisos.dejar_resena(cid, admin_iniciativa["id"], "Me reseño a mí", True, False, None)
    _resena(cid, persona)
    with pytest.raises(ErrorDominio, match="Ya dejaste"):
        _resena(cid, persona)


def test_resena_oculta_por_revision_no_cuenta(
    nueva, admin_iniciativa, persona, otra_persona, moderadora
):
    iid, tid = nueva
    _proceso_y_foto(iid, admin_iniciativa)
    rid = _resena(_cumplido(tid, persona, admin_iniciativa), persona)
    _resena(_cumplido(tid, otra_persona, admin_iniciativa), otra_persona)
    assert verificacion.esta_confirmada(iid)
    rep = gobernanza.reportar(admin_iniciativa["id"], "resena", rid, "No estuvo en la jornada")
    decidir_por_terna(rep, "ocultar", "Reseña sin respaldo")
    assert not verificacion.esta_confirmada(iid)


def test_publicar_resena_exige_permiso(nueva, admin_iniciativa, persona, otra_persona):
    iid, tid = nueva
    privada = _resena(_cumplido(tid, persona, admin_iniciativa), persona)
    con_permiso = _resena(
        _cumplido(tid, otra_persona, admin_iniciativa), otra_persona, permite=True, como="nombre"
    )
    with pytest.raises(ErrorDominio, match="permiso"):
        verificacion.publicar_resena(admin_iniciativa["id"], privada)
    with pytest.raises(NoAutorizado):
        verificacion.publicar_resena(persona["id"], con_permiso)
    verificacion.publicar_resena(admin_iniciativa["id"], con_permiso)
    assert [r["firma"] for r in verificacion.resenas_publicadas(iid)] == ["Beto"]
    verificacion.retirar_permiso(otra_persona["id"], con_permiso)
    assert verificacion.resenas_publicadas(iid) == []
    assert len(verificacion.resenas_para_iniciativa(admin_iniciativa["id"], iid)) == 2
    with pytest.raises(NoAutorizado):
        verificacion.resenas_para_iniciativa(persona["id"], iid)


def test_resena_anonima_y_edicion(nueva, admin_iniciativa, persona):
    iid, tid = nueva
    rid = _resena(_cumplido(tid, persona, admin_iniciativa), persona, permite=True)
    verificacion.publicar_resena(admin_iniciativa["id"], rid)
    assert verificacion.resenas_publicadas(iid)[0]["firma"] == "Una persona de la comunidad"
    verificacion.editar_resena(persona["id"], rid, "Lo corrijo: faltó agua.", True, False, None)
    assert verificacion.resenas_publicadas(iid) == []  # sin permiso, deja de mostrarse
    with pytest.raises(NoAutorizado):
        verificacion.editar_resena(
            admin_iniciativa["id"], rid, "Otro texto largo", True, True, None
        )


def test_confirmacion_por_avales(admin_iniciativa, persona, otra_persona):
    nueva = crear_iniciativa(admin_iniciativa, "Huerta Nueva")
    _proceso_y_foto(nueva, admin_iniciativa)
    a1 = crear_iniciativa(persona, "Microbosque")
    a2 = crear_iniciativa(otra_persona, "Jardín")
    with pytest.raises(ErrorDominio, match="confirmada"):
        verificacion.avalar_iniciativa(persona["id"], nueva, a1, "Las conozco hace años")
    verificar(a1)
    verificar(a2)
    verificacion.avalar_iniciativa(persona["id"], nueva, a1, "Las conozco hace años")
    with pytest.raises(ErrorDominio, match="ya avaló"):
        verificacion.avalar_iniciativa(persona["id"], nueva, a1, "Otra vez lo mismo")
    assert not verificacion.esta_confirmada(nueva)
    verificacion.avalar_iniciativa(otra_persona["id"], nueva, a2, "Trabajamos juntas")
    assert verificacion.esta_confirmada(nueva)


def test_no_se_avala_a_si_misma(admin_iniciativa):
    a = crear_iniciativa(admin_iniciativa, "A")
    b = crear_iniciativa(admin_iniciativa, "B")
    verificar(b)
    with pytest.raises(NoAutorizado):
        verificacion.avalar_iniciativa(admin_iniciativa["id"], a, b, "Me avalo a mí misma")


def test_foto_con_personas_exige_consentimiento(admin_iniciativa):
    iid = crear_iniciativa(admin_iniciativa)
    with pytest.raises(ErrorDominio, match="están de acuerdo"):
        verificacion.agregar_foto(admin_iniciativa["id"], iid, PNG, None, True, False)
    verificacion.agregar_foto(admin_iniciativa["id"], iid, PNG, None, True, True)


def test_archivos_validados_por_firma_y_tamano(admin_iniciativa):
    with pytest.raises(ErrorDominio, match="PNG, JPG o WebP"):
        archivos.guardar(b"%PDF-1.7 no es una imagen", admin_iniciativa["id"])
    with pytest.raises(ErrorDominio, match="2 MB"):
        archivos.guardar(PNG + b"\x00" * archivos.MAX_BYTES, admin_iniciativa["id"])
    assert archivos.tipo_por_firma(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"


def test_fotos_solo_con_sesion(app, client, admin_iniciativa, persona):
    iid = crear_iniciativa(admin_iniciativa)
    verificacion.agregar_foto(admin_iniciativa["id"], iid, PNG, "Pacas", False, False)
    aid = verificacion.ficha(iid, admin_iniciativa)["fotos"][0]["archivo_id"]
    assert client.get(f"/archivos/{aid}").status_code == 404
    otra = TestClient(app)
    entrar(otra, persona["email"])
    r = otra.get(f"/archivos/{aid}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"


def test_sin_conteo_publico(client, nueva, admin_iniciativa, persona):
    """Verificacion R5: el público ve el estado, nunca cuántas reseñas o avales hay."""
    iid, tid = nueva
    _resena(_cumplido(tid, persona, admin_iniciativa), persona)
    html = client.get(f"/iniciativas/{iid}/verificacion").text
    assert "aún no confirmada" in html and "de 2" not in html
    assert verificacion.ficha(iid, None)["requisitos"] is None
    assert verificacion.ficha(iid, admin_iniciativa)["requisitos"]["resenas"] == 1


def test_confirmar_cumplimiento_receptor_solo_admin(iniciativa, admin_iniciativa, persona):
    with pytest.raises(NoAutorizado):
        verificacion.confirmar(99, persona["id"], iniciativa, "receptor", "cumplido", None)
    verificacion.confirmar(99, admin_iniciativa["id"], iniciativa, "receptor", "cumplido", "Bien")
    assert verificacion.estado_cumplimiento(99) == "pendiente"  # falta la persona
    verificacion.confirmar(99, persona["id"], iniciativa, "par", "parcial", None)
    assert verificacion.cumplimiento_confirmado(99)


@pytest.mark.parametrize(
    ("par", "receptor", "esperado"),
    [
        ("cumplido", "parcial", "cumplido"),
        ("imprevisto", "no_cumplido", "no_cumplido"),
        ("cumplido", "no_cumplido", "en_conversacion"),
        ("imprevisto", "cumplido", "en_conversacion"),
    ],
)
def test_resultados_cruzados(iniciativa, admin_iniciativa, persona, par, receptor, esperado):
    verificacion.confirmar(7, persona["id"], iniciativa, "par", par, None)
    verificacion.confirmar(7, admin_iniciativa["id"], iniciativa, "receptor", receptor, None)
    assert verificacion.estado_cumplimiento(7) == esperado


def test_una_confirmacion_por_rol_corregible(iniciativa, admin_iniciativa, persona):
    verificacion.confirmar(7, persona["id"], iniciativa, "par", "cumplido", None)
    verificacion.confirmar(7, admin_iniciativa["id"], iniciativa, "receptor", "no_cumplido", None)
    verificacion.confirmar(7, admin_iniciativa["id"], iniciativa, "receptor", "cumplido", "Sí")
    assert len(verificacion.confirmaciones_de(7)) == 2
    assert verificacion.estado_cumplimiento(7) == "cumplido"
