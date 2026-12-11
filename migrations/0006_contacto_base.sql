-- contacto: datos que la persona escribe y revelaciones ligadas a un compromiso.
CREATE TABLE contacto_dato (
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  canal TEXT NOT NULL,
  valor TEXT NOT NULL,
  PRIMARY KEY (usuario_id, canal)
);

-- compromiso_id es referencia lógica (sin FK): compromisos depende de contacto, no al revés.
CREATE TABLE contacto_revelacion (
  id INTEGER PRIMARY KEY,
  compromiso_id INTEGER NOT NULL,
  revelado_a INTEGER NOT NULL REFERENCES usuario(id),
  revelado_de INTEGER NOT NULL REFERENCES usuario(id),
  creado TEXT NOT NULL,
  visible_hasta TEXT NOT NULL,
  cerrado TEXT,
  UNIQUE (compromiso_id, revelado_a, revelado_de)
);
CREATE INDEX idx_revelacion_a ON contacto_revelacion (revelado_a, cerrado);
