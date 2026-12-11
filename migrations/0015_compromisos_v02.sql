-- v0.2 · compromisos: postulación a una tarea (H-11), minutos (D-046), doble aceptación
-- (D-044), invitaciones (K-38), pregunta y respuesta (K-51), mediación (Contacto R6).

CREATE TABLE compromiso_nueva (
  id INTEGER PRIMARY KEY,
  necesidad_id INTEGER NOT NULL REFERENCES necesidad(id),
  tarea_id INTEGER NOT NULL REFERENCES tarea(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  ofrecimiento_id INTEGER REFERENCES ofrecimiento(id),
  descripcion TEXT NOT NULL,
  minutos INTEGER NOT NULL CHECK (minutos BETWEEN 15 AND 600),
  lugar TEXT,
  ventana_inicio TEXT,
  ventana_fin TEXT,
  estado TEXT NOT NULL DEFAULT 'propuesto' CHECK (estado IN ('propuesto','por_confirmar',
    'aceptado','declarado_cumplido','cumplido','cancelado')),
  origen TEXT NOT NULL DEFAULT 'persona' CHECK (origen IN ('persona','iniciativa')),
  mensaje TEXT,
  pregunta TEXT,
  respuesta TEXT,
  mediado_por INTEGER REFERENCES usuario(id),
  nota_mediacion TEXT,
  aceptado_por INTEGER REFERENCES usuario(id),
  motivo_cancelacion TEXT,
  creado TEXT NOT NULL,
  actualizado TEXT NOT NULL
);
INSERT INTO compromiso_nueva (id, necesidad_id, tarea_id, usuario_id, ofrecimiento_id,
  descripcion, minutos, lugar, ventana_inicio, ventana_fin, estado, origen, aceptado_por,
  motivo_cancelacion, creado, actualizado)
  SELECT c.id, c.necesidad_id,
    (SELECT t.id FROM tarea t WHERE t.necesidad_id = c.necesidad_id ORDER BY t.orden, t.id LIMIT 1),
    c.usuario_id, c.ofrecimiento_id, c.descripcion, c.horas * 60, c.lugar, c.ventana_inicio,
    c.ventana_fin, c.estado, 'persona', c.aceptado_por, c.motivo_cancelacion, c.creado,
    c.actualizado
  FROM compromiso c;
DROP TABLE compromiso;
ALTER TABLE compromiso_nueva RENAME TO compromiso;
CREATE INDEX idx_compromiso_usuario ON compromiso (usuario_id, estado);
CREATE INDEX idx_compromiso_necesidad ON compromiso (necesidad_id, estado);
CREATE INDEX idx_compromiso_tarea ON compromiso (tarea_id, estado);
-- Una postulación abierta por persona y necesidad.
CREATE UNIQUE INDEX idx_compromiso_abierto ON compromiso (necesidad_id, usuario_id)
  WHERE estado IN ('propuesto','por_confirmar','aceptado','declarado_cumplido');
