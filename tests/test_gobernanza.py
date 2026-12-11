import pytest
from fastapi.testclient import TestClient

from app import db
from app.errores import ErrorDominio, NoAutorizado, NoEncontrado
from app.modules.compromisos import service as compromisos
from app.modules.contacto import service as contacto
from app.modules.gobernanza import repo as grepo
from app.modules.gobernanza import service as gobernanza
from app.modules.perfiles import service as perfiles
from tests.conftest import (
    CLAVE,
    aportar,
    crear_iniciativa,
    decidir_por_terna,
    entrar,
    nueva_persona,
    nuevas_revisoras,
)


def _vencer_exhibicion(pid: int) -> None:
    db.ejecutar(
        "UPDATE propuesta_comunitaria SET exhibicion_hasta = '2000-01-01T00:00:00+00:00'"
        " WHERE id = ?",
        (pid,),
    )


def _terna(rid: int) -> dict:
    return grepo.terna_de("reporte", rid)


def _integrantes(tid: int) -> list[int]:
    return [m["usuario_id"] for m in grepo.miembros_terna(tid) if m["estado"] == "asignada"]


# --- Acuerdos ----------------------------------------------------------------------------


def test_sin_aceptar_acuerdos_no_participa(app):
    sin = nueva_persona("sin@unal.edu.co", aceptar=False)
    assert not gobernanza.puede_participar(sin["id"])
    gobernanza.aceptar_acuerdo(sin["id"], 1)
    assert gobernanza.puede_participar(sin["id"])


def test_propuesta_sin_objeciones_se_adopta_a_los_15_dias(persona):
    """H-3: ausencia de objeciones en 15 días."""
    pid = gobernanza.proponer_cambio(
        persona["id"], "acuerdo_red", "Agua en las jornadas",
        "1. Nos cuidamos. 2. Siempre hay agua potable en cada jornada.",
    )  # fmt: skip
    assert gobernanza.obtener_propuesta(pid)["estado_visible"] == "en_exhibicion"
    _vencer_exhibicion(pid)
    assert gobernanza.obtener_propuesta(pid)["estado_visible"] == "adoptada"


def test_cambio_sustantivo_pide_aceptar(persona, app):
    admin = nueva_persona("admin@unal.edu.co", rol="admin")
    pid = gobernanza.proponer_cambio(
        persona["id"], "acuerdo_red", "Versión dos", "Versión dos de los acuerdos de la red.", True
    )
    with pytest.raises(ErrorDominio, match="adoptada"):
        gobernanza.publicar_acuerdo(admin, pid)
    _vencer_exhibicion(pid)
    with pytest.raises(NoAutorizado):
        gobernanza.publicar_acuerdo(persona, pid)
    assert gobernanza.publicar_acuerdo(admin, pid) == 2
    assert not gobernanza.puede_participar(persona["id"])
    with pytest.raises(ErrorDominio):
        gobernanza.aceptar_acuerdo(persona["id"], 1)
    with pytest.raises(ErrorDominio, match="ya se publicó"):
        gobernanza.publicar_acuerdo(admin, pid)


def test_cambio_de_forma_conserva_aceptaciones(persona, app):
    admin = nueva_persona("admin@unal.edu.co", rol="admin")
    pid = gobernanza.proponer_cambio(
        persona["id"],
        "acuerdo_red",
        "Tildes",
        "Corregimos tildes de los acuerdos de la red.",
        False,
    )
    _vencer_exhibicion(pid)
    gobernanza.publicar_acuerdo(admin, pid)
    assert gobernanza.puede_participar(persona["id"])


def test_objecion_abre_conversacion_y_consenso_con_firmas(persona, otra_persona, app):
    tercera = nueva_persona("caro@unal.edu.co", "Caro")
    pid = gobernanza.proponer_cambio(
        persona["id"], "mejora", "Turnos de riego", "Organizar turnos de riego compartidos."
    )
    gobernanza.comentar(tercera["id"], pid, "Me gusta, ¿y en vacaciones?")
    gobernanza.objetar(otra_persona["id"], pid, "Falta decir quién coordina.")
    _vencer_exhibicion(pid)
    p = gobernanza.obtener_propuesta(pid)
    assert p["estado_visible"] == "en_conversacion"  # no se adopta sola
    with pytest.raises(NoAutorizado):
        gobernanza.registrar_consenso(otra_persona["id"], pid, "Otro texto")
    gobernanza.registrar_consenso(persona["id"], pid, "Turnos de riego coordinados por la huerta.")
    assert gobernanza.obtener_propuesta(pid)["estado_visible"] == "en_conversacion"
    with pytest.raises(ErrorDominio, match="objetaron"):
        gobernanza.firmar_consenso(tercera["id"], pid)  # comentar no exige firma
    gobernanza.firmar_consenso(otra_persona["id"], pid)
    p = gobernanza.obtener_propuesta(pid)
    assert p["estado_visible"] == "adoptada" and p["responsable_id"] == persona["id"]
    gobernanza.asumir_responsabilidad(persona["id"], pid, "2027-03-01")
    assert gobernanza.obtener_propuesta(pid)["plazo"] == "2027-03-01"


