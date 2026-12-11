-- verificacion: legitimidad de iniciativas y confirmación de cumplimiento.
CREATE TABLE verificacion (
  id INTEGER PRIMARY KEY,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  nivel INTEGER NOT NULL CHECK (nivel IN (0,1,2)),
  evidencia TEXT,
  revisada_por INTEGER REFERENCES usuario(id),
  estado TEXT NOT NULL CHECK (estado IN ('solicitada','aprobada','rechazada')),
  nota TEXT,
  creado TEXT NOT NULL
);
CREATE INDEX idx_verificacion_iniciativa ON verificacion (iniciativa_id, estado);

-- compromiso_id es referencia lógica: compromisos se crea después y depende de este módulo.
CREATE TABLE confirmacion (
  id INTEGER PRIMARY KEY,
  compromiso_id INTEGER NOT NULL,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  confirmante_id INTEGER NOT NULL REFERENCES usuario(id),
  rol_confirmante TEXT NOT NULL CHECK (rol_confirmante IN ('receptor','par')),
  resultado TEXT NOT NULL CHECK (resultado IN ('cumplido','parcial','no_cumplido','imprevisto')),
  nota TEXT,
  creado TEXT NOT NULL,
  UNIQUE (compromiso_id, confirmante_id)
);
CREATE INDEX idx_confirmacion_compromiso ON confirmacion (compromiso_id);
