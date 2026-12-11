-- v0.2 · perfiles: zona del perfil, bitácora para contrapartes (K-52, K-53),
-- fundadora y administradoras pendientes (H-10).

CREATE TABLE perfil_nueva (
  usuario_id INTEGER PRIMARY KEY REFERENCES usuario(id),
  nombre_publico TEXT NOT NULL,
  dependencia TEXT,
  zona TEXT,
  bio TEXT,
  saberes TEXT,
  recursos TEXT,
  disponibilidad TEXT,
  bitacora_visibilidad TEXT NOT NULL DEFAULT 'privada'
    CHECK (bitacora_visibilidad IN ('publica','contrapartes','privada'))
);
INSERT INTO perfil_nueva (usuario_id, nombre_publico, dependencia, bio, saberes, recursos,
  disponibilidad, bitacora_visibilidad)
  SELECT usuario_id, nombre_publico, dependencia, bio, saberes, recursos, disponibilidad,
    bitacora_visibilidad FROM perfil;
DROP TABLE perfil;
ALTER TABLE perfil_nueva RENAME TO perfil;

ALTER TABLE iniciativa ADD COLUMN fundadora_id INTEGER REFERENCES usuario(id);

CREATE TABLE iniciativa_miembro_nueva (
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  rol TEXT NOT NULL DEFAULT 'admin' CHECK (rol IN ('admin','miembro')),
  estado TEXT NOT NULL DEFAULT 'activo' CHECK (estado IN ('pendiente','activo')),
  propuesto_por INTEGER REFERENCES usuario(id),
  creado TEXT NOT NULL,
  PRIMARY KEY (iniciativa_id, usuario_id)
);
INSERT INTO iniciativa_miembro_nueva (iniciativa_id, usuario_id, rol, estado, creado)
  SELECT m.iniciativa_id, m.usuario_id, m.rol, 'activo', i.creado
  FROM iniciativa_miembro m JOIN iniciativa i ON i.id = m.iniciativa_id;
DROP TABLE iniciativa_miembro;
ALTER TABLE iniciativa_miembro_nueva RENAME TO iniciativa_miembro;
CREATE INDEX idx_miembro_usuario ON iniciativa_miembro (usuario_id);
CREATE INDEX idx_miembro_estado ON iniciativa_miembro (iniciativa_id, estado);

-- Fundadora = quien registró la creación; si no hay registro, la administradora de menor id.
UPDATE iniciativa SET fundadora_id = COALESCE(
  (SELECT e.actor_id FROM evento_log e
     JOIN iniciativa_miembro m ON m.iniciativa_id = iniciativa.id AND m.usuario_id = e.actor_id
       AND m.rol = 'admin'
   WHERE e.accion = 'crear_iniciativa' AND e.objeto_tipo = 'iniciativa'
     AND e.objeto_id = iniciativa.id
   ORDER BY e.id LIMIT 1),
  (SELECT MIN(m.usuario_id) FROM iniciativa_miembro m
   WHERE m.iniciativa_id = iniciativa.id AND m.rol = 'admin'));
