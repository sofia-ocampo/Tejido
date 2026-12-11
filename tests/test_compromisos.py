from datetime import date, timedelta

import pytest

from app import db
from app.errores import ErrorDominio, NoAutorizado
from app.modules.compromisos import service as compromisos
from app.modules.contacto import service as contacto
from app.modules.incentivos import service as incentivos
from app.modules.perfiles import service as perfiles
from app.modules.tablero import service as tablero
from tests.conftest import aportar, nueva_necesidad, nueva_persona, primera_tarea, tarea


def _lunes(semanas: int = 1) -> str:
    hoy = date.today()
    return (hoy + timedelta(days=7 * semanas - hoy.weekday())).isoformat()


def test_doble_aceptacion_revela_contacto(necesidad, tarea_id, persona, admin_iniciativa):
    contacto.guardar_dato(persona["id"], "Teléfono", "300 111 2222")
    cid = compromisos.postular(tarea_id, persona["id"], "Turno de la mañana")
    compromisos.aceptar(cid, admin_iniciativa["id"])
    assert compromisos.obtener(cid)["estado"] == "por_confirmar"
    assert contacto.contactos_visibles(cid, admin_iniciativa["id"]) == []
    assert tablero.obtener_necesidad(necesidad)["estado"] == "publicada"
    compromisos.confirmar_participacion(cid, persona["id"])
    vistos = contacto.contactos_visibles(cid, admin_iniciativa["id"])
    assert vistos[0]["datos"][0]["valor"] == "300 111 2222"
    assert tablero.obtener_necesidad(necesidad)["estado"] == "cubierta"


def test_postular_sin_descripcion_toma_la_tarea(tarea_id, persona):
    cid = compromisos.postular(tarea_id, persona["id"])
    c = compromisos.obtener(cid)
    assert c["descripcion"] == "Jornada de siembra" and c["minutos"] == 120


def test_solo_la_persona_confirma(tarea_id, persona, admin_iniciativa):
    cid = compromisos.postular(tarea_id, persona["id"])
    compromisos.aceptar(cid, admin_iniciativa["id"])
    with pytest.raises(NoAutorizado):
        compromisos.confirmar_participacion(cid, admin_iniciativa["id"])


def test_declinar_sin_motivo(tarea_id, persona, admin_iniciativa):
    cid = compromisos.postular(tarea_id, persona["id"])
    compromisos.aceptar(cid, admin_iniciativa["id"])
    compromisos.declinar(cid, persona["id"])
    assert compromisos.obtener(cid)["estado"] == "cancelado"
    compromisos.postular(tarea_id, persona["id"])  # puede volver a postularse


def test_autoaporte_falla(tarea_id, admin_iniciativa):
    with pytest.raises(ErrorDominio, match="Haces parte"):
        compromisos.postular(tarea_id, admin_iniciativa["id"], "Me aporto a mí")


def test_miembro_no_admin_tampoco_aporta(tarea_id, iniciativa, admin_iniciativa, persona):
    perfiles.agregar_miembro(admin_iniciativa["id"], iniciativa, persona["email"], "miembro")
    with pytest.raises(ErrorDominio):
        compromisos.postular(tarea_id, persona["id"], "Soy de la casa")


def test_una_postulacion_abierta_por_necesidad(iniciativa, admin_iniciativa, persona):
    nid = nueva_necesidad(iniciativa, admin_iniciativa, tareas=[tarea("A"), tarea("B")])
    t1, t2 = (t["id"] for t in tablero.tareas(nid))
    compromisos.postular(t1, persona["id"], "Turno uno")
    with pytest.raises(ErrorDominio, match="postulación abierta"):
        compromisos.postular(t2, persona["id"], "Turno dos")


