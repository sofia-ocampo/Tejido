from datetime import date, timedelta

import pytest

from app import db
from app.errores import ErrorDominio, NoEncontrado
from app.modules.gobernanza import service as gobernanza
from app.modules.perfiles import service as perfiles
from app.modules.tablero import service as tablero
from tests.conftest import (
    aportar,
    crear_iniciativa,
    decidir_por_terna,
    nueva_necesidad,
    primera_tarea,
    tarea,
)


def _en(dias: int) -> str:
    return (date.today() + timedelta(days=dias)).isoformat()


def test_publicar_y_ver_en_lista(necesidad, persona):
    filas, _ = tablero.listar_necesidades({}, persona["id"])
    assert [f["id"] for f in filas] == [necesidad]
    assert ("modalidad", "Presencial") in filas[0]["etiquetas"]
    assert ("esfuerzo", "Esfuerzo moderado") in filas[0]["etiquetas"]


def test_sin_confirmar_publica_hasta_dos_abiertas(admin_iniciativa):
    """H-1, K-48: una iniciativa sin confirmar publica, con tope de 2 necesidades abiertas."""
    iid = crear_iniciativa(admin_iniciativa)
    primera = nueva_necesidad(iid, admin_iniciativa, titulo="Uno")
    nueva_necesidad(iid, admin_iniciativa, titulo="Dos")
    assert not tablero.obtener_necesidad(primera)["iniciativa_confirmada"]
    with pytest.raises(ErrorDominio, match="2 necesidades abiertas"):
        nueva_necesidad(iid, admin_iniciativa, titulo="Tres")
    tablero.cambiar_estado(primera, admin_iniciativa["id"], "cerrada")
    nueva_necesidad(iid, admin_iniciativa, titulo="Tres")


def test_publicar_sin_ser_admin_falla(iniciativa, persona):
    with pytest.raises(ErrorDominio):
        nueva_necesidad(iniciativa, persona)


def test_publicar_sin_tareas_falla(iniciativa, admin_iniciativa):
    with pytest.raises(ErrorDominio, match="al menos una tarea"):
        nueva_necesidad(iniciativa, admin_iniciativa, tareas=[])


def test_que_se_comparte_es_obligatorio(iniciativa, admin_iniciativa):
    with pytest.raises(ErrorDominio, match="qué se comparte"):
        nueva_necesidad(iniciativa, admin_iniciativa, lo_que_comparte="")


def test_varias_sesiones_sin_fecha_falla(iniciativa, admin_iniciativa):
    with pytest.raises(ErrorDominio, match="fecha límite"):
        nueva_necesidad(iniciativa, admin_iniciativa, sesiones=3)


def test_minutos_por_sesion_acotados(iniciativa, admin_iniciativa):
    with pytest.raises(ErrorDominio):
        nueva_necesidad(iniciativa, admin_iniciativa, minutos_por_sesion=10)
    with pytest.raises(ErrorDominio):
        nueva_necesidad(iniciativa, admin_iniciativa, minutos_por_sesion=601)


@pytest.mark.parametrize(
    ("minutos", "texto"),
    [
        (30, "30 minutos"),
        (45, "45 minutos"),
        (60, "1 hora"),
        (120, "2 horas"),
        (180, "Más de 2 horas · 3 h por sesión"),
    ],
)
def test_etiqueta_de_tiempo(minutos, texto):
    assert tablero.etiqueta_tiempo(minutos) == texto


def test_etiqueta_30_minutos(iniciativa, admin_iniciativa):
    nid = nueva_necesidad(iniciativa, admin_iniciativa, minutos_por_sesion=30)
    assert ("tiempo", "30 minutos") in tablero.obtener_necesidad(nid)["etiquetas"]


def test_botiquin_si_se_publica(iniciativa, admin_iniciativa):
    """H-6: se excluyen los medicamentos, no los botiquines de primeros auxilios."""
    nid = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Botiquín para la huerta")
    assert tablero.obtener_necesidad(nid)["titulo"] == "Botiquín para la huerta"