def test_consulta_respondida_por_revisora(persona, otra_persona, app):
    cid = gobernanza.preguntar_acuerdo(persona["id"], "¿Puedo llevar a mi perro a la huerta?")
    with pytest.raises(NoAutorizado):
        gobernanza.responder_consulta(otra_persona["id"], cid, "Sí")
    revisora = nuevas_revisoras(1)[0]
    gobernanza.responder_consulta(revisora["id"], cid, "Depende de la iniciativa; pregunta allí.")
    assert gobernanza.consultas()[0]["revisora"] == revisora["nombre_publico"]


# --- Revisoras y ternas ------------------------------------------------------------------


def test_inscribirse_exige_un_aporte_cumplido(persona, tarea_id, admin_iniciativa):
    with pytest.raises(ErrorDominio, match="aporte cumplido"):
        gobernanza.inscribirse_revisora(persona["id"])
    cid = aportar(tarea_id, persona, admin_iniciativa)
    compromisos.declarar_cumplido(cid, persona["id"], "cumplido")
    compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "cumplido")
    gobernanza.inscribirse_revisora(persona["id"])
    assert gobernanza.es_revisora(persona["id"])
    gobernanza.retirarse_revisora(persona["id"])
    assert not gobernanza.es_revisora(persona["id"])


def test_sin_quorum_el_caso_queda_abierto(persona, otra_persona):
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Mensajes ofensivos")
    assert _terna(rid)["estado"] == "sin_quorum"
    assert gobernanza.estado_objeto("usuario", otra_persona["id"]) == "visible"
    nuevas_revisoras(3)
    assert _terna(rid)["estado"] == "abierta" and len(_integrantes(_terna(rid)["id"])) == 3


def test_terna_excluye_partes(persona, otra_persona, admin_iniciativa):
    """R1: quien reporta, las afectadas y los miembros de la iniciativa no integran la terna."""
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.agregar_miembro(admin_iniciativa["id"], iid, otra_persona["email"], "miembro")
    for i, uid in enumerate((persona["id"], otra_persona["id"], admin_iniciativa["id"])):
        db.ejecutar(
            "INSERT INTO revisora (usuario_id, desde, hasta) VALUES (?, ?, '2999-01-01')",
            (uid, db.ahora()),
        )
    rid = gobernanza.reportar(persona["id"], "iniciativa", iid, "Cobran por participar")
    assert _integrantes(_terna(rid)["id"]) == []
    neutras = {r["id"] for r in nuevas_revisoras(3)}
    assert set(_integrantes(_terna(rid)["id"])) == neutras


def test_terna_decide_por_mayoria(persona, otra_persona):
    r1, r2, r3 = nuevas_revisoras(3)
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Mensajes ofensivos")
    tid = _terna(rid)["id"]
    assert gobernanza.votar(tid, r1["id"], "ocultar", "Lenguaje que no cuida") is None
    assert gobernanza.votar(tid, r2["id"], "advertencia", "Primera vez") is None
    assert gobernanza.votar(tid, r3["id"], "advertencia", "Basta con avisar") == "advertencia"
    assert gobernanza.estado_objeto("usuario", otra_persona["id"]) == "visible"
    with pytest.raises(ErrorDominio):
        gobernanza.votar(tid, r1["id"], "ocultar", "Otra vez")


def test_tres_votos_distintos_decide_la_mediana(persona, otra_persona):
    r1, r2, r3 = nuevas_revisoras(3)
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Acoso reiterado")
    tid = _terna(rid)["id"]
    gobernanza.votar(tid, r1["id"], "advertencia", "Avisar")
    gobernanza.votar(tid, r2["id"], "suspension", "Es grave")
    assert gobernanza.votar(tid, r3["id"], "ocultar", "Intermedio") == "ocultar"
    assert gobernanza.estado_objeto("usuario", otra_persona["id"]) == "oculto"


