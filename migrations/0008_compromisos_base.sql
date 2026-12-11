-- compromisos: aportes (completos o por partes) de personas a necesidades.
CREATE TABLE compromiso (
  id INTEGER PRIMARY KEY,
  necesidad_id INTEGER NOT NULL REFERENCES necesidad(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  ofrecimiento_id INTEGER REFERENCES ofrecimiento(id),
  descripcion TEXT NOT NULL,
  parte_orden INTEGER,
  horas INTEGER NOT NULL CHECK (horas BETWEEN 1 AND 10),
  lugar TEXT,
  ventana_inicio TEXT,
  ventana_fin TEXT,
  estado TEXT NOT NULL DEFAULT 'propuesto' CHECK (estado IN ('propuesto','aceptado',
    'declarado_cumplido','cumplido','cancelado')),
  aceptado_por INTEGER REFERENCES usuario(id),
  motivo_cancelacion TEXT,
  creado TEXT NOT NULL,
  actualizado TEXT NOT NULL
);
CREATE INDEX idx_compromiso_usuario ON compromiso (usuario_id, estado);
CREATE INDEX idx_compromiso_necesidad ON compromiso (necesidad_id, estado);
-- Partes sin solaparse: un orden por necesidad entre compromisos no cancelados.
CREATE UNIQUE INDEX idx_compromiso_parte ON compromiso (necesidad_id, parte_orden)
  WHERE parte_orden IS NOT NULL AND estado <> 'cancelado';