def test_limite_600_minutos(iniciativa, admin_iniciativa, persona):
    lunes = _lunes() + "T08:00"
    for titulo in ("Uno", "Dos"):
        nid = nueva_necesidad(iniciativa, admin_iniciativa, titulo=titulo, minutos_por_sesion=300)
        aportar(primera_tarea(nid), persona, admin_iniciativa, ventana_inicio=lunes)
    tercera = primera_tarea(
        nueva_necesidad(iniciativa, admin_iniciativa, titulo="Tres", minutos_por_sesion=30)
    )
    with pytest.raises(ErrorDominio, match="10 horas"):
        compromisos.postular(tercera, persona["id"], "Media hora más", ventana_inicio=lunes)
    otra_semana = _lunes(2) + "T08:00"
    compromisos.postular(tercera, persona["id"], "La semana siguiente", ventana_inicio=otra_semana)


def test_tarea_de_mas_de_600_minutos_exige_indicar_los_propios(
    iniciativa, admin_iniciativa, persona
):
    nid = nueva_necesidad(
        iniciativa, admin_iniciativa, minutos_por_sesion=240, sesiones=3, fecha_limite=_lunes(3)
    )
    tid = primera_tarea(nid)
    with pytest.raises(ErrorDominio, match="Indica cuántos"):
        compromisos.postular(tid, persona["id"], "Todo")
    compromisos.postular(tid, persona["id"], "Dos sesiones", minutos=480)


def test_aceptar_solo_admin(tarea_id, persona, otra_persona):
    cid = compromisos.postular(tarea_id, persona["id"], "Turno")
    with pytest.raises(NoAutorizado):
        compromisos.aceptar(cid, otra_persona["id"])


def test_no_se_acepta_mas_alla_del_cupo(tarea_id, persona, otra_persona, admin_iniciativa):
    c1 = compromisos.postular(tarea_id, persona["id"], "Yo voy")
    c2 = compromisos.postular(tarea_id, otra_persona["id"], "Yo también")
    compromisos.aceptar(c1, admin_iniciativa["id"])
    with pytest.raises(ErrorDominio, match="cupo"):
        compromisos.aceptar(c2, admin_iniciativa["id"])


def test_postulaciones_por_tarea_sin_nombres(iniciativa, admin_iniciativa, persona, otra_persona):
    """H-11: cifras por tarea frente al cupo; nunca nombres."""
    nid = nueva_necesidad(
        iniciativa, admin_iniciativa, tareas=[tarea("Regar", cupo=1), tarea("Cocinar", cupo=3)]
    )
    regar, cocinar = (t["id"] for t in tablero.tareas(nid))
    tercera = nueva_persona("caro@unal.edu.co", "Caro")
    compromisos.postular(regar, persona["id"])
    compromisos.postular(regar, otra_persona["id"])
    compromisos.postular(cocinar, tercera["id"])
    filas = compromisos.postulaciones_por_tarea(nid)
    assert [(f["abiertas"], f["cupo"]) for f in filas] == [(2, 1), (1, 3)]
    assert filas[0]["linea"] == "Ya hay más postulaciones que cupos"
    assert filas[1]["linea"] == "1 postulación · 3 cupos"
    assert "Ana" not in repr(filas) and "Beto" not in repr(filas)


def test_linea_de_cobertura_sin_postulaciones_y_cubierta(
    tarea_id, necesidad, persona, admin_iniciativa
):
    assert compromisos.postulaciones_por_tarea(necesidad)[0]["linea"] == (
        "Necesita personas · Aún sin postulaciones · 1 cupo"
    )
    aportar(tarea_id, persona, admin_iniciativa)
    assert compromisos.postulaciones_por_tarea(necesidad)[0]["linea"] == "Cubierta"


def test_invitacion_de_la_iniciativa(tarea_id, persona, admin_iniciativa):
    """K-38: la invitación nace por confirmar; la persona confirma o declina."""
    cid = compromisos.invitar(tarea_id, admin_iniciativa["id"], persona["id"], "¿Te animas?")
    c = compromisos.obtener(cid)
    assert (c["estado"], c["origen"]) == ("por_confirmar", "iniciativa")
    with pytest.raises(ErrorDominio):
        compromisos.invitar(tarea_id, admin_iniciativa["id"], persona["id"])
    compromisos.confirmar_participacion(cid, persona["id"])
    assert compromisos.obtener(cid)["estado"] == "aceptado"


