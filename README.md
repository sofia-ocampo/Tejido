# Tejido · Biocampus UNAL (v0.2.1)

Aplicación web que conecta las iniciativas del Biocampus de la Universidad Nacional de Colombia,
sede Bogotá (huertas, microbosques, bioconstrucción, jardines medicinales…) con personas de la
comunidad universitaria que pueden aportar manos, saberes, materiales o servicios digitales.

No intermedia dinero: no hay precios, pagos, puntos, niveles ni rankings. La especificación vive en
el vault (`Claudia.md`, `Armonizador.md`, `Armonizacion.md`); el estado del proyecto, en
`Actualizacion.md`, `CHANGELOG.md` y `Traspaso.md`.

Estado: v0.2.0 (2026-12-11). Tablero con tareas y postulaciones, doble aceptación y cierre por ambas
partes, confirmación de iniciativas por la comunidad, ternas de revisoras, «Decidimos en comunidad»,
Palabrear, galería con constancias, espacios por tema y cuestionario anónimo. Sin despliegue todavía.

Antes de abrir a la comunidad hacen falta al menos tres revisoras inscritas: deciden los reportes en
ternas y facilitan Palabrear. Sin ellas, los casos quedan en espera. La semilla no trae revisoras.

## Correr en local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # y edita SECRET_KEY
python -m app.db migrate           # aplica migraciones (también se aplican al iniciar)
python -m app.db seed              # datos de demostración (opcional, base nueva)
uvicorn app.main:app --reload      # http://localhost:8000
pytest -q                          # pruebas
ruff check . && ruff format .      # lint y formato
```

Para actualizar una base de la v0.1: haz una copia de `data/app.db` y corre `python -m app.db migrate`.
Cada necesidad existente queda con una tarea y los compromisos pasan de horas a minutos.

Cuentas de demostración (contraseña `biocampus-demo`): `moderacion@demo.local` (moderación),
`admin@demo.local` (admin), `huerta@demo.local` (fundadora de Huerta Los Pinos),
`tomas@demo.local` (administra la huerta), `microbosque@demo.local` (fundador del microbosque),
`lucia@demo.local` y `camilo@demo.local` (personas aportantes; Lucía pidió administrar el microbosque).

## Variables de entorno

| Variable | Uso |
|---|---|
| `SECRET_KEY` | Firma de la cookie de sesión. Obligatoria en producción. |
| `DB_PATH` | Ruta del archivo SQLite (por defecto `data/app.db`). |
| `UPLOADS_PATH` | Carpeta de imágenes subidas (por defecto `data/uploads`). Respaldar junto con la base. |
| `ADMIN_EMAIL` | El correo que, al registrarse, recibe el rol `admin`. |
| `ENTORNO` | `desarrollo` o `produccion` (en producción la cookie es solo HTTPS). |
| `SEMILLA_CLAVE` | Opcional: crea las iniciativas semilla de la clase con esa contraseña (mín. 10). |
| `BCRYPT_ROUNDS` | Costo de bcrypt (12 por defecto; las pruebas usan 4). |

## Estructura

Monolito modular: `app/modules/<componente>/` con `router.py`, `service.py`, `repo.py`,
`schemas.py` y `templates/`. Los módulos solo se comunican por su `service.py` y se cargan en orden
topológico (`perfiles → gobernanza, verificacion, contacto, incentivos → tablero → compromisos`).
Las consultas «aguas arriba» se registran en `main.py._cablear` (D-026, D-048).
`app/cuenta.py` reúne exportación y cierre de cuenta; `app/archivos.py`, las imágenes locales;
`app/aprendizajes.py`, el informe mensual sin nombres. Migraciones en `migrations/` (solo se añaden).

## Despliegue

Al arrancar, el contenedor corre `python -m app.preparar`: migraciones, acuerdos de la red
(versión 1) y, si existe `SEMILLA_CLAVE`, tres iniciativas semilla con cuentas del equipo cuya
contraseña es esa variable. `data/seed.sql` es solo para desarrollo local (su contraseña está
publicada arriba) y no entra en la imagen. Guía de Render en `Traspaso.md` §5b.


`docker build -t tejido . && docker run -p 8000:8000 -v $PWD/data:/app/data --env-file .env tejido`,
detrás de un proxy con HTTPS. Respalda `data/app.db` y `data/uploads/` juntos. Ver `Traspaso.md`
para mover el sistema.
