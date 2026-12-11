-- v0.2 · tablero: tareas con cupo propio (H-11, D-042), duraciones en minutos (D-046),
-- herramientas de casa y específicas (K-54), «qué se comparte» obligatorio (K-56).

CREATE TABLE tarea (
  id INTEGER PRIMARY KEY,
  necesidad_id INTEGER NOT NULL REFERENCES necesidad(id),
  orden INTEGER NOT NULL DEFAULT 1,
  titulo TEXT NOT NULL,
  descripcion TEXT,
  saberes TEXT,
  minutos_por_sesion INTEGER NOT NULL CHECK (minutos_por_sesion BETWEEN 15 AND 600),
  sesiones INTEGER NOT NULL DEFAULT 1 CHECK (sesiones BETWEEN 1 AND 20),
  cupo INTEGER NOT NULL DEFAULT 1 CHECK (cupo BETWEEN 1 AND 50),
  nivel_esfuerzo TEXT NOT NULL DEFAULT 'moderado'
    CHECK (nivel_esfuerzo IN ('suave','moderado','exigente')),
  ventana_inicio TEXT,
  ventana_fin TEXT,
  activa INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0,1))
);

-- Una tarea por cada necesidad existente, con su cupo y su duración.
INSERT INTO tarea (necesidad_id, orden, titulo, saberes, minutos_por_sesion, sesiones, cupo,
  nivel_esfuerzo)
  SELECT id, 1, titulo, saberes_requeridos, horas_estimadas * 60, sesiones, personas_requeridas,
    'moderado' FROM necesidad;

CREATE TABLE necesidad_nueva (
  id INTEGER PRIMARY KEY,
  iniciativa_id INTEGER NOT NULL REFERENCES iniciativa(id),
  titulo TEXT NOT NULL,
  descripcion TEXT,
  categoria TEXT NOT NULL CHECK (categoria IN ('mano_de_obra','saber','material',
    'servicio_digital','otro')),
  cantidad TEXT,
  modalidad TEXT NOT NULL CHECK (modalidad IN ('presencial','remota','mixta')),
  estructura TEXT NOT NULL DEFAULT 'simultaneas'
    CHECK (estructura IN ('simultaneas','secuenciales')),
  lugar TEXT,
  herramientas_casa TEXT,
  herramientas_especificas TEXT,
  lo_que_comparte TEXT NOT NULL DEFAULT '',
  fecha_limite TEXT,
  estado TEXT NOT NULL DEFAULT 'publicada' CHECK (estado IN ('publicada','en_curso','cubierta',
    'cerrada','retirada','caducada')),
  creado TEXT NOT NULL
);
INSERT INTO necesidad_nueva (id, iniciativa_id, titulo, descripcion, categoria, cantidad,
  modalidad, lugar, herramientas_especificas, lo_que_comparte, fecha_limite, estado, creado)
  SELECT id, iniciativa_id, titulo, descripcion, categoria, cantidad, modalidad, lugar,
    herramientas, COALESCE(lo_que_comparte, ''), fecha_limite, estado, creado FROM necesidad;
DROP TABLE necesidad;
ALTER TABLE necesidad_nueva RENAME TO necesidad;
CREATE INDEX idx_necesidad_estado ON necesidad (estado, fecha_limite);
CREATE INDEX idx_necesidad_iniciativa ON necesidad (iniciativa_id);
CREATE INDEX idx_tarea_necesidad ON tarea (necesidad_id, orden);
