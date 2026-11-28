-- Etapa judicial: los autos, providencias y audiencias del tribunal entran a la misma cronología del expediente,
-- con su propio origen (TRIBUNAL) para distinguirlos de lo que emite el SRI y de lo que presenta el contribuyente.
insert into etapa (codigo, nombre, orden) values
    ('PROVIDENCIA', 'Auto o providencia judicial', 8),
    ('AUDIENCIA',   'Audiencia judicial',          8)
on conflict (codigo) do nothing;

alter table acto drop constraint if exists acto_origen_check;
alter table acto add constraint acto_origen_check check (origen in ('SRI', 'CONTRIBUYENTE', 'TRIBUNAL'));
