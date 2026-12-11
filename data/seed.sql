-- Datos de demostración del Biocampus (ficticios). Contraseña de todas las cuentas: biocampus-demo
-- Idempotente: INSERT OR IGNORE con ids fijos altos para no chocar con datos reales.
-- v0.2: fundadoras (H-10), tareas con cupo y minutos (H-11, D-046), herramientas de casa y
-- específicas (K-54) y «qué se comparte» obligatorio (K-56).
BEGIN;

INSERT OR IGNORE INTO acuerdo_red (version, texto, creado) VALUES (1,
'BORRADOR para revisión del equipo humano (Armonizacion.md, cuestión 10).
1. Nos cuidamos: trato respetuoso, sin acoso ni discriminación.
2. Aquí nada se compra ni se vende: no hay precios, pagos ni puntos.
3. Aportamos con alcance claro: cada necesidad dice qué tareas, cuánto tiempo, cuántas personas y hasta cuándo.
4. Avisamos con tiempo si no podemos cumplir; retirarse no tiene sanción.
5. Usamos los datos de contacto solo para coordinar el aporte acordado.
6. Ante un problema, reportamos con un motivo; toda decisión se puede apelar.',
'2026-10-23T00:00:00+00:00');

INSERT OR IGNORE INTO usuario (id, email, password_hash, rol, creado) VALUES
 (9001, 'moderacion@demo.local', '$2b$12$MjHB3eNfEpqwpu7x42wfP.Dyfy7kShKIzqdOV..mdWnW/ydkb2CsS', 'moderadora', '2026-10-23T00:00:00+00:00'),
 (9002, 'admin@demo.local', '$2b$12$MjHB3eNfEpqwpu7x42wfP.Dyfy7kShKIzqdOV..mdWnW/ydkb2CsS', 'admin', '2026-10-23T00:00:00+00:00'),
 (9003, 'huerta@demo.local', '$2b$12$MjHB3eNfEpqwpu7x42wfP.Dyfy7kShKIzqdOV..mdWnW/ydkb2CsS', 'persona', '2026-10-23T00:00:00+00:00'),
 (9004, 'microbosque@demo.local', '$2b$12$MjHB3eNfEpqwpu7x42wfP.Dyfy7kShKIzqdOV..mdWnW/ydkb2CsS', 'persona', '2026-10-23T00:00:00+00:00'),
 (9005, 'lucia@demo.local', '$2b$12$MjHB3eNfEpqwpu7x42wfP.Dyfy7kShKIzqdOV..mdWnW/ydkb2CsS', 'persona', '2026-10-23T00:00:00+00:00'),
 (9006, 'camilo@demo.local', '$2b$12$MjHB3eNfEpqwpu7x42wfP.Dyfy7kShKIzqdOV..mdWnW/ydkb2CsS', 'persona', '2026-10-23T00:00:00+00:00'),
 (9007, 'tomas@demo.local', '$2b$12$MjHB3eNfEpqwpu7x42wfP.Dyfy7kShKIzqdOV..mdWnW/ydkb2CsS', 'persona', '2026-12-01T00:00:00+00:00');

INSERT OR IGNORE INTO perfil (usuario_id, nombre_publico, dependencia, zona, saberes, recursos, disponibilidad) VALUES
 (9001, 'Moderación Biocampus', NULL, NULL, NULL, NULL, NULL),
 (9002, 'Administración', NULL, NULL, NULL, NULL, NULL),
 (9003, 'Rosa', 'Facultad de Ciencias Agrarias', 'Ciencias Agrarias', 'Siembra de maíz nativo, compostaje', 'Palas y semillas', 'Sábados en la mañana'),
 (9004, 'Julián', 'Instituto de Estudios Ambientales', 'Museo de Historia Natural', 'Restauración ecológica', NULL, 'Martes y jueves'),
 (9005, 'Lucía', 'Diseño Gráfico', 'Artes', 'Ilustración y diseño gráfico', 'Computador con software de diseño', 'Tardes entre semana'),
 (9006, 'Camilo', 'Estadística', 'Ciencias', 'Procesamiento de datos, hojas de cálculo', NULL, 'Fines de semana'),
 (9007, 'Tomás', 'Ingeniería Agrícola', 'Ciencias Agrarias', 'Riego y compostaje', NULL, 'Sábados');

