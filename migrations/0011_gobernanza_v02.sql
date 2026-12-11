-- v0.2 · gobernanza: revisoras y ternas (H-2), acuerdos por consenso (H-3), consultas,
-- Palabrear (K-42), distancia (K-57) e informes. Moderación solo provisional (D-052).

CREATE TABLE reporte_nueva (
  id INTEGER PRIMARY KEY,
  reportante_id INTEGER NOT NULL REFERENCES usuario(id),
  objeto_tipo TEXT NOT NULL CHECK (objeto_tipo IN ('usuario','iniciativa','necesidad',
    'ofrecimiento','compromiso','resena','aval','publicacion','administracion')),
  objeto_id INTEGER NOT NULL,
  motivo TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'abierto' CHECK (estado IN ('abierto','en_terna','resuelto',
    'descartado','apelado')),
  resolucion TEXT,
  decidido_por INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL
);
INSERT INTO reporte_nueva SELECT id, reportante_id, objeto_tipo, objeto_id, motivo, estado,
  resolucion, decidido_por, creado FROM reporte;
DROP TABLE reporte;
ALTER TABLE reporte_nueva RENAME TO reporte;
CREATE INDEX idx_reporte_estado ON reporte (estado);
CREATE INDEX idx_reporte_objeto ON reporte (objeto_tipo, objeto_id);

ALTER TABLE respuesta_gobernanza ADD COLUMN provisional INTEGER NOT NULL DEFAULT 0
  CHECK (provisional IN (0,1));
ALTER TABLE respuesta_gobernanza ADD COLUMN terna_id INTEGER;
ALTER TABLE apelacion ADD COLUMN terna_id INTEGER;

CREATE TABLE revisora (
  usuario_id INTEGER PRIMARY KEY REFERENCES usuario(id),
  desde TEXT NOT NULL,
  hasta TEXT NOT NULL,
  activa INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0,1))
);

CREATE TABLE terna (
  id INTEGER PRIMARY KEY,
  caso_tipo TEXT NOT NULL CHECK (caso_tipo IN ('reporte','apelacion')),
  caso_id INTEGER NOT NULL,
  estado TEXT NOT NULL DEFAULT 'abierta' CHECK (estado IN ('abierta','decidida','sin_quorum')),
  decision TEXT,
  motivo TEXT,
  creado TEXT NOT NULL,
  decidida TEXT
);
CREATE INDEX idx_terna_caso ON terna (caso_tipo, caso_id);
CREATE INDEX idx_terna_estado ON terna (estado);

CREATE TABLE terna_miembro (
  terna_id INTEGER NOT NULL REFERENCES terna(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  estado TEXT NOT NULL DEFAULT 'asignada' CHECK (estado IN ('asignada','excusada')),
  voto TEXT,
  motivo TEXT,
  creado TEXT NOT NULL,
  PRIMARY KEY (terna_id, usuario_id)
);
CREATE INDEX idx_terna_miembro_usuario ON terna_miembro (usuario_id);

CREATE TABLE propuesta_comunitaria (
  id INTEGER PRIMARY KEY,
  autor_id INTEGER NOT NULL REFERENCES usuario(id),
  tipo TEXT NOT NULL CHECK (tipo IN ('acuerdo_red','mejora')),
  titulo TEXT NOT NULL,
  texto TEXT NOT NULL,
  sustantivo INTEGER NOT NULL DEFAULT 1 CHECK (sustantivo IN (0,1)),
  estado TEXT NOT NULL DEFAULT 'en_exhibicion' CHECK (estado IN ('en_exhibicion',
    'en_conversacion','adoptada','retirada')),
  exhibicion_hasta TEXT NOT NULL,
  consenso TEXT,
  responsable_id INTEGER REFERENCES usuario(id),
  plazo TEXT,
  creado TEXT NOT NULL,
  adoptada TEXT
);

CREATE TABLE comentario_propuesta (
  id INTEGER PRIMARY KEY,
  propuesta_id INTEGER NOT NULL REFERENCES propuesta_comunitaria(id),
  autor_id INTEGER NOT NULL REFERENCES usuario(id),
  tipo TEXT NOT NULL CHECK (tipo IN ('objecion','comentario')),
  texto TEXT NOT NULL,
  creado TEXT NOT NULL
);
CREATE INDEX idx_comentario_propuesta ON comentario_propuesta (propuesta_id);

CREATE TABLE consulta_acuerdo (
  id INTEGER PRIMARY KEY,
  autor_id INTEGER NOT NULL REFERENCES usuario(id),
  pregunta TEXT NOT NULL,
  respuesta TEXT,
  respondida_por INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL,
  respondida TEXT
);

CREATE TABLE acompanamiento (
  id INTEGER PRIMARY KEY,
  solicitante_id INTEGER NOT NULL REFERENCES usuario(id),
  origen TEXT NOT NULL CHECK (origen IN ('actividad','compromiso','gobernanza','directo')),
  origen_id INTEGER,
  relato TEXT,
  necesidades TEXT,
  se_siente_segura INTEGER NOT NULL DEFAULT 1 CHECK (se_siente_segura IN (0,1)),
  facilitadora_id INTEGER REFERENCES usuario(id),
  estado TEXT NOT NULL DEFAULT 'solicitado' CHECK (estado IN ('solicitado',
    'facilitadora_aceptada','en_curso','cerrado','retirado','no_viable')),
  creado TEXT NOT NULL,
  cerrado TEXT
);

CREATE TABLE acompanamiento_parte (
  acompanamiento_id INTEGER NOT NULL REFERENCES acompanamiento(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  acepta_facilitadora INTEGER CHECK (acepta_facilitadora IN (0,1)),
  PRIMARY KEY (acompanamiento_id, usuario_id)
);

CREATE TABLE recusacion (
  id INTEGER PRIMARY KEY,
  acompanamiento_id INTEGER NOT NULL REFERENCES acompanamiento(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  facilitadora_id INTEGER NOT NULL REFERENCES usuario(id),
  motivo TEXT NOT NULL CHECK (motivo IN ('vinculo','interes','falta_de_confianza')),
  creado TEXT NOT NULL
);

CREATE TABLE acuerdo_restaurativo (
  id INTEGER PRIMARY KEY,
  acompanamiento_id INTEGER NOT NULL REFERENCES acompanamiento(id),
  acciones TEXT NOT NULL,
  responsables TEXT,
  apoyos TEXT,
  fechas TEXT,
  estado TEXT NOT NULL DEFAULT 'acordado' CHECK (estado IN ('acordado','en_seguimiento',
    'cumplido','ajustado')),
  creado TEXT NOT NULL
);

CREATE TABLE distancia (
  id INTEGER PRIMARY KEY,
  solicitante_id INTEGER NOT NULL REFERENCES usuario(id),
  otra_id INTEGER NOT NULL REFERENCES usuario(id),
  hasta TEXT,
  levantada INTEGER NOT NULL DEFAULT 0 CHECK (levantada IN (0,1)),
  creado TEXT NOT NULL
);
CREATE INDEX idx_distancia_partes ON distancia (solicitante_id, otra_id);

CREATE TABLE informe_aprendizajes (
  id INTEGER PRIMARY KEY,
  periodo TEXT NOT NULL,
  texto TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'borrador' CHECK (estado IN ('borrador','publicado')),
  creado TEXT NOT NULL
);