def test_solo_integrantes_votan_y_pausa_exige_fecha(persona, otra_persona):
    revisoras = nuevas_revisoras(4)
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "No llega nunca")
    tid = _terna(rid)["id"]
    integrantes = _integrantes(tid)
    ajena = next(r for r in revisoras if r["id"] not in integrantes)
    with pytest.raises(NoAutorizado):
        gobernanza.votar(tid, ajena["id"], "advertencia", "No soy de la terna")
    with pytest.raises(ErrorDominio, match="fecha"):
        gobernanza.votar(tid, integrantes[0], "pausa", "Pausa breve")


def test_suspension_impide_participar(persona, otra_persona):
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Acoso reiterado")
    decidir_por_terna(rid, "suspension", "Acoso confirmado")
    assert not gobernanza.puede_participar(otra_persona["id"])


def test_contenido_no_se_pausa(persona, necesidad):
    nuevas_revisoras(3)
    rid = gobernanza.reportar(persona["id"], "necesidad", necesidad, "Pide trabajo sin límite")
    t = gobernanza.ver_terna(_terna(rid)["id"], persona)
    assert "pausa" not in t["opciones"] and "ocultar" in t["opciones"]


def test_excusarse_sortea_reemplazo(persona, otra_persona):
    nuevas_revisoras(4)
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Mensajes ofensivos")
    tid = _terna(rid)["id"]
    saliente = _integrantes(tid)[0]
    gobernanza.excusarse(tid, saliente)
    integrantes = _integrantes(tid)
    assert saliente not in integrantes and len(integrantes) == 3


def test_apelacion_otra_terna(persona, otra_persona):
    """R14: la apelación la decide una segunda terna sin integrantes de la primera."""
    nuevas_revisoras(6)
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Acoso reiterado")
    primera = decidir_por_terna(rid, "suspension", "Acoso confirmado")
    respuesta = gobernanza.decisiones_que_me_afectan(otra_persona["id"])[0]
    with pytest.raises(NoAutorizado):
        gobernanza.apelar(persona["id"], respuesta["id"], "No soy la persona afectada aquí.")
    aid = gobernanza.apelar(
        otra_persona["id"], respuesta["id"], "Fue un malentendido, tengo pruebas."
    )
    segunda = grepo.terna(grepo.apelacion(aid)["terna_id"])
    assert not set(_integrantes(segunda["id"])) & set(_integrantes(primera["id"]))
    votantes = _integrantes(segunda["id"])
    gobernanza.votar(segunda["id"], votantes[0], "revocar", "Hay pruebas nuevas")
    assert gobernanza.votar(segunda["id"], votantes[1], "revocar", "Revisado") == "revocar"
    assert gobernanza.puede_participar(otra_persona["id"])


def test_advertencia_de_una_revisora(persona, otra_persona):
    rev = nuevas_revisoras(1)[0]
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Lenguaje ofensivo")
    with pytest.raises(NoAutorizado):
        gobernanza.advertir(persona["id"], rid, "Me advierto yo")
    gobernanza.advertir(rev["id"], rid, "Recuerda los acuerdos")
    decisiones = gobernanza.decisiones_que_me_afectan(otra_persona["id"])
    assert [d["tipo"] for d in decisiones] == ["advertencia"]
    assert gobernanza.decisiones_que_me_afectan(persona["id"]) == []


def test_reporte_a_moderacion_va_a_terna(persona, moderadora):
    """R21: la moderación también es revisable, y no decide casos."""
    nuevas_revisoras(3)
    rid = gobernanza.reportar(persona["id"], "usuario", moderadora["id"], "Trato injusto")
    assert moderadora["id"] not in _integrantes(_terna(rid)["id"])
    assert not hasattr(gobernanza, "resolver_reporte")


def test_ocultar_provisional_caduca_y_la_terna_decide(persona, necesidad, moderadora):
    with pytest.raises(NoAutorizado):
        gobernanza.ocultar_provisional(persona, "necesidad", necesidad, "Riesgo")
    gobernanza.ocultar_provisional(moderadora, "necesidad", necesidad, "Pide medicamentos")
    assert gobernanza.estado_objeto("necesidad", necesidad) == "oculto"
    rid = db.uno("SELECT id FROM reporte WHERE objeto_tipo = 'necesidad'")["id"]
    db.ejecutar("UPDATE respuesta_gobernanza SET hasta = '2000-01-01T00:00:00+00:00'")
    assert gobernanza.estado_objeto("necesidad", necesidad) == "visible"  # caducó
    decidir_por_terna(rid, "descartar", "No pedía medicamentos")
    assert gobernanza.estado_objeto("necesidad", necesidad) == "visible"


