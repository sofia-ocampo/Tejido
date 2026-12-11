-- incentivos: bitácora narrativa (gratitud, efecto y relato propio). Sin conteos ni puntajes.
-- compromiso_id es referencia lógica (sin FK): compromisos depende de incentivos.
CREATE TABLE reconocimiento (
  id INTEGER PRIMARY KEY,
  compromiso_id INTEGER NOT NULL UNIQUE,
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  iniciativa_id INTEGER REFERENCES iniciativa(id),
  nota_gratitud TEXT,
  efecto TEXT,
  relato_persona TEXT,
  autor_id INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL
);
CREATE INDEX idx_reconocimiento_usuario ON reconocimiento (usuario_id, creado);
CREATE INDEX idx_reconocimiento_iniciativa ON reconocimiento (iniciativa_id, creado);
