-- perfiles: personas, iniciativas, miembros y ofrecimientos.
CREATE TABLE perfil (
  usuario_id INTEGER PRIMARY KEY REFERENCES usuario(id),
  nombre_publico TEXT NOT NULL,
  dependencia TEXT,
  bio TEXT,
  saberes TEXT,
  recursos TEXT,
  disponibilidad TEXT,
  bitacora_visibilidad TEXT NOT NULL DEFAULT 'privada'
    CHECK (bitacora_visibilidad IN ('publica','privada'))
);

CREATE TABLE iniciativa (
  id INTEGER PRIMARY KEY,
  nombre TEXT NOT NULL,
  tipo TEXT NOT NULL CHECK (tipo IN ('huerta_comunitaria','cultivo_pequeno_formato','microbosque',
    'estanque_fauna','bioconstruccion','jardin_medicinal','otra')),
  descripcion TEXT,
  practicas TEXT,
  zona TEXT NOT NULL,
  acuerdos TEXT,
  estado TEXT NOT NULL DEFAULT 'activa' CHECK (estado IN ('activa','pausada','cerrada')),
  creado TEXT NOT NULL
);

CREATE TABLE iniciativa_miembro (
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  rol TEXT NOT NULL DEFAULT 'admin' CHECK (rol IN ('admin','miembro')),
  PRIMARY KEY (iniciativa_id, usuario_id)
);
CREATE INDEX idx_miembro_usuario ON iniciativa_miembro (usuario_id);

CREATE TABLE ofrecimiento (
  id INTEGER PRIMARY KEY,
  usuario_id INTEGER REFERENCES usuario(id),
  iniciativa_id INTEGER REFERENCES iniciativa(id),
  titulo TEXT NOT NULL,
  descripcion TEXT,
  categoria TEXT NOT NULL CHECK (categoria IN ('mano_de_obra','saber','material',
    'servicio_digital','otro')),
  zona TEXT,
  disponibilidad TEXT,
  estado TEXT NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo','pausado','cerrado')),
  creado TEXT NOT NULL,
  CHECK (usuario_id IS NOT NULL OR iniciativa_id IS NOT NULL)
);
CREATE INDEX idx_ofrecimiento_usuario ON ofrecimiento (usuario_id);
CREATE INDEX idx_ofrecimiento_iniciativa ON ofrecimiento (iniciativa_id);
CREATE INDEX idx_ofrecimiento_estado ON ofrecimiento (estado, categoria);
