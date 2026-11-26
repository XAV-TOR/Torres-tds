-- Feriados nacionales 2023 y 2025, ya trasladados según la Ley de Feriados (calendario del Ministerio de Turismo).
-- Hacen falta para los plazos de los procesos IR 2021 (2023) e IR 2022 (2025). Datos, no código: si una fecha no
-- coincide con el calendario oficial, se corrige aquí con una migración nueva y los plazos se recalculan solos.
-- Pendiente de validar por Xavier: 2-ene-2023 y 11-ago-2023 (traslados), y si los feriados locales de Cuenca
-- (sede de la Zonal 6) suspenden los plazos.

insert into feriado (fecha, ambito, descripcion) values
  ('2023-01-02', 'NACIONAL', 'Año Nuevo (1-ene en domingo)'),
  ('2023-02-20', 'NACIONAL', 'Carnaval'),
  ('2023-02-21', 'NACIONAL', 'Carnaval'),
  ('2023-04-07', 'NACIONAL', 'Viernes Santo'),
  ('2023-05-01', 'NACIONAL', 'Día del Trabajo'),
  ('2023-05-26', 'NACIONAL', 'Batalla de Pichincha (24-may trasladado)'),
  ('2023-08-11', 'NACIONAL', 'Primer Grito de Independencia (10-ago trasladado)'),
  ('2023-10-09', 'NACIONAL', 'Independencia de Guayaquil'),
  ('2023-11-02', 'NACIONAL', 'Día de los Difuntos'),
  ('2023-11-03', 'NACIONAL', 'Independencia de Cuenca'),
  ('2023-12-25', 'NACIONAL', 'Navidad'),
  ('2025-01-01', 'NACIONAL', 'Año Nuevo'),
  ('2025-01-02', 'NACIONAL', 'Feriado decretado (2 y 3 de enero de 2025)'),
  ('2025-01-03', 'NACIONAL', 'Feriado decretado (2 y 3 de enero de 2025)'),
  ('2025-03-03', 'NACIONAL', 'Carnaval'),
  ('2025-03-04', 'NACIONAL', 'Carnaval'),
  ('2025-04-18', 'NACIONAL', 'Viernes Santo'),
  ('2025-05-02', 'NACIONAL', 'Día del Trabajo (1-may trasladado)'),
  ('2025-05-23', 'NACIONAL', 'Batalla de Pichincha (24-may en sábado)'),
  ('2025-08-11', 'NACIONAL', 'Primer Grito de Independencia (10-ago en domingo)'),
  ('2025-10-10', 'NACIONAL', 'Independencia de Guayaquil (9-oct trasladado)'),
  ('2025-11-03', 'NACIONAL', 'Independencia de Cuenca'),
  ('2025-11-04', 'NACIONAL', 'Día de los Difuntos (2-nov en domingo)'),
  ('2025-12-25', 'NACIONAL', 'Navidad')
on conflict do nothing;