def test_caducada_se_deriva_al_leer(iniciativa, admin_iniciativa, persona):
    nid = nueva_necesidad(iniciativa, admin_iniciativa, fecha_limite=_en(1))
    db.ejecutar("UPDATE necesidad SET fecha_limite = ? WHERE id = ?", (_en(-1), nid))
    assert tablero.obtener_necesidad(nid)["estado_efectivo"] == "caducada"
    assert tablero.listar_necesidades({}, persona["id"])[0] == []


def test_alternancia_por_saberes(iniciativa, admin_iniciativa, persona):
    """K-33: alterna «por saber» (palabras de perfil.saberes) y «tarea general»."""
    perfiles.actualizar_perfil(
        persona["id"], {"nombre_publico": "Ana", "saberes": "Compostaje y diseño gráfico"}
    )
    general_1 = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Siembra")
    afin_1 = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Abono", saberes="compostaje")
    general_2 = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Riego")
    afin_2 = nueva_necesidad(
        iniciativa, admin_iniciativa, titulo="Afiche", tareas=[tarea("Diseño del afiche")]
    )
    candidatas = tablero._candidatas({}, persona["id"], para_feed=True)
    orden = tablero.ordenar_por_afinidad(candidatas, perfiles.saberes(persona["id"]), set())
    assert [n["id"] for n in orden] == [afin_1, general_1, afin_2, general_2]
    assert orden[0]["porque"] == "Coincide con tu saber «compostaje»."
    assert "general" in orden[1]["porque"]


def test_sin_saberes_usa_categorias_de_ofrecimientos(iniciativa, admin_iniciativa, persona):
    perfiles.crear_ofrecimiento(
        persona["id"], {"titulo": "Diseño gráfico", "categoria": "servicio_digital"}
    )
    general = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Siembra")
    afin = nueva_necesidad(
        iniciativa, admin_iniciativa, titulo="Afiche", categoria="servicio_digital"
    )
    assert tablero.siguiente_para(persona["id"])["id"] == afin
    candidatas = tablero._candidatas({}, persona["id"], para_feed=True)
    orden = tablero.ordenar_por_afinidad(candidatas, "", {"servicio_digital"})
    assert [n["id"] for n in orden] == [afin, general]


def test_palabras_sin_tildes_ni_vacias():
    assert tablero.palabras("Diseño para la huerta, compostaje") == {
        "diseno", "huerta", "compostaje",
    }  # fmt: skip


def test_descartada_no_vuelve_al_feed(necesidad, persona):
    assert tablero.siguiente_para(persona["id"])["id"] == necesidad
    tablero.marcar(persona["id"], necesidad, "descartada")
    assert tablero.siguiente_para(persona["id"]) is None
    tablero.borrar_marcas(persona["id"])
    assert tablero.siguiente_para(persona["id"])["id"] == necesidad


def test_guardada_sale_del_feed_y_queda_en_guardadas(necesidad, persona):
    tablero.marcar(persona["id"], necesidad, "guardada")
    assert tablero.siguiente_para(persona["id"]) is None
    assert [n["id"] for n in tablero.guardadas(persona["id"])] == [necesidad]


def test_miembros_no_ven_su_necesidad_en_el_feed(necesidad, admin_iniciativa):
    assert tablero.siguiente_para(admin_iniciativa["id"]) is None


def test_necesidad_oculta_no_se_lista_ni_se_ve(necesidad, persona, moderadora):
    rid = gobernanza.reportar(persona["id"], "necesidad", necesidad, "Pide trabajo sin límite")
    decidir_por_terna(rid, "ocultar", "Alcance no cerrado")
    assert tablero.listar_necesidades({}, persona["id"])[0] == []
    with pytest.raises(NoEncontrado):
        tablero.ver_necesidad(necesidad, persona)
    assert tablero.ver_necesidad(necesidad, moderadora)["visible"] is False


def test_cambio_de_estado_manual_y_transicion_invalida(necesidad, admin_iniciativa):
    tablero.cambiar_estado(necesidad, admin_iniciativa["id"], "cerrada")
    with pytest.raises(ErrorDominio):
        tablero.cambiar_estado(necesidad, admin_iniciativa["id"], "publicada")


