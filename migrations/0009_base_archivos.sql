-- v0.2 · Transversal: archivos locales (D-047). El contenido vive en data/uploads/<nombre>.
CREATE TABLE archivo (
  id INTEGER PRIMARY KEY,
  nombre TEXT NOT NULL UNIQUE,
  tipo TEXT NOT NULL CHECK (tipo IN ('image/png','image/jpeg','image/webp')),
  bytes INTEGER NOT NULL CHECK (bytes BETWEEN 1 AND 2097152),
  dueno_id INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL
);
CREATE INDEX idx_archivo_dueno ON archivo (dueno_id);
