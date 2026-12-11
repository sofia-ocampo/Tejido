-- v0.2 · gobernanza: firmas del consenso (H-3) y caso de cada terna sobre una respuesta.
-- Quien objetó firma el texto de consenso; con todas las firmas, la propuesta se adopta.
CREATE TABLE firma_consenso (
  propuesta_id INTEGER NOT NULL REFERENCES propuesta_comunitaria(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  creado TEXT NOT NULL,
  PRIMARY KEY (propuesta_id, usuario_id)
);

-- Votos con fecha «hasta» (pausa) y decisión aplicada por la terna.
ALTER TABLE terna_miembro ADD COLUMN hasta TEXT;
ALTER TABLE terna ADD COLUMN hasta TEXT;