def test_invitar_solo_admin_y_no_a_miembros(
    tarea_id, iniciativa, persona, otra_persona, admin_iniciativa
):
    with pytest.raises(NoAutorizado):
        compromisos.invitar(tarea_id, otra_persona["id"], persona["id"])
    with pytest.raises(ErrorDominio, match="hace parte"):
        compromisos.invitar(tarea_id, admin_iniciativa["id"], admin_iniciativa["id"])


def test_pregunta_y_respuesta_una_vez(tarea_id, persona, admin_iniciativa):
    cid = compromisos.postular(tarea_id, persona["id"])
    compromisos.preguntar(cid, admin_iniciativa["id"], "¿Tienes guantes?")
    with pytest.raises(ErrorDominio):
        compromisos.preguntar(cid, admin_iniciativa["id"], "¿Y botas?")
    with pytest.raises(NoAutorizado):
        compromisos.responder(cid, admin_iniciativa["id"], "Sí")
    compromisos.responder(cid, persona["id"], "Sí, y botas")
    assert compromisos.obtener(cid)["respuesta"] == "Sí, y botas"


def test_cancelar_cierra_contacto_y_libera_cupo(necesidad, tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    compromisos.cancelar(cid, persona["id"], "Me enfermé")
    assert contacto.contactos_visibles(cid, admin_iniciativa["id"]) == []
    assert tablero.obtener_necesidad(necesidad)["estado"] == "publicada"


def test_cancelar_sin_motivo_falla(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    with pytest.raises(ErrorDominio):
        compromisos.cancelar(cid, persona["id"], "")


def test_cumplido_exige_ambas_partes(tarea_id, persona, admin_iniciativa):
    """K-36: una sola confirmación no cierra el compromiso."""
    cid = aportar(tarea_id, persona, admin_iniciativa)
    assert compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "cumplido") == "aceptado"
    with pytest.raises(ErrorDominio):
        compromisos.agradecer(cid, admin_iniciativa["id"], "Gracias", None)
    assert compromisos.declarar_cumplido(cid, persona["id"], "parcial") == "cumplido"
    assert contacto.contactos_visibles(cid, admin_iniciativa["id"]) == []


def test_ambas_no_cumplido_cancela_sin_reconocimiento(
    necesidad, tarea_id, persona, admin_iniciativa
):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    compromisos.declarar_cumplido(cid, persona["id"], "imprevisto", "Me enfermé")
    estado = compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "no_cumplido")
    assert estado == "cancelado"
    assert tablero.obtener_necesidad(necesidad)["estado"] == "publicada"  # libera el cupo
    with pytest.raises(ErrorDominio):
        compromisos.agradecer(cid, admin_iniciativa["id"], "Gracias", None)


def test_resultados_cruzados_quedan_en_conversacion(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    compromisos.declarar_cumplido(cid, persona["id"], "cumplido")
    estado = compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "no_cumplido")
    assert estado == "en_conversacion"
    assert compromisos.obtener(cid)["estado"] == "declarado_cumplido"  # sin sanción ni cambio
    # Cualquiera de las dos corrige el suyo.
    assert compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "parcial") == "cumplido"


