-- v0.2 · verificacion: confirmación entre pares (D-043, D-050) y reseñas (H-9).
-- compromiso_id es referencia lógica (D-020).

CREATE TABLE resena (
  id INTEGER PRIMARY KEY,
  compromiso_id INTEGER NOT NULL UNIQUE,
  autor_id INTEGER NOT NULL REFERENCES usuario(id),
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  texto TEXT NOT NULL,
  confirma_actividad INTEGER NOT NULL DEFAULT 0 CHECK (confirma_actividad IN (0,1)),
  permite_publicar INTEGER NOT NULL DEFAULT 0 CHECK (permite_publicar IN (0,1)),
  publicar_como TEXT NOT NULL DEFAULT 'anonima' CHECK (publicar_como IN ('nombre','anonima')),
  publicada INTEGER NOT NULL DEFAULT 0 CHECK (publicada IN (0,1)),
  publicada_por INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL,
  actualizado TEXT NOT NULL
);
CREATE INDEX idx_resena_iniciativa ON resena (iniciativa_id, publicada);

CREATE TABLE aval_iniciativa (
  id INTEGER PRIMARY KEY,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  avalada_desde_id INTEGER NOT NULL REFERENCES iniciativa(id),
  autor_id INTEGER NOT NULL REFERENCES usuario(id),
  texto TEXT NOT NULL,
  creado TEXT NOT NULL,
  UNIQUE (iniciativa_id, avalada_desde_id)
);

CREATE TABLE proceso_iniciativa (
  iniciativa_id INTEGER PRIMARY KEY REFERENCES iniciativa(id),
  descripcion TEXT NOT NULL,
  actualizado TEXT NOT NULL
);

CREATE TABLE foto_verificacion (
  id INTEGER PRIMARY KEY,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  archivo_id INTEGER NOT NULL REFERENCES archivo(id),
  descripcion TEXT,
  consentimiento INTEGER NOT NULL DEFAULT 0 CHECK (consentimiento IN (0,1)),
  creado TEXT NOT NULL
);

CREATE TABLE confirmacion_fundacion (
  iniciativa_id INTEGER PRIMARY KEY REFERENCES iniciativa(id),
  nota TEXT NOT NULL,
  creado TEXT NOT NULL
);

-- Las iniciativas aprobadas en la v0.1 quedan confirmadas como fundadoras del piloto.
INSERT INTO confirmacion_fundacion (iniciativa_id, nota, creado)
  SELECT iniciativa_id, 'Confirmada en la fase piloto (v0.1)', MIN(creado)
  FROM verificacion WHERE estado = 'aprobada' AND nivel >= 1 GROUP BY iniciativa_id;