def test_cubierta_por_tareas(iniciativa, admin_iniciativa, persona, otra_persona):
    """K-22 con K-31: la necesidad se cubre cuando todas sus tareas cubren su cupo."""
    nid = nueva_necesidad(iniciativa, admin_iniciativa, tareas=[tarea("Regar"), tarea("Desyerbar")])
    t1, t2 = (t["id"] for t in tablero.tareas(nid))
    aportar(t1, persona, admin_iniciativa)
    assert tablero.obtener_necesidad(nid)["estado"] == "en_curso"
    aportar(t2, otra_persona, admin_iniciativa)
    assert tablero.obtener_necesidad(nid)["estado"] == "cubierta"


def test_personas_requeridas_suma_los_cupos(iniciativa, admin_iniciativa):
    nid = nueva_necesidad(
        iniciativa, admin_iniciativa, tareas=[tarea("Regar", cupo=2), tarea("Cocinar", cupo=3)]
    )
    assert tablero.obtener_necesidad(nid)["personas_requeridas"] == 5


def test_cupo_no_baja_de_las_aceptadas(iniciativa, admin_iniciativa, persona, otra_persona):
    nid = nueva_necesidad(iniciativa, admin_iniciativa, cupo=2)
    tid = primera_tarea(nid)
    aportar(tid, persona, admin_iniciativa)
    aportar(tid, otra_persona, admin_iniciativa)
    with pytest.raises(ErrorDominio, match="no puede ser menor"):
        tablero.editar_tarea(admin_iniciativa["id"], tid, tarea("Sembrar", cupo=1))
    tablero.editar_tarea(admin_iniciativa["id"], tid, tarea("Sembrar", cupo=3))
    assert tablero.obtener_necesidad(nid)["estado"] == "en_curso"


def test_agregar_y_retirar_tareas(necesidad, admin_iniciativa, persona):
    nueva = tablero.guardar_tarea(admin_iniciativa["id"], necesidad, tarea("Cocinar"))
    assert len(tablero.tareas(necesidad)) == 2
    tablero.retirar_tarea(admin_iniciativa["id"], nueva)
    assert len(tablero.tareas(necesidad)) == 1
    with pytest.raises(ErrorDominio, match="al menos una tarea"):
        tablero.retirar_tarea(admin_iniciativa["id"], primera_tarea(necesidad))
    with pytest.raises(ErrorDominio):
        tablero.guardar_tarea(persona["id"], necesidad, tarea("Intrusa"))


def test_filtros_por_categoria_y_zona(iniciativa, admin_iniciativa, persona):
    nueva_necesidad(iniciativa, admin_iniciativa, categoria="material", lugar="Invernadero")
    nueva_necesidad(iniciativa, admin_iniciativa)
    assert len(tablero.listar_necesidades({"categoria": "material"})[0]) == 1
    assert len(tablero.listar_necesidades({"zona": "invernadero"})[0]) == 1
    assert len(tablero.listar_necesidades({"zona": "agronom"})[0]) == 2