def test_cerrado_sin_confirmar_a_los_14_dias(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    compromisos.declarar_cumplido(cid, persona["id"], "cumplido")
    db.ejecutar(
        "UPDATE confirmacion SET creado = '2000-01-01T00:00:00+00:00' WHERE compromiso_id = ?",
        (cid,),
    )
    c = compromisos.obtener(cid)
    assert compromisos.estado_visible(c) == "cerrado_sin_confirmar"
    with pytest.raises(ErrorDominio, match="sin confirmar"):
        compromisos.confirmar_cumplimiento(cid, admin_iniciativa["id"], "cumplido")


def test_sin_ninguna_confirmacion_cierra_tras_la_ventana(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    assert compromisos.estado_visible(compromisos.obtener(cid)) == "aceptado"
    db.ejecutar("UPDATE compromiso SET ventana_fin = '2000-01-01T10:00' WHERE id = ?", (cid,))
    assert compromisos.estado_visible(compromisos.obtener(cid)) == "cerrado_sin_confirmar"


def test_solo_la_persona_confirma_como_par(tarea_id, persona, otra_persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    with pytest.raises(NoAutorizado):
        compromisos.declarar_cumplido(cid, otra_persona["id"])
    with pytest.raises(NoAutorizado):
        compromisos.confirmar_cumplimiento(cid, otra_persona["id"], "cumplido")


def test_con_resultado_registrado_no_se_cancela(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    compromisos.declarar_cumplido(cid, persona["id"], "cumplido")
    with pytest.raises(ErrorDominio, match="ambas partes"):
        compromisos.cancelar(cid, admin_iniciativa["id"], "Mejor lo cancelo")


def test_mediacion_registrada(tarea_id, persona, admin_iniciativa):
    """Contacto R6: la iniciativa deja constancia de que coordina por la persona."""
    cid = compromisos.postular(tarea_id, persona["id"])
    with pytest.raises(NoAutorizado):
        compromisos.mediar(cid, persona["id"], "Me medio sola")
    compromisos.mediar(cid, admin_iniciativa["id"], "Le avisamos en la portería de Agronomía")
    c = compromisos.detalle(cid, admin_iniciativa)
    assert c["nota_mediacion"].startswith("Le avisamos") and c["mediadora"] == "Huerta Admin"


def test_agradecer_antes_de_cumplir_falla(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    with pytest.raises(ErrorDominio):
        compromisos.agradecer(cid, admin_iniciativa["id"], "Gracias", None)


def test_declarar_cumplido_solo_la_persona(tarea_id, persona, admin_iniciativa):
    cid = aportar(tarea_id, persona, admin_iniciativa)
    with pytest.raises(NoAutorizado):
        compromisos.declarar_cumplido(cid, admin_iniciativa["id"])


def test_detalle_solo_para_las_partes(tarea_id, persona, otra_persona, moderadora):
    cid = compromisos.postular(tarea_id, persona["id"], "Turno")
    with pytest.raises(NoAutorizado):
        compromisos.detalle(cid, otra_persona)
    with pytest.raises(NoAutorizado):  # R19: la moderación, solo con un caso abierto
        compromisos.detalle(cid, moderadora)


def test_sin_aceptar_acuerdos_no_postula(tarea_id):
    nueva = nueva_persona("nueva@unal.edu.co", aceptar=False)
    with pytest.raises(ErrorDominio, match="acuerdos"):
        compromisos.postular(tarea_id, nueva["id"], "Turno")


def test_bitacora_visible_a_contrapartes(tarea_id, persona, otra_persona, admin_iniciativa):
    """K-52: con visibilidad «contrapartes», la ve quien administra una iniciativa con vínculo."""
    perfiles.actualizar_perfil(
        persona["id"], {"nombre_publico": "Ana", "bitacora_visibilidad": "contrapartes"}
    )
    assert incentivos.bitacora(persona["id"], visor_id=admin_iniciativa["id"]) is None
    aportar(tarea_id, persona, admin_iniciativa)
    assert compromisos.es_contraparte(admin_iniciativa["id"], persona["id"])
    assert incentivos.bitacora(persona["id"], visor_id=admin_iniciativa["id"]) is not None
    assert incentivos.bitacora(persona["id"], visor_id=otra_persona["id"]) is None


def test_quiero_aportar_muestra_cifras_por_tarea(
    client, iniciativa, admin_iniciativa, persona, otra_persona
):
    from tests.conftest import entrar

    nid = nueva_necesidad(
        iniciativa, admin_iniciativa, tareas=[tarea("Regar", cupo=3), tarea("Cocinar", cupo=1)]
    )
    regar = primera_tarea(nid)
    compromisos.postular(regar, otra_persona["id"])
    entrar(client, persona["email"])
    html = client.get(f"/necesidades/{nid}/aportar").text
    assert "1 postulación · 3 cupos" in html
    assert "Necesita personas · Aún sin postulaciones · 1 cupo" in html
    assert "Beto" not in html
    assert html.count("Postularme a esta tarea") == 2