def test_terna_visible_solo_para_partes_e_integrantes(persona, otra_persona, app):
    nuevas_revisoras(3)
    ajena = nueva_persona("ajena@unal.edu.co", "Ajena")
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Mensajes ofensivos")
    tid = _terna(rid)["id"]
    assert len(gobernanza.ver_terna(tid, otra_persona)["integrantes"]) == 3
    with pytest.raises(NoAutorizado):
        gobernanza.ver_terna(tid, ajena)
    c = TestClient(app)
    entrar(c, "ajena@unal.edu.co")
    assert c.get(f"/ternas/{tid}").status_code == 403


def test_escalar_solicitud_de_administracion(admin_iniciativa, persona):
    """K-40: sin respuesta en 30 días, la solicitud va a terna; si aprueba, queda activa."""
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.solicitar_administrar(persona["id"], iid)
    with pytest.raises(ErrorDominio, match="30 días"):
        gobernanza.escalar_solicitud(persona["id"], iid, "Quiero ayudar con la huerta")
    db.ejecutar("UPDATE iniciativa_miembro SET creado = '2000-01-01T00:00:00+00:00'")
    rid = gobernanza.escalar_solicitud(persona["id"], iid, "Quiero ayudar con la huerta")
    assert decidir_por_terna(rid, "aprobar")["decision"] == "aprobar"
    assert perfiles.es_admin_de_iniciativa(persona["id"], iid)


# --- Distancia (K-57) --------------------------------------------------------------------


def test_distancia_impide_aceptar_y_oculta_contacto(tarea_id, persona, admin_iniciativa):
    contacto.guardar_dato(persona["id"], "Teléfono", "300 111 2222")
    cid = aportar(tarea_id, persona, admin_iniciativa)
    assert contacto.contactos_visibles(cid, admin_iniciativa["id"])
    did = gobernanza.pedir_distancia(persona["id"], admin_iniciativa["id"])
    assert contacto.contactos_visibles(cid, admin_iniciativa["id"]) == []
    assert contacto.activos(admin_iniciativa["id"]) == []
    gobernanza.levantar_distancia(persona["id"], did)
    assert contacto.contactos_visibles(cid, admin_iniciativa["id"])


def test_distancia_impide_postular_e_invitar(tarea_id, persona, admin_iniciativa):
    gobernanza.pedir_distancia(admin_iniciativa["id"], persona["id"])
    with pytest.raises(ErrorDominio, match="no es posible|No es posible"):
        compromisos.postular(tarea_id, persona["id"])
    with pytest.raises(ErrorDominio, match="No es posible"):
        compromisos.invitar(tarea_id, admin_iniciativa["id"], persona["id"])


def test_solo_quien_pidio_levanta_la_distancia(persona, otra_persona):
    did = gobernanza.pedir_distancia(persona["id"], otra_persona["id"])
    with pytest.raises(NoEncontrado):
        gobernanza.levantar_distancia(otra_persona["id"], did)
    with pytest.raises(ErrorDominio):
        gobernanza.pedir_distancia(persona["id"], persona["id"])


# --- Reportes ----------------------------------------------------------------------------


def test_reporte_sin_motivo_falla(persona, otra_persona):
    with pytest.raises(ErrorDominio):
        gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "")


def test_panel_solo_para_moderacion(persona):
    with pytest.raises(NoAutorizado):
        gobernanza.panel_moderacion(persona)


# --- Palabrear (K-42) --------------------------------------------------------------------


def _palabrear(persona, otra, relato="Me habló feo en la jornada."):
    return gobernanza.solicitar_acompanamiento(persona["id"], [otra["id"]], relato)


def test_palabrear_relato_solo_para_la_facilitadora(persona, otra_persona):
    (fac,) = nuevas_revisoras(1)
    aid = _palabrear(persona, otra_persona)
    assert gobernanza.ver_acompanamiento(aid, fac["id"])["relato"] == "Me habló feo en la jornada."
    assert gobernanza.ver_acompanamiento(aid, otra_persona["id"])["relato"] is None
    assert gobernanza.ver_acompanamiento(aid, persona["id"])["relato"] is None
    ajena = nueva_persona("ajena@unal.edu.co")
    with pytest.raises(NoAutorizado):
        gobernanza.ver_acompanamiento(aid, ajena["id"])


def test_facilitadora_aceptada_por_ambas_partes(persona, otra_persona):
    nuevas_revisoras(2)
    aid = _palabrear(persona, otra_persona)
    gobernanza.aceptar_facilitadora(persona["id"], aid, True)
    assert grepo.acompanamiento(aid)["estado"] == "solicitado"
    gobernanza.aceptar_facilitadora(otra_persona["id"], aid, True)
    assert grepo.acompanamiento(aid)["estado"] == "facilitadora_aceptada"