def test_formulario_con_varias_tareas(client, iniciativa, admin_iniciativa):
    from tests.conftest import entrar

    token = entrar(client, admin_iniciativa["email"])
    r = client.post(
        "/necesidades/nueva",
        data={
            "csrf": token,
            "iniciativa_id": str(iniciativa),
            "titulo": "Minga de la huerta",
            "categoria": "mano_de_obra",
            "modalidad": "presencial",
            "estructura": "simultaneas",
            "lo_que_comparte": "Sopa de la huerta",
            "t0_titulo": "Regar",
            "t0_minutos_por_sesion": "45",
            "t0_sesiones": "1",
            "t0_cupo": "2",
            "t0_nivel_esfuerzo": "suave",
            "t1_titulo": "Cargar abono",
            "t1_minutos_por_sesion": "90",
            "t1_sesiones": "1",
            "t1_cupo": "1",
            "t1_nivel_esfuerzo": "exigente",
            "t2_titulo": "",
            "t2_minutos_por_sesion": "60",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text
    nid = int(r.headers["location"].rsplit("/", 1)[1])
    assert [t["titulo"] for t in tablero.tareas(nid)] == ["Regar", "Cargar abono"]
    pagina = client.get(f"/necesidades/{nid}")
    assert "Desde 45 minutos" in pagina.text and "Esfuerzo variado" in pagina.text


# --- Tablero completo (Tablero.md §4, §7, §8) --------------------------------------------


def test_marcas_por_boton(client, iniciativa, admin_iniciativa, persona):
    """§4.1: los botones hacen lo mismo que los gestos; rechazar no vuelve a mostrarla."""
    from tests.conftest import csrf, entrar

    primera = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Siembra")
    segunda = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Riego")
    entrar(client, persona["email"])
    html = client.get("/necesidades").text
    assert 'id="form-rechazar"' in html and 'id="form-guardar"' in html and "data-gestos" in html
    assert f'/necesidades/{primera}/aportar">Aceptar' in html
    token = csrf(client, "/necesidades")
    client.post(f"/necesidades/{primera}/marcar", data={"csrf": token, "tipo": "descartada"})
    assert f"/necesidades/{segunda}/_hoja" in client.get("/necesidades").text
    client.post(f"/necesidades/{segunda}/marcar", data={"csrf": token, "tipo": "guardada"})
    assert "Ya viste todas" in client.get("/necesidades").text
    assert "Riego" in client.get("/guardadas").text


def test_hoja_muestra_cupos_sin_nombres(client, iniciativa, admin_iniciativa, persona):
    nid = nueva_necesidad(
        iniciativa, admin_iniciativa, herramientas_casa="Guantes",
        tareas=[tarea("Regar", cupo=2), tarea("Cocinar", cupo=1)],
    )  # fmt: skip
    aportar(primera_tarea(nid), persona, admin_iniciativa)
    html = client.get(f"/necesidades/{nid}/_hoja").text
    assert "Queda 1 cupo" in html and "Guantes" in html and "Ana" not in html


def test_feed_no_muestra_postulaciones(client, iniciativa, admin_iniciativa, persona, otra_persona):
    """K-32: la cifra de postulaciones no aparece en la tarjeta del feed."""
    from app.modules.compromisos import service as compromisos
    from tests.conftest import entrar

    nid = nueva_necesidad(iniciativa, admin_iniciativa, cupo=3)
    compromisos.postular(primera_tarea(nid), otra_persona["id"])
    entrar(client, persona["email"])
    assert "postulaci" not in client.get("/necesidades").text.lower()


def test_filtro_por_esfuerzo(iniciativa, admin_iniciativa):
    nueva_necesidad(iniciativa, admin_iniciativa, titulo="Cargar", nivel_esfuerzo="exigente")
    nueva_necesidad(iniciativa, admin_iniciativa, titulo="Regar", nivel_esfuerzo="suave")
    filas, _ = tablero.listar_necesidades({"esfuerzo": "suave"})
    assert [f["titulo"] for f in filas] == ["Regar"]


def test_aceptar_abre_la_unica_tarea_con_cupo(client, iniciativa, admin_iniciativa, persona):
    """K-34: aceptar desde el tablero llega a «Quiero aportar» con la tarea preseleccionada."""
    from tests.conftest import entrar

    nid = nueva_necesidad(iniciativa, admin_iniciativa)
    entrar(client, persona["email"])
    assert "<details open>" in client.get(f"/necesidades/{nid}/aportar").text


def test_modo_oscuro_y_ventanas(client, necesidad):
    """K-50 y §4.10: tokens para modo oscuro y las cuatro ventanas en la navegación."""
    css = client.get("/static/css/tokens.css").text
    assert "prefers-color-scheme: dark" in css and "--etiqueta-esfuerzo" in css
    assert client.get("/static/gestos.js").status_code == 200
    html = client.get(f"/necesidades/{necesidad}").text
    for ventana in ("Tablero", "Perfiles y contacto", "Incentivos", "Gobernanza",
                    "Compromisos y verificación"):  # fmt: skip
        assert ventana in html
    assert client.get("/como-funciona/incentivos").status_code == 200