INSERT OR IGNORE INTO aceptacion_acuerdo (usuario_id, version, creado)
 SELECT id, 1, '2026-10-23T00:00:00+00:00' FROM usuario WHERE id BETWEEN 9001 AND 9007;

INSERT OR IGNORE INTO iniciativa (id, nombre, tipo, descripcion, practicas, zona, acuerdos, fundadora_id, creado) VALUES
 (9101, 'Huerta Los Pinos', 'huerta_comunitaria', 'Huerta agroecológica cuidada por estudiantes y vecinas del campus.',
  'Siembra en pacas, compostaje, sin agroquímicos.', 'Detrás de la Facultad de Ciencias Agrarias',
  'Llegar con ropa cómoda. Si no puedes venir, avisa un día antes.', 9003, '2026-10-23T00:00:00+00:00'),
 (9102, 'Microbosque Central', 'microbosque', 'Microbosque de especies nativas sembrado en 2022.',
  'Monitoreo mensual de crecimiento.', 'Junto al Museo de Historia Natural', NULL, 9004, '2026-10-23T00:00:00+00:00'),
 (9103, 'Jardín medicinal La Ruda', 'jardin_medicinal', 'Jardín en formación.', NULL, 'Cerca de Enfermería', NULL,
  9004, '2026-10-23T00:00:00+00:00');

-- Huerta Los Pinos tiene dos administradoras: Rosa (fundadora) y Tomás. Lucía pidió administrar
-- el microbosque y espera la respuesta de Julián.
INSERT OR IGNORE INTO iniciativa_miembro (iniciativa_id, usuario_id, rol, estado, propuesto_por, creado) VALUES
 (9101, 9003, 'admin', 'activo', NULL, '2026-10-23T00:00:00+00:00'),
 (9101, 9007, 'admin', 'activo', 9003, '2026-12-01T00:00:00+00:00'),
 (9102, 9004, 'admin', 'activo', NULL, '2026-10-23T00:00:00+00:00'),
 (9102, 9005, 'admin', 'pendiente', 9005, '2026-12-05T00:00:00+00:00'),
 (9103, 9004, 'admin', 'activo', NULL, '2026-10-23T00:00:00+00:00');

INSERT OR IGNORE INTO verificacion (id, iniciativa_id, nivel, evidencia, revisada_por, estado, nota, creado) VALUES
 (9201, 9101, 1, 'Existe desde 2019; la visita la moderación.', 9001, 'aprobada', 'Visitada', '2026-10-23T00:00:00+00:00'),
 (9202, 9102, 1, 'Sembrado en 2022 con el IEA.', 9001, 'aprobada', 'Visitada', '2026-10-23T00:00:00+00:00'),
 (9203, 9103, 1, 'Jardín en formación, se reúnen los viernes.', NULL, 'solicitada', NULL, '2026-10-23T00:00:00+00:00');

-- Confirmadas en el piloto (como la migración 0012 con las aprobadas de la v0.1). El jardín
-- La Ruda queda sin confirmar: publica con aviso y tope de 2 necesidades abiertas (H-1).
INSERT OR IGNORE INTO confirmacion_fundacion (iniciativa_id, nota, creado) VALUES
 (9101, 'Confirmada en la fase piloto (v0.1)', '2026-10-23T00:00:00+00:00'),
 (9102, 'Confirmada en la fase piloto (v0.1)', '2026-10-23T00:00:00+00:00');

INSERT OR IGNORE INTO proceso_iniciativa (iniciativa_id, descripcion, actualizado) VALUES
 (9103, 'Jardín en formación cerca de Enfermería. Nos reunimos los viernes a sembrar ruda, caléndula y toronjil, y a preparar el suelo con compost de la huerta.', '2026-12-01T00:00:00+00:00');

