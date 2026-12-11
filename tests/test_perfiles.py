import pytest

from app import db
from app.errores import ErrorDominio, NoAutorizado, NoEncontrado
from app.modules.perfiles import service as perfiles
from tests.conftest import CLAVE, crear_iniciativa, entrar, nueva_persona


def test_registrar_y_autenticar_camino_feliz(app):
    uid = perfiles.registrar("Ana@UNAL.edu.co", CLAVE, "Ana")
    usuario = perfiles.autenticar("ana@unal.edu.co", CLAVE)
    assert usuario["id"] == uid and usuario["rol"] == "persona"


def test_registrar_correo_repetido_falla(app):
    perfiles.registrar("ana@unal.edu.co", CLAVE, "Ana")
    with pytest.raises(ErrorDominio):
        perfiles.registrar("ANA@unal.edu.co", CLAVE, "Otra Ana")


def test_registrar_contrasena_corta_falla(app):
    with pytest.raises(ErrorDominio):
        perfiles.registrar("ana@unal.edu.co", "corta", "Ana")


def test_autenticar_contrasena_incorrecta_falla(app):
    perfiles.registrar("ana@unal.edu.co", CLAVE, "Ana")
    with pytest.raises(ErrorDominio):
        perfiles.autenticar("ana@unal.edu.co", "otra-clave-xx")


def test_correo_admin_recibe_rol_admin(app, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "admin@unal.edu.co")
    uid = perfiles.registrar("admin@unal.edu.co", CLAVE, "Admin")
    assert perfiles.obtener_usuario(uid)["rol"] == "admin"


def test_perfil_publico_no_expone_correo(persona, client):
    publico = perfiles.perfil_publico(persona["id"])
    assert "email" not in publico
    assert "ana@unal.edu.co" not in client.get(f"/personas/{persona['id']}").text


def test_zona_en_el_perfil(persona):
    perfiles.actualizar_perfil(
        persona["id"], {"nombre_publico": "Ana", "zona": "Ciudad Universitaria"}
    )
    assert perfiles.perfil_publico(persona["id"])["zona"] == "Ciudad Universitaria"


def test_quitar_ultima_admin_falla(admin_iniciativa):
    iid = crear_iniciativa(admin_iniciativa)
    with pytest.raises(ErrorDominio):
        perfiles.quitar_miembro(admin_iniciativa["id"], iid, admin_iniciativa["id"])


def test_editar_iniciativa_ajena_falla(admin_iniciativa, persona):
    iid = crear_iniciativa(admin_iniciativa)
    with pytest.raises(NoAutorizado):
        perfiles.actualizar_iniciativa(
            persona["id"], iid, {"nombre": "Mía", "tipo": "otra", "zona": "X"}
        )


# --- Administración compartida (H-10, F8) ------------------------------------------------


def test_quien_crea_es_fundadora(admin_iniciativa):
    iid = crear_iniciativa(admin_iniciativa)
    assert perfiles.es_fundadora(admin_iniciativa["id"], iid)
    assert perfiles.obtener_iniciativa(iid)["fundadora_id"] == admin_iniciativa["id"]


def test_solicitud_pendiente_no_administra_hasta_que_la_fundadora_aprueba(
    admin_iniciativa, persona
):
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.solicitar_administrar(persona["id"], iid)
    assert not perfiles.es_admin_de_iniciativa(persona["id"], iid)
    assert perfiles.es_miembro(persona["id"], iid)  # pendiente: no puede autoaportar
    assert [s["usuario_id"] for s in perfiles.solicitudes_pendientes(iid)] == [persona["id"]]
    perfiles.aprobar_administradora(admin_iniciativa["id"], iid, persona["id"])
    assert perfiles.es_admin_de_iniciativa(persona["id"], iid)
    assert sorted(perfiles.admins_de_iniciativa(iid)) == sorted(
        [admin_iniciativa["id"], persona["id"]]
    )


def test_solo_la_fundadora_aprueba(admin_iniciativa, persona, otra_persona):
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.solicitar_administrar(persona["id"], iid)
    perfiles.aprobar_administradora(admin_iniciativa["id"], iid, persona["id"])
    perfiles.solicitar_administrar(otra_persona["id"], iid)
    with pytest.raises(NoAutorizado):
        perfiles.aprobar_administradora(persona["id"], iid, otra_persona["id"])


def test_admin_no_fundadora_propone_y_queda_pendiente(admin_iniciativa, persona, otra_persona):
    iid = crear_iniciativa(admin_iniciativa)
    assert perfiles.proponer_administradora(admin_iniciativa["id"], iid, persona["email"]) == (
        "activo"
    )
    assert perfiles.proponer_administradora(persona["id"], iid, otra_persona["email"]) == (
        "pendiente"
    )
    assert not perfiles.es_admin_de_iniciativa(otra_persona["id"], iid)


def test_rechazar_solicitud(admin_iniciativa, persona):
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.solicitar_administrar(persona["id"], iid)
    perfiles.rechazar_solicitud(admin_iniciativa["id"], iid, persona["id"])
    assert not perfiles.es_miembro(persona["id"], iid)
    with pytest.raises(NoEncontrado):
        perfiles.aprobar_administradora(admin_iniciativa["id"], iid, persona["id"])


