-- Feriados locales por cantón (regla 3: son datos con su fecha ya trasladada según la Ley de Feriados).
--
-- Un feriado local vale solo en su cantón. Cada plazo descuenta los feriados nacionales y los del cantón donde está
-- la autoridad o el tribunal ante el que se cumple: el del propio plazo si se indica, o el de su expediente.
-- Si los feriados locales suspenden o no los plazos tributarios es un criterio jurídico: vive en la tabla `criterio`,
-- no en el código, y queda marcado como pendiente de validación hasta que Xavier lo confirme.

alter table expediente add column canton text;          -- CUENCA, GUAYAQUIL, QUITO… (mayúsculas, sin tildes)
alter table plazo add column canton text;               -- solo si difiere del expediente

create table criterio (
    codigo         text primary key,
    valor          boolean not null,
    descripcion    text not null,
    base_legal     text,
    vigente_desde  date not null default current_date,
    validado_por   text,                                -- vacío = criterio provisional
    validado_en    date
);

insert into criterio (codigo, valor, descripcion, base_legal) values
  ('FERIADOS_LOCALES_SUSPENDEN_PLAZOS', true,
   'Los feriados locales del cantón de la autoridad o del tribunal no son días hábiles para los plazos',
   'Art. 12 del Código Tributario (días hábiles); Ley de Feriados (traslados)');

-- Fechas de descanso efectivas (ya trasladadas). Fuente: calendarios del Ministerio de Turismo / Ministerio del
-- Trabajo publicados en prensa; verificar contra el calendario oficial de cada año.
insert into feriado (fecha, ambito, descripcion) values
  ('2023-04-14', 'CUENCA',    'Fundación de Cuenca (12-abr en miércoles, trasladado al viernes)'),
  ('2023-07-24', 'GUAYAQUIL', 'Fundación de Guayaquil (25-jul en martes, trasladado al lunes)'),
  ('2023-12-08', 'QUITO',     'Fundación de Quito (6-dic en miércoles, trasladado al viernes)'),
  ('2025-04-11', 'CUENCA',    'Fundación de Cuenca (12-abr en sábado, trasladado al viernes)'),
  ('2025-07-25', 'GUAYAQUIL', 'Fundación de Guayaquil'),
  ('2025-12-05', 'QUITO',     'Fundación de Quito (6-dic en sábado, trasladado al viernes)'),
  ('2026-04-13', 'CUENCA',    'Fundación de Cuenca (12-abr en domingo, trasladado al lunes)'),
  ('2026-07-24', 'GUAYAQUIL', 'Fundación de Guayaquil (25-jul en sábado, trasladado al viernes)'),
  ('2026-12-07', 'QUITO',     'Fundación de Quito (6-dic en domingo, trasladado al lunes)');

-- Los expedientes de la Dirección Zonal 6 del SRI y los del tribunal de Cuenca (procesos 01xxx) quedan en Cuenca.
update expediente set canton = 'CUENCA'
 where canton is null and (administracion ilike '%zonal 6%' or administracion ilike '%cuenca%' or administracion ilike '%austro%');
