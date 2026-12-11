-- Transversal: cuentas y auditoría.
CREATE TABLE usuario (
  id INTEGER PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  rol TEXT NOT NULL DEFAULT 'persona' CHECK (rol IN ('persona','moderadora','admin')),
  creado TEXT NOT NULL,
  activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0,1))
);

CREATE TABLE evento_log (
  id INTEGER PRIMARY KEY,
  actor_id INTEGER,
  accion TEXT NOT NULL,
  objeto_tipo TEXT,
  objeto_id INTEGER,
  detalle TEXT,
  creado TEXT NOT NULL
);
CREATE INDEX idx_evento_objeto ON evento_log (objeto_tipo, objeto_id);
