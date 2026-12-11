"""Flujos canónicos de Armonizacion.md (v0.2), de extremo a extremo."""

import re

import pytest
from fastapi.testclient import TestClient

from app import db
from app.errores import ErrorDominio
from app.modules.compromisos import service as compromisos
from app.modules.gobernanza import service as gobernanza
from app.modules.tablero import service as tablero
from tests.conftest import (
    CLAVE,
    aportar,
    decidir_por_terna,
    entrar,
    nueva_necesidad,
    nueva_persona,
    primera_tarea,
    tarea,
)


def registrar_http(app, email: str, nombre: str) -> tuple[TestClient, str]:
    """Registro + aceptación de acuerdos por HTTP. Devuelve (cliente, token)."""
    c = TestClient(app)
    token = re.search(r'name="csrf" value="([^"]+)"', c.get("/registro").text).group(1)
    r = c.post(
        "/registro",
        data={"csrf": token, "email": email, "password": CLAVE, "nombre_publico": nombre},
        follow_redirects=False,
    )
    assert r.status_code == 303
    html = c.get("/acuerdos").text
    token = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    r = c.post("/acuerdos/aceptar", data={"csrf": token, "version": "1"}, follow_redirects=False)
    assert r.status_code == 303
    return c, token


def ultimo_id(location: str) -> int:
    return int(location.rstrip("/").split("/")[-1])


def _form_necesidad(token: str, iid: int) -> dict:
    return {
        "csrf": token,
        "iniciativa_id": iid,
        "titulo": "Siembra",
        "categoria": "mano_de_obra",
        "modalidad": "presencial",
        "estructura": "simultaneas",
        "lo_que_comparte": "Plántulas para llevar",
        "t0_titulo": "Sembrar",
        "t0_minutos_por_sesion": "120",
        "t0_sesiones": "1",
        "t0_cupo": "1",
        "t0_nivel_esfuerzo": "moderado",
    }