INSERT OR IGNORE INTO ofrecimiento (id, usuario_id, iniciativa_id, titulo, descripcion, categoria, zona, disponibilidad, creado) VALUES
 (9301, 9005, NULL, 'Diseño piezas gráficas', 'Afiches y piezas para redes.', 'servicio_digital', NULL, 'Tardes', '2026-10-23T00:00:00+00:00'),
 (9302, 9006, NULL, 'Proceso datos de seguimiento', 'Hojas de cálculo y gráficos simples.', 'servicio_digital', NULL, 'Fines de semana', '2026-10-23T00:00:00+00:00'),
 (9303, NULL, 9101, 'Plántulas de maíz y fríjol', 'Excedentes de la huerta para otras iniciativas.', 'material', 'Huerta Los Pinos', NULL, '2026-10-23T00:00:00+00:00');

INSERT OR IGNORE INTO necesidad (id, iniciativa_id, titulo, descripcion, categoria, modalidad, estructura, lugar,
  herramientas_casa, herramientas_especificas, lo_que_comparte, fecha_limite, creado) VALUES
 (9401, 9101, 'Jornada de siembra del sábado', 'Sembramos maíz y fríjol en las pacas nuevas.',
  'mano_de_obra', 'presencial', 'simultaneas', 'Huerta Los Pinos', 'Guantes y botella de agua',
  'Palas, pacas y semillas', 'Almuerzo compartido y plántulas para llevar', '2027-02-27', '2026-10-23T00:00:00+00:00'),
 (9402, 9101, 'Guiar el volteo del compost', NULL, 'saber', 'presencial', 'simultaneas',
  'Huerta Los Pinos', NULL, 'Horquilla', 'Aprender juntas el manejo del compost', '2027-02-20', '2026-10-23T00:00:00+00:00'),
 (9403, 9102, 'Piezas gráficas para convocar la minga', 'Tres afiches para carteleras y redes.',
  'servicio_digital', 'remota', 'secuenciales', NULL, NULL, NULL, 'Una visita guiada al microbosque', '2027-03-15',
  '2026-10-23T00:00:00+00:00'),
 (9404, 9102, 'Procesar los datos de crecimiento del microbosque', 'Tenemos tres años de mediciones en papel y hojas sueltas.',
  'servicio_digital', 'mixta', 'simultaneas', NULL, 'Computador portátil', NULL, 'Conocer el microbosque por dentro',
  '2027-03-20', '2026-10-23T00:00:00+00:00');

INSERT OR IGNORE INTO tarea (id, necesidad_id, orden, titulo, descripcion, saberes, minutos_por_sesion, sesiones,
  cupo, nivel_esfuerzo) VALUES
 (9501, 9401, 1, 'Abrir surcos en las pacas', NULL, NULL, 120, 1, 2, 'exigente'),
 (9502, 9401, 2, 'Sembrar maíz y fríjol', 'Dos semillas por hoyo, con calma.', 'siembra', 180, 1, 3, 'moderado'),
 (9503, 9401, 3, 'Regar las pacas sembradas', NULL, NULL, 45, 1, 1, 'suave'),
 (9504, 9402, 1, 'Guiar el volteo del compost', NULL, 'compostaje', 120, 1, 1, 'moderado'),
 (9505, 9403, 1, 'Boceto de los afiches', NULL, 'diseño gráfico', 90, 1, 1, 'suave'),
 (9506, 9403, 2, 'Afiches finales para carteleras y redes', NULL, 'diseño gráfico', 180, 1, 1, 'suave'),
 (9507, 9404, 1, 'Digitar las mediciones en una hoja de cálculo', NULL, 'hojas de cálculo', 180, 2, 1, 'suave'),
 (9508, 9404, 2, 'Graficar el crecimiento por especie', NULL, 'procesamiento de datos', 60, 1, 1, 'suave');

INSERT OR IGNORE INTO contacto_dato (usuario_id, canal, valor) VALUES
 (9003, 'Teléfono', '300 000 0001 (ficticio)'),
 (9004, 'Correo', 'julian@demo.local'),
 (9005, 'Teléfono', '300 000 0005 (ficticio)');

COMMIT;