def test_recusacion_sortea_otra(persona, otra_persona):
    nuevas_revisoras(2)
    aid = _palabrear(persona, otra_persona)
    primera = grepo.acompanamiento(aid)["facilitadora_id"]
    gobernanza.aceptar_facilitadora(persona["id"], aid, True)
    gobernanza.recusar(otra_persona["id"], aid, "vinculo")
    a = grepo.acompanamiento(aid)
    assert a["facilitadora_id"] not in (None, primera) and a["estado"] == "solicitado"
    assert all(p["acepta_facilitadora"] is None for p in grepo.partes_acompanamiento(aid))


def test_palabrear_retiro_sin_responsabilidad(persona, otra_persona):
    nuevas_revisoras(1)
    aid = _palabrear(persona, otra_persona)
    gobernanza.retirarse_acompanamiento(otra_persona["id"], aid)
    assert grepo.acompanamiento(aid)["estado"] == "retirado"
    assert gobernanza.puede_participar(otra_persona["id"])
    assert gobernanza.decisiones_que_me_afectan(otra_persona["id"]) == []


def test_relato_se_borra_30_dias_despues_y_el_acuerdo_queda(persona, otra_persona):
    (fac,) = nuevas_revisoras(1)
    aid = _palabrear(persona, otra_persona)
    for p in (persona, otra_persona):
        gobernanza.aceptar_facilitadora(p["id"], aid, True)
    gobernanza.avanzar(fac["id"], aid, "en_curso")
    with pytest.raises(NoAutorizado):
        gobernanza.registrar_acuerdo_restaurativo(persona["id"], aid, "Me disculpo")
    gobernanza.registrar_acuerdo_restaurativo(fac["id"], aid, "Beto se disculpa y riegan juntas")
    gobernanza.avanzar(fac["id"], aid, "cerrado")
    db.ejecutar("UPDATE acompanamiento SET cerrado = '2000-01-01T00:00:00+00:00'")
    a = gobernanza.ver_acompanamiento(aid, fac["id"])
    assert a["relato"] is None and a["acuerdos"][0]["acciones"].startswith("Beto")


def test_facilitadora_no_crea_medidas(persona, otra_persona):
    """R11: quien facilita entre las partes no integra la terna de un caso sobre ellas."""
    fac = nuevas_revisoras(1, prefijo="fac")[0]
    _palabrear(persona, otra_persona)
    assert grepo.acompanamiento(1)["facilitadora_id"] == fac["id"]
    nuevas_revisoras(3)
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Volvió a pasar")
    assert fac["id"] not in _integrantes(_terna(rid)["id"])


def test_palabrear_desde_compromiso_solo_entre_sus_partes(
    tarea_id, persona, otra_persona, admin_iniciativa
):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    gobernanza.solicitar_acompanamiento(
        persona["id"], [admin_iniciativa["id"]], None, "compromiso", cid
    )
    with pytest.raises(NoAutorizado):
        gobernanza.solicitar_acompanamiento(
            otra_persona["id"], [admin_iniciativa["id"]], None, "compromiso", cid
        )


def test_acompanamiento_privado(app, persona, otra_persona):
    """R5: la solicitud nunca aparece en perfiles."""
    nuevas_revisoras(1)
    _palabrear(persona, otra_persona, relato="Relato muy privado")
    c = TestClient(app)
    html = c.get(f"/personas/{otra_persona['id']}").text + c.get(f"/personas/{persona['id']}").text
    assert "Relato muy privado" not in html and "acompañamiento" not in html.lower()


def test_informe_aprendizajes_sin_nombres(client, persona, otra_persona):
    rid = gobernanza.reportar(persona["id"], "usuario", otra_persona["id"], "Mensajes ofensivos")
    decidir_por_terna(rid, "advertencia")
    html = client.get("/aprendizajes").text
    assert "Reportes recibidos: 1" in html
    assert "Ana" not in html and "Beto" not in html


def test_cerrar_cuenta_retira_revisora_y_acompanamientos(persona, otra_persona):
    from app import cuenta

    fac, otra_fac = nuevas_revisoras(2)
    aid = _palabrear(persona, otra_persona)
    facilitadora = grepo.acompanamiento(aid)["facilitadora_id"]
    cuenta.cerrar(facilitadora, CLAVE)
    assert not grepo.revisora(facilitadora)["activa"]
    nueva = grepo.acompanamiento(aid)["facilitadora_id"]
    assert nueva not in (None, facilitadora)
    cuenta.cerrar(otra_persona["id"], CLAVE)
    assert grepo.acompanamiento(aid)["estado"] == "retirado"