def test_f1_alta_hasta_poder_publicar(app):
    """H-1: alta → publicar sin confirmar (con aviso) → tope de 2 → confirmación comunitaria."""
    admin, t_admin = registrar_http(app, "huerta@unal.edu.co", "Huerta")
    r = admin.post(
        "/iniciativas/nueva",
        data={
            "csrf": t_admin,
            "nombre": "Huerta Los Pinos",
            "tipo": "huerta_comunitaria",
            "zona": "Detrás de Agronomía",
        },
        follow_redirects=False,
    )
    iid = ultimo_id(r.headers["location"])
    for _ in range(2):
        r = admin.post(
            "/necesidades/nueva", data=_form_necesidad(t_admin, iid), follow_redirects=False
        )
        assert r.status_code == 303 and r.headers["location"].startswith("/necesidades/")
    nid = ultimo_id(r.headers["location"])
    assert "aún no confirmada por la comunidad" in admin.get(f"/necesidades/{nid}").text
    r = admin.post(
        "/necesidades/nueva",
        data=_form_necesidad(t_admin, iid),
        headers={"referer": "http://testserver/necesidades/nueva"},
        follow_redirects=False,
    )
    assert r.headers["location"] == "/necesidades/nueva"  # tercera abierta: tope
    html = admin.get(f"/iniciativas/{iid}/verificacion").text
    assert "Qué tiene y qué le falta" in html
    r = admin.post(
        f"/iniciativas/{iid}/proceso",
        data={
            "csrf": t_admin,
            "descripcion": "Sembramos en pacas desde 2019 cada sábado en el campus.",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    r = admin.post(
        f"/iniciativas/{iid}/fotos",
        data={"csrf": t_admin, "descripcion": "Pacas"},
        files={"foto": ("pacas.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 32, "image/png")},
        follow_redirects=False,
    )
    assert r.status_code == 303
    assert '<img src="/archivos/' in admin.get(f"/iniciativas/{iid}/verificacion").text


def test_f2_aporte_directo_hasta_la_bitacora(app, iniciativa, admin_iniciativa):
    nid = nueva_necesidad(
        iniciativa,
        admin_iniciativa,
        titulo="Piezas gráficas para la minga",
        categoria="servicio_digital",
        modalidad="remota",
    )
    tid = primera_tarea(nid)
    from app.modules.incentivos import service as incentivos

    incentivos.subir_formato(
        admin_iniciativa["id"], iniciativa, b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    )
    persona, t_p = registrar_http(app, "lu@unal.edu.co", "Lucía")
    persona.post("/contacto", data={"csrf": t_p, "canal": "Teléfono", "valor": "300 123 4567"})
    assert "Piezas gráficas" in persona.get("/necesidades").text  # aparece en su tablero
    assert "Postularme a esta tarea" in persona.get(f"/necesidades/{nid}/aportar").text

    r = persona.post(
        f"/tareas/{tid}/postular",
        data={"csrf": t_p, "descripcion": "Diseño tres afiches"},
        follow_redirects=False,
    )
    cid = ultimo_id(r.headers["location"])

    admin = TestClient(app)
    t_a = entrar(admin, "huerta@unal.edu.co")
    assert "300 123 4567" not in admin.get(f"/compromisos/{cid}").text  # aún no aceptado
    admin.post(f"/compromisos/{cid}/aceptar", data={"csrf": t_a})
    assert "300 123 4567" not in admin.get(f"/compromisos/{cid}").text  # falta la persona
    assert "falta tu confirmación" in persona.get("/compromisos").text
    persona.post(f"/compromisos/{cid}/confirmar-participacion", data={"csrf": t_p})
    assert "300 123 4567" in admin.get(f"/compromisos/{cid}").text

    persona.post(
        f"/compromisos/{cid}/declarar-cumplido",
        data={"csrf": t_p, "resultado": "cumplido", "nota": "Entregué los tres"},
    )
    admin.post(
        f"/compromisos/{cid}/confirmar",
        data={"csrf": t_a, "resultado": "cumplido", "nota": "Quedaron hermosos"},
    )
    admin.post(
        f"/compromisos/{cid}/gracias",
        data={"csrf": t_a, "nota_gratitud": "¡Gracias, Lucía!", "efecto": "Llegaron 30 personas"},
    )

    assert compromisos.obtener(cid)["estado"] == "cumplido"
    assert "300 123 4567" not in admin.get(f"/compromisos/{cid}").text  # contacto cerrado
    # H-4: la constancia llega privada a la galería (la iniciativa subió formato al inicio).
    html = persona.get("/galeria").text
    assert "Constancia" in html and "Solo la ves tú" in html
    constancia = re.search(r"/constancias/(\d+)", html).group(1)
    assert persona.get(f"/constancias/{constancia}").status_code == 200
    assert admin.get(f"/constancias/{constancia}").status_code == 404
    bitacora = persona.get("/bitacora").text
    assert "Llegaron 30 personas" in bitacora and "puntos" not in bitacora.lower()


def test_f3_aporte_por_tareas(app, iniciativa, admin_iniciativa):
    """H-11: tareas con cupos 2, 3 y 1; cifras sin nombres; la séptima postulación no cabe."""
    nid = nueva_necesidad(
        iniciativa,
        admin_iniciativa,
        titulo="Jornada de siembra",
        tareas=[tarea("Abrir surcos", cupo=2), tarea("Sembrar", cupo=3), tarea("Regar", cupo=1)],
    )
    tareas = [t["id"] for t in tablero.tareas(nid)]
    asignacion = [tareas[0]] * 2 + [tareas[1]] * 3 + [tareas[2]]
    personas = [nueva_persona(f"p{i}@unal.edu.co", f"Persona {i}") for i in range(1, 8)]
    filas = compromisos.postulaciones_por_tarea(nid)
    assert [f["linea"] for f in filas] == [
        "Necesita personas · Aún sin postulaciones · 2 cupos",
        "Necesita personas · Aún sin postulaciones · 3 cupos",
        "Necesita personas · Aún sin postulaciones · 1 cupo",
    ]
    ids = [compromisos.postular(t, p["id"]) for t, p in zip(asignacion, personas, strict=False)]
    assert [f["abiertas"] for f in compromisos.postulaciones_por_tarea(nid)] == [2, 3, 1]
    for cid, p in zip(ids, personas, strict=False):
        compromisos.aceptar(cid, admin_iniciativa["id"])
        compromisos.confirmar_participacion(cid, p["id"])
    assert all(f["cubierta"] for f in compromisos.postulaciones_por_tarea(nid))
    assert tablero.obtener_necesidad(nid)["estado"] == "cubierta"
    with pytest.raises(ErrorDominio):
        compromisos.postular(tareas[2], personas[6]["id"])  # cubierta: ya no recibe
    assert tablero.siguiente_para(personas[6]["id"]) is None  # cubierta: sale del tablero
    for cid, p in zip(ids, personas, strict=False):
        compromisos.declarar_cumplido(cid, p["id"])
        compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "cumplido")
    assert {compromisos.obtener(c)["estado"] for c in ids} == {"cumplido"}


def test_f4_abusos(app, iniciativa, admin_iniciativa, moderadora):
    nid = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Riego de la tarde")
    ana = nueva_persona("ana@unal.edu.co", "Ana")
    intrusa = nueva_persona("intrusa@unal.edu.co", "Intrusa")
    cid = aportar(primera_tarea(nid), ana, admin_iniciativa)

    # Ver contacto sin compromiso falla.
    c = TestClient(app)
    t_i = entrar(c, "intrusa@unal.edu.co")
    assert c.get(f"/compromisos/{cid}").status_code == 403
    # La moderación tampoco abre compromisos ajenos (R19).
    m = TestClient(app)
    entrar(m, moderadora["email"])
    assert m.get(f"/compromisos/{cid}").status_code == 403

    # Sin confirmar: la tercera necesidad abierta falla (K-48).
    from tests.conftest import crear_iniciativa

    sin_confirmar = crear_iniciativa(admin_iniciativa, "Jardín sin confirmar")
    nueva_necesidad(sin_confirmar, admin_iniciativa, titulo="Uno")
    nueva_necesidad(sin_confirmar, admin_iniciativa, titulo="Dos")
    with pytest.raises(ErrorDominio):
        nueva_necesidad(sin_confirmar, admin_iniciativa, titulo="Tres")

    # Reporte → gobernanza oculta → el tablero deja de mostrarla.
    c.post(
        "/reportes/nuevo",
        data={
            "csrf": t_i,
            "objeto_tipo": "necesidad",
            "objeto_id": nid,
            "motivo": "Pide trabajo sin límite de horas",
        },
    )
    rid = db.uno(
        "SELECT id FROM reporte WHERE objeto_tipo = 'necesidad' AND objeto_id = ?", (nid,)
    )["id"]
    decidir_por_terna(rid, "ocultar", "Revisar el alcance")
    assert gobernanza.estado_objeto("necesidad", nid) == "oculto"
    assert "Riego de la tarde" not in c.get("/necesidades?vista=lista").text
    assert c.get(f"/necesidades/{nid}").status_code == 404

    # Persona suspendida no puede postularse.
    otra = primera_tarea(nueva_necesidad(iniciativa, admin_iniciativa, titulo="Compost"))
    rid2 = gobernanza.reportar(ana["id"], "usuario", intrusa["id"], "Acoso por mensajes")
    decidir_por_terna(rid2, "suspension", "Acoso confirmado")
    assert not gobernanza.puede_participar(intrusa["id"])
    with pytest.raises(ErrorDominio):
        compromisos.postular(otra, intrusa["id"], "Quiero ayudar")


def test_f5_desacuerdo(app, iniciativa, admin_iniciativa):
    """K-36: resultados cruzados → «en conversación», sin sanción ni gracias; se corrige."""
    tid = primera_tarea(nueva_necesidad(iniciativa, admin_iniciativa, titulo="Volteo del compost"))
    persona, t_p = registrar_http(app, "lu@unal.edu.co", "Lucía")
    r = persona.post(f"/tareas/{tid}/postular", data={"csrf": t_p}, follow_redirects=False)
    cid = ultimo_id(r.headers["location"])
    admin = TestClient(app)
    t_a = entrar(admin, "huerta@unal.edu.co")
    admin.post(f"/compromisos/{cid}/aceptar", data={"csrf": t_a})
    persona.post(f"/compromisos/{cid}/confirmar-participacion", data={"csrf": t_p})
    persona.post(
        f"/compromisos/{cid}/declarar-cumplido", data={"csrf": t_p, "resultado": "cumplido"}
    )
    admin.post(
        f"/compromisos/{cid}/confirmar",
        data={"csrf": t_a, "resultado": "no_cumplido", "nota": "No llegó nadie"},
    )
    html = persona.get(f"/compromisos/{cid}").text
    assert "En conversación" in html and "No llegó nadie" in html
    assert "Dar las gracias" not in admin.get(f"/compromisos/{cid}").text
    assert gobernanza.puede_participar(
        db.uno("SELECT usuario_id FROM compromiso WHERE id = ?", (cid,))["usuario_id"]
    )
    admin.post(f"/compromisos/{cid}/confirmar", data={"csrf": t_a, "resultado": "parcial"})
    assert compromisos.obtener(cid)["estado"] == "cumplido"
    assert "Dar las gracias" in admin.get(f"/compromisos/{cid}").text


def test_f6_cambio_de_acuerdos(app, persona, otra_persona):
    """H-3: proponer → objetar → consenso → firma → adoptada → publicar → aceptar de nuevo."""
    nueva_persona("admin@unal.edu.co", "Admin", rol="admin")
    a = TestClient(app)
    t_a = entrar(a, persona["email"])
    r = a.post(
        "/decidimos/nueva",
        data={
            "csrf": t_a,
            "tipo": "acuerdo_red",
            "titulo": "Agua en las jornadas",
            "texto": "1. Nos cuidamos. 2. Siempre hay agua potable en cada jornada.",
            "sustantivo": "si",
        },
        follow_redirects=False,
    )
    pid = ultimo_id(r.headers["location"])
    assert "Agua en las jornadas" in a.get("/acuerdos").text
    b = TestClient(app)
    t_b = entrar(b, otra_persona["email"])
    b.post(f"/decidimos/{pid}/objetar", data={"csrf": t_b, "texto": "¿Quién lleva el agua?"})
    a.post(
        f"/decidimos/{pid}/consenso",
        data={"csrf": t_a, "texto": "1. Nos cuidamos. 2. La iniciativa anfitriona lleva agua."},
    )
    assert "Estoy de acuerdo con este texto" in b.get(f"/decidimos/{pid}").text
    b.post(f"/decidimos/{pid}/firmar", data={"csrf": t_b})
    assert gobernanza.obtener_propuesta(pid)["estado_visible"] == "adoptada"
    adm = TestClient(app)
    t_adm = entrar(adm, "admin@unal.edu.co")
    assert "Acuerdos adoptados por publicar" in adm.get("/moderacion").text
    adm.post("/moderacion/acuerdos", data={"csrf": t_adm, "propuesta_id": str(pid)})
    assert "La iniciativa anfitriona lleva agua" in a.get("/acuerdos").text
    assert not gobernanza.puede_participar(persona["id"])


def test_invitacion_desde_el_perfil(app, iniciativa, admin_iniciativa):
    """K-38: una administradora invita a una persona desde su perfil público."""
    nid = nueva_necesidad(iniciativa, admin_iniciativa, titulo="Riego")
    tid = primera_tarea(nid)
    persona, t_p = registrar_http(app, "lu@unal.edu.co", "Lucía")
    pid = db.uno("SELECT id FROM usuario WHERE email = 'lu@unal.edu.co'")["id"]
    admin = TestClient(app)
    t_a = entrar(admin, "huerta@unal.edu.co")
    assert "Invitar a una tarea" in admin.get(f"/personas/{pid}").text
    assert "Riego" in admin.get(f"/personas/{pid}/invitar").text
    r = admin.post(
        f"/tareas/{tid}/invitar",
        data={"csrf": t_a, "usuario_id": str(pid), "mensaje": "¿Nos ayudas?"},
        follow_redirects=False,
    )
    cid = ultimo_id(r.headers["location"])
    assert "te invitaron" in persona.get("/compromisos").text
    persona.post(f"/compromisos/{cid}/declinar", data={"csrf": t_p})
    assert compromisos.obtener(cid)["estado"] == "cancelado"


def test_cerrar_cuenta_cancela_y_anonimiza(app, necesidad, tarea_id, admin_iniciativa):
    persona, t_p = registrar_http(app, "lu@unal.edu.co", "Lucía")
    persona.post("/contacto", data={"csrf": t_p, "canal": "Teléfono", "valor": "300 123 4567"})
    r = persona.post(
        f"/tareas/{tarea_id}/postular",
        data={"csrf": t_p, "descripcion": "Turno de la mañana"},
        follow_redirects=False,
    )
    cid = ultimo_id(r.headers["location"])
    exportado = persona.get("/cuenta/exportar").json()
    assert exportado["contacto"]["mis_datos_de_contacto"][0]["valor"] == "300 123 4567"
    assert exportado["compromisos"]["compromisos"][0]["tarea_id"] == tarea_id
    r = persona.post(
        "/cuenta/cerrar",
        data={"csrf": t_p, "password": CLAVE, "confirmo": "si"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    assert compromisos.obtener(cid)["estado"] == "cancelado"
    uid = compromisos.obtener(cid)["usuario_id"]
    fila = db.uno(
        "SELECT u.email, p.nombre_publico FROM usuario u JOIN perfil p"
        " ON p.usuario_id = u.id WHERE u.id = ?",
        (uid,),
    )
    assert fila["nombre_publico"] == "Persona (cuenta cerrada)" and "lu@" not in fila["email"]
    assert db.todos("SELECT * FROM contacto_dato WHERE usuario_id = ?", (uid,)) == []


def test_paginas_principales_responden(app, necesidad, admin_iniciativa, moderadora, persona):
    c = TestClient(app)
    entrar(c, "mod@unal.edu.co")
    for ruta in (
        "/necesidades",
        "/necesidades?vista=lista",
        f"/necesidades/{necesidad}",
        f"/necesidades/{necesidad}/aportar",
        f"/necesidades/{necesidad}/_tareas",
        "/compromisos",
        "/perfil",
        "/bitacora",
        "/contacto",
        "/contactos-activos",
        "/guardadas",
        "/decisiones",
        "/moderacion",
        f"/iniciativas/{tablero.obtener_necesidad(necesidad)['iniciativa_id']}/verificacion",
        f"/iniciativas/{tablero.obtener_necesidad(necesidad)['iniciativa_id']}/_resenas",
        "/cuenta",
        "/iniciativas",
        "/ofrecimientos",
        "/como-funciona",
        "/revisoras",
        "/decidimos",
        "/decidimos/nueva",
        "/acuerdos/consultas",
        "/distancia",
        "/galeria",
        "/palabrear",
        "/palabrear/solicitar",
        f"/palabrear/solicitar?persona={persona['id']}",
        "/espacios",
        "/espacios/1",
        "/aprendizajes",
        "/aprendizajes?mes=2026-01",
        "/galeria/arbol.svg",
        f"/personas/{persona['id']}/_galeria",
        f"/distancia?persona={persona['id']}",
        f"/personas/{persona['id']}/invitar",
    ):
        assert c.get(ruta).status_code == 200, ruta
    a = TestClient(app)
    entrar(a, admin_iniciativa["email"])
    for ruta in (
        f"/necesidades/{necesidad}/tareas",
        f"/necesidades/{necesidad}/editar",
        f"/iniciativas/{tablero.obtener_necesidad(necesidad)['iniciativa_id']}/resenas",
        f"/iniciativas/{tablero.obtener_necesidad(necesidad)['iniciativa_id']}/formatos",
        f"/necesidades/nueva?iniciativa_id={tablero.obtener_necesidad(necesidad)['iniciativa_id']}",
    ):
        assert a.get(ruta).status_code == 200, ruta


def test_exportacion_incluye_archivos_propios(app):
    from app import archivos
    from tests.test_incentivos import PNG

    persona, _ = registrar_http(app, "foto@unal.edu.co", "Foto")
    uid = db.uno("SELECT id FROM usuario WHERE email = 'foto@unal.edu.co'")["id"]
    aid = archivos.guardar(PNG, uid)
    exportado = persona.get("/cuenta/exportar").json()
    assert [a["id"] for a in exportado["archivos"]] == [aid]


def test_moderacion_ve_un_compromiso_solo_con_caso_abierto(
    app, tarea_id, persona, admin_iniciativa, moderadora
):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    m = TestClient(app)
    entrar(m, moderadora["email"])
    assert m.get(f"/compromisos/{cid}").status_code == 403
    gobernanza.reportar(admin_iniciativa["id"], "compromiso", cid, "No llegó y no avisó")
    assert m.get(f"/compromisos/{cid}").status_code == 200