def test_ceder_fundacion(admin_iniciativa, persona, otra_persona):
    iid = crear_iniciativa(admin_iniciativa)
    with pytest.raises(ErrorDominio, match="otra administradora"):
        perfiles.ceder_fundacion(admin_iniciativa["id"], iid, otra_persona["id"])
    perfiles.proponer_administradora(admin_iniciativa["id"], iid, persona["email"])
    perfiles.ceder_fundacion(admin_iniciativa["id"], iid, persona["id"])
    assert perfiles.es_fundadora(persona["id"], iid)
    assert not perfiles.es_fundadora(admin_iniciativa["id"], iid)
    assert perfiles.es_admin_de_iniciativa(admin_iniciativa["id"], iid)


def test_fundadora_no_se_retira_sin_ceder(admin_iniciativa, persona):
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.proponer_administradora(admin_iniciativa["id"], iid, persona["email"])
    with pytest.raises(ErrorDominio, match="ceder"):
        perfiles.quitar_miembro(admin_iniciativa["id"], iid, admin_iniciativa["id"])
    perfiles.quitar_miembro(persona["id"], iid, persona["id"])  # una admin sí se retira sola


def test_solo_la_fundadora_retira_a_otra_admin(admin_iniciativa, persona, otra_persona):
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.proponer_administradora(admin_iniciativa["id"], iid, persona["email"])
    perfiles.proponer_administradora(admin_iniciativa["id"], iid, otra_persona["email"])
    with pytest.raises(NoAutorizado):
        perfiles.quitar_miembro(persona["id"], iid, otra_persona["id"])
    perfiles.quitar_miembro(admin_iniciativa["id"], iid, otra_persona["id"])


def test_cerrar_cuenta_transfiere_la_fundacion(admin_iniciativa, persona):
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.proponer_administradora(admin_iniciativa["id"], iid, persona["email"])
    perfiles.desactivar_usuario(admin_iniciativa["id"])
    assert perfiles.obtener_iniciativa(iid)["fundadora_id"] == persona["id"]


def test_flujo_http_de_administracion_compartida(client, app, admin_iniciativa, persona):
    """F8 por HTTP: solicitar → aprobar → ceder."""
    from fastapi.testclient import TestClient

    iid = crear_iniciativa(admin_iniciativa)
    token = entrar(client, persona["email"])
    r = client.post(
        f"/iniciativas/{iid}/administradoras/solicitar",
        data={"csrf": token},
        follow_redirects=False,
    )
    assert r.status_code == 303
    fundadora = TestClient(app)
    t_f = entrar(fundadora, admin_iniciativa["email"])
    assert "Ana" in fundadora.get(f"/iniciativas/{iid}/miembros").text
    r = fundadora.post(
        f"/iniciativas/{iid}/administradoras/{persona['id']}/aprobar",
        data={"csrf": t_f},
        follow_redirects=False,
    )
    assert r.status_code == 303 and perfiles.es_admin_de_iniciativa(persona["id"], iid)
    r = fundadora.post(
        f"/iniciativas/{iid}/ceder-fundacion",
        data={"csrf": t_f, "nueva_id": str(persona["id"])},
        follow_redirects=False,
    )
    assert r.status_code == 303 and perfiles.es_fundadora(persona["id"], iid)
    eventos = db.todos("SELECT accion FROM evento_log WHERE objeto_id = ?", (iid,))
    assert {"solicitar_administrar", "aprobar_administradora", "ceder_fundacion"} <= {
        e["accion"] for e in eventos
    }


def test_ofrecimiento_de_iniciativa_y_de_persona(admin_iniciativa, persona):
    iid = crear_iniciativa(admin_iniciativa)
    perfiles.crear_ofrecimiento(
        admin_iniciativa["id"], {"titulo": "Semillas de maíz", "categoria": "material"}, iid
    )
    perfiles.crear_ofrecimiento(persona["id"], {"titulo": "Sé compostar", "categoria": "saber"})
    assert perfiles.categorias_de_ofrecimientos(persona["id"]) == {"saber"}
    filas, _ = perfiles.listar_ofrecimientos()
    assert {f["titulo"] for f in filas} == {"Semillas de maíz", "Sé compostar"}


def test_ofrecimiento_categoria_libre_falla(persona):
    with pytest.raises(ErrorDominio):
        perfiles.crear_ofrecimiento(persona["id"], {"titulo": "Transporte", "categoria": "viajes"})


def test_registro_http_lleva_a_acuerdos(client):
    html = client.get("/registro").text
    token = html.split('name="csrf" value="')[1].split('"')[0]
    r = client.post(
        "/registro",
        data={
            "csrf": token,
            "email": "c@unal.edu.co",
            "password": CLAVE,
            "nombre_publico": "Carla",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303 and r.headers["location"] == "/acuerdos"


def test_post_sin_csrf_es_rechazado(client):
    nueva_persona("ana@unal.edu.co")
    entrar(client, "ana@unal.edu.co")
    r = client.post("/perfil", data={"nombre_publico": "Sin token"})
    assert r.status_code == 403


def test_entrar_no_redirige_fuera_del_sitio(client):
    nueva_persona("ana@unal.edu.co")
    token = client.get("/entrar").text.split('name="csrf" value="')[1].split('"')[0]
    r = client.post(
        "/entrar",
        data={
            "csrf": token,
            "email": "ana@unal.edu.co",
            "password": CLAVE,
            "siguiente": "//malo.example",
        },
        follow_redirects=False,
    )
    assert r.headers["location"] == "/necesidades"
