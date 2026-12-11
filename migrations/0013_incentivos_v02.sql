-- v0.2 · incentivos: aprendizajes narrados, constancias (H-4, D-049), diario y galería,
-- espacios por tema (H-5) y cuestionario anónimo (K-44). Sin conteos ni puntajes.

ALTER TABLE reconocimiento ADD COLUMN aprendizaje TEXT;

CREATE TABLE formato_constancia (
  id INTEGER PRIMARY KEY,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  necesidad_id INTEGER,
  archivo_id INTEGER NOT NULL REFERENCES archivo(id),
  activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0,1)),
  creado TEXT NOT NULL
);
CREATE INDEX idx_formato_iniciativa ON formato_constancia (iniciativa_id, activo);

CREATE TABLE constancia (
  id INTEGER PRIMARY KEY,
  compromiso_id INTEGER NOT NULL UNIQUE,
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  formato_id INTEGER NOT NULL REFERENCES formato_constancia(id),
  tarea_titulo TEXT NOT NULL,
  fecha TEXT NOT NULL,
  visible INTEGER NOT NULL DEFAULT 0 CHECK (visible IN (0,1)),
  creado TEXT NOT NULL
);
CREATE INDEX idx_constancia_usuario ON constancia (usuario_id);

CREATE TABLE entrada_diario (
  id INTEGER PRIMARY KEY,
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  texto TEXT NOT NULL,
  enfoque TEXT,
  archivo_id INTEGER REFERENCES archivo(id),
  consentimiento INTEGER NOT NULL DEFAULT 0 CHECK (consentimiento IN (0,1)),
  visible INTEGER NOT NULL DEFAULT 0 CHECK (visible IN (0,1)),
  creado TEXT NOT NULL,
  actualizado TEXT NOT NULL
);
CREATE INDEX idx_diario_usuario ON entrada_diario (usuario_id, creado);

CREATE TABLE espacio_tema (
  id INTEGER PRIMARY KEY,
  tema TEXT NOT NULL UNIQUE,
  nombre TEXT NOT NULL,
  descripcion TEXT
);
INSERT INTO espacio_tema (tema, nombre, descripcion) VALUES
 ('huerta_comunitaria', 'Huertas comunitarias', 'Siembra, compostaje y cuidado de huertas.'),
 ('cultivo_pequeno_formato', 'Cultivos en formato pequeño', 'Pacas, metro cuadrado y cultivo urbano.'),
 ('microbosque', 'Microbosques', 'Restauración ecológica y especies nativas.'),
 ('estanque_fauna', 'Estanques y fauna', 'Mini estanques, ranas y fauna del campus.'),
 ('bioconstruccion', 'Bioconstrucción', 'Construcción con tierra, madera y materiales locales.'),
 ('jardin_medicinal', 'Jardines medicinales', 'Plantas medicinales y sus cuidados.'),
 ('otra', 'Otras iniciativas', 'Lo que no cabe en los demás temas.');

CREATE TABLE espacio_miembro (
  espacio_id INTEGER NOT NULL REFERENCES espacio_tema(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  creado TEXT NOT NULL,
  PRIMARY KEY (espacio_id, usuario_id)
);

CREATE TABLE espacio_publicacion (
  id INTEGER PRIMARY KEY,
  espacio_id INTEGER NOT NULL REFERENCES espacio_tema(id),
  autor_id INTEGER NOT NULL REFERENCES usuario(id),
  texto TEXT NOT NULL,
  creado TEXT NOT NULL
);
CREATE INDEX idx_publicacion_espacio ON espacio_publicacion (espacio_id, creado);

-- Respuestas sin persona ni compromiso: solo se marca que el compromiso ya respondió.
CREATE TABLE cuestionario_respuesta (
  id INTEGER PRIMARY KEY,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  periodo TEXT NOT NULL,
  satisfaccion TEXT NOT NULL CHECK (satisfaccion IN ('mucho','algo','poco')),
  pertinencia TEXT NOT NULL CHECK (pertinencia IN ('si','en_parte','no')),
  comentario TEXT,
  creado TEXT NOT NULL
);
CREATE TABLE cuestionario_hecho (
  compromiso_id INTEGER PRIMARY KEY
);
