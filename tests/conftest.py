"""Fixtures: base en memoria por prueba, personas, iniciativa verificada y necesidad con tareas."""

import os
import re
import tempfile
import warnings

import pytest

warnings.filterwarnings("ignore", message=".*httpx2.*")
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["UPLOADS_PATH"] = tempfile.mkdtemp(prefix="tejido-uploads-")

from fastapi.testclient import TestClient  # noqa: E402

from app import db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.compromisos import service as compromisos  # noqa: E402
from app.modules.gobernanza import service as gobernanza  # noqa: E402
from app.modules.perfiles import service as perfiles  # noqa: E402
from app.modules.tablero import service as tablero  # noqa: E402

CLAVE = "clave-segura-1"
ACUERDOS = "1. Nos cuidamos. 2. Nada se compra ni se vende. 3. Avisamos si no podemos ir."
CLAVES_TAREA = {
    "minutos_por_sesion", "sesiones", "cupo", "saberes", "nivel_esfuerzo", "ventana_inicio",
    "ventana_fin",
}  # fmt: skip


@pytest.fixture
def app():
    aplicacion = create_app(":memory:")
    db.ejecutar(
        "INSERT INTO acuerdo_red (version, texto, creado) VALUES (1, ?, ?)", (ACUERDOS, db.ahora())
    )
    return aplicacion


@pytest.fixture
def client(app):
    return TestClient(app)


def nueva_persona(
    email: str, nombre: str | None = None, aceptar: bool = True, rol: str | None = None
) -> dict:
    uid = perfiles.registrar(email, CLAVE, nombre or email.split("@")[0].title())
    if rol:
        db.ejecutar("UPDATE usuario SET rol = ? WHERE id = ?", (rol, uid))
    if aceptar:
        gobernanza.aceptar_acuerdo(uid, 1)
    return perfiles.obtener_usuario(uid)


@pytest.fixture
def persona(app):
    return nueva_persona("ana@unal.edu.co", "Ana")


@pytest.fixture
def otra_persona(app):
    return nueva_persona("beto@unal.edu.co", "Beto")


@pytest.fixture
def moderadora(app):
    return nueva_persona("mod@unal.edu.co", "Mónica", rol="moderadora")


@pytest.fixture
def segunda_moderadora(app):
    return nueva_persona("mod2@unal.edu.co", "Marta", rol="moderadora")


@pytest.fixture
def admin_iniciativa(app):
    return nueva_persona("huerta@unal.edu.co", "Huerta Admin")


def crear_iniciativa(admin: dict, nombre: str = "Huerta Los Pinos") -> int:
    return perfiles.crear_iniciativa(
        admin["id"],
        {
            "nombre": nombre,
            "tipo": "huerta_comunitaria",
            "zona": "Detrás de Agronomía",
            "descripcion": "Huerta comunitaria agroecológica.",
        },
    )


def verificar(iniciativa_id: int, *_: object) -> None:
    """Atajo de prueba: confirma la iniciativa como fundadora del piloto (como la migración 0012
    hizo con las de la v0.1). El camino real por reseñas y avales se prueba en test_verificacion."""
    db.ejecutar(
        "INSERT INTO confirmacion_fundacion (iniciativa_id, nota, creado) VALUES (?, ?, ?)",
        (iniciativa_id, "Confirmada en la fase piloto (prueba)", db.ahora()),
    )


@pytest.fixture
def iniciativa(admin_iniciativa, moderadora):
    iid = crear_iniciativa(admin_iniciativa)
    verificar(iid, admin_iniciativa, moderadora)
    return iid


def tarea(titulo: str = "Sembrar", **cambios) -> dict:
    return {
        "titulo": titulo,
        "minutos_por_sesion": "120",
        "sesiones": "1",
        "cupo": "1",
        **{k: str(v) for k, v in cambios.items()},
    }


def nueva_necesidad(
    iniciativa_id: int, admin: dict, tareas: list[dict] | None = None, **cambios
) -> int:
    """Necesidad con una tarea por defecto; las claves de tarea van a esa tarea."""
    datos = {
        "titulo": "Jornada de siembra",
        "categoria": "mano_de_obra",
        "modalidad": "presencial",
        "lo_que_comparte": "Almuerzo de la huerta",
    }
    de_tarea = {}
    for clave, valor in cambios.items():
        (de_tarea if clave in CLAVES_TAREA else datos)[clave] = str(valor)
    if tareas is None:
        tareas = [tarea(datos["titulo"], **de_tarea)]
    return tablero.publicar_necesidad(iniciativa_id, admin["id"], datos, tareas)


def primera_tarea(necesidad_id: int) -> int:
    return tablero.tareas(necesidad_id)[0]["id"]


def aportar(tarea_id: int, persona: dict, admin: dict, **kwargs) -> int:
    """Postular → aceptar → confirmar participación (doble aceptación)."""
    cid = compromisos.postular(tarea_id, persona["id"], **kwargs)
    compromisos.aceptar(cid, admin["id"])
    compromisos.confirmar_participacion(cid, persona["id"])
    return cid


@pytest.fixture
def necesidad(iniciativa, admin_iniciativa):
    return nueva_necesidad(iniciativa, admin_iniciativa)


@pytest.fixture
def tarea_id(necesidad):
    return primera_tarea(necesidad)


def nuevas_revisoras(n: int = 3, prefijo: str = "rev") -> list[dict]:
    """Atajo de prueba: inscribe revisoras sin pasar por el requisito de aporte cumplido
    (ese requisito se prueba en test_gobernanza)."""
    personas = []
    for i in range(n):
        persona = nueva_persona(f"{prefijo}{i}@unal.edu.co", f"Revisora {prefijo}{i}")
        db.ejecutar(
            "INSERT INTO revisora (usuario_id, desde, hasta) VALUES (?, ?, '2999-01-01T00:00:00')",
            (persona["id"], db.ahora()),
        )
        personas.append(persona)
    gobernanza.completar_ternas()
    return personas


def decidir_por_terna(
    reporte_id: int, decision: str, motivo: str = "Decisión de la terna", hasta: str | None = None
) -> dict:
    """Asegura revisoras y hace que la terna del reporte vote unánimemente."""
    from app.modules.gobernanza import repo as grepo

    terna = grepo.terna_de("reporte", reporte_id)
    if terna["estado"] == "sin_quorum":
        nuevas_revisoras(3, prefijo=f"r{reporte_id}x")
        terna = grepo.terna(terna["id"])
    for m in grepo.miembros_terna(terna["id"]):
        if m["estado"] == "asignada" and grepo.terna(terna["id"])["estado"] == "abierta":
            gobernanza.votar(terna["id"], m["usuario_id"], decision, motivo, hasta)
    return grepo.terna(terna["id"])


def entrar(client: TestClient, email: str, clave: str = CLAVE) -> str:
    """Inicia sesión por HTTP y devuelve el token CSRF de la sesión."""
    token = csrf(client, "/entrar")
    r = client.post(
        "/entrar", data={"csrf": token, "email": email, "password": clave}, follow_redirects=False
    )
    assert r.status_code == 303, r.text
    return csrf(client, "/perfil")


def csrf(client: TestClient, ruta: str) -> str:
    html = client.get(ruta).text
    hallado = re.search(r'name="csrf" value="([^"]+)"', html)
    assert hallado, f"sin token CSRF en {ruta}"
    return hallado.group(1)
