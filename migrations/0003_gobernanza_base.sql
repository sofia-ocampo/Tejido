-- gobernanza: acuerdos de la red, reportes, respuestas graduales y apelaciones.
CREATE TABLE acuerdo_red (
  version INTEGER PRIMARY KEY,
  texto TEXT NOT NULL,
  creado TEXT NOT NULL
);

CREATE TABLE aceptacion_acuerdo (
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  version INTEGER NOT NULL REFERENCES acuerdo_red(version),
  creado TEXT NOT NULL,
  PRIMARY KEY (usuario_id, version)
);

CREATE TABLE reporte (
  id INTEGER PRIMARY KEY,
  reportante_id INTEGER NOT NULL REFERENCES usuario(id),
  objeto_tipo TEXT NOT NULL CHECK (objeto_tipo IN ('usuario','iniciativa','necesidad',
    'ofrecimiento','compromiso')),
  objeto_id INTEGER NOT NULL,
  motivo TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'abierto' CHECK (estado IN ('abierto','resuelto','descartado',
    'apelado')),
  resolucion TEXT,
  decidido_por INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL
);
CREATE INDEX idx_reporte_estado ON reporte (estado);
CREATE INDEX idx_reporte_objeto ON reporte (objeto_tipo, objeto_id);

CREATE TABLE respuesta_gobernanza (
  id INTEGER PRIMARY KEY,
  reporte_id INTEGER REFERENCES reporte(id),
  objeto_tipo TEXT NOT NULL,
  objeto_id INTEGER NOT NULL,
  tipo TEXT NOT NULL CHECK (tipo IN ('advertencia','ocultar','pausa','suspension')),
  motivo TEXT NOT NULL,
  hasta TEXT,
  creado TEXT NOT NULL,
  revocada INTEGER NOT NULL DEFAULT 0 CHECK (revocada IN (0,1))
);
CREATE INDEX idx_respuesta_objeto ON respuesta_gobernanza (objeto_tipo, objeto_id, revocada);

CREATE TABLE apelacion (
  id INTEGER PRIMARY KEY,
  respuesta_id INTEGER NOT NULL REFERENCES respuesta_gobernanza(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  argumento TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'abierta' CHECK (estado IN ('abierta','aceptada','rechazada')),
  nota TEXT,
  decidida_por INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL
);
CREATE INDEX idx_apelacion_estado ON apelacion (estado);
