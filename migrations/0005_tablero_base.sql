-- tablero: necesidades y marcas privadas (descartada / guardada).
CREATE TABLE necesidad (
  id INTEGER PRIMARY KEY,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  titulo TEXT NOT NULL,
  descripcion TEXT,
  categoria TEXT NOT NULL CHECK (categoria IN ('mano_de_obra','saber','material',
    'servicio_digital','otro')),
  cantidad TEXT,
  saberes_requeridos TEXT,
  personas_requeridas INTEGER NOT NULL DEFAULT 1 CHECK (personas_requeridas BETWEEN 1 AND 50),
  modalidad TEXT NOT NULL CHECK (modalidad IN ('presencial','remota','mixta')),
  horas_estimadas INTEGER NOT NULL DEFAULT 1 CHECK (horas_estimadas BETWEEN 1 AND 10),
  sesiones INTEGER NOT NULL DEFAULT 1 CHECK (sesiones >= 1),
  lugar TEXT,
  herramientas TEXT,
  lo_que_comparte TEXT,
  fecha_limite TEXT,
  estado TEXT NOT NULL DEFAULT 'publicada' CHECK (estado IN ('publicada','en_curso','cubierta',
    'cerrada','retirada','caducada')),
  creado TEXT NOT NULL,
  CHECK (sesiones = 1 OR fecha_limite IS NOT NULL)
);
CREATE INDEX idx_necesidad_estado ON necesidad (estado, fecha_limite);
CREATE INDEX idx_necesidad_iniciativa ON necesidad (iniciativa_id);

CREATE TABLE necesidad_marca (
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  necesidad_id INTEGER NOT NULL REFERENCES necesidad(id),
  tipo TEXT NOT NULL CHECK (tipo IN ('descartada','guardada')),
  creado TEXT NOT NULL,
  PRIMARY KEY (usuario_id, necesidad_id)
);
