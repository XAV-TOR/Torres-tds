-- Botón «Actualizar hoy» de feriados: el sistema propone, un abogado confirma (regla 3: datos con fuente).
--
-- Dos fuentes de propuestas:
--   1. REGLA: el aniversario de cada cantón (fundación o cantonización, fecha fija) trasladado según la Ley de Feriados.
--   2. NAGER: el calendario público de date.nager.at, solo como cruce de los nacionales (no trae decretos ni locales).
-- Los días añadidos por decreto se cargan a mano con su fuente, como en Servicios Tributarios.

create table canton_aniversario (
    canton   text not null,                 -- mayúsculas, sin tildes: CUENCA
    mes      int  not null check (mes between 1 and 12),
    dia      int  not null check (dia between 1 and 31),
    motivo   text not null,
    fuente   text,
    primary key (canton, mes, dia)
);

insert into canton_aniversario (canton, mes, dia, motivo, fuente) values
  ('CUENCA',    4, 12, 'Fundación de Cuenca',    'Feriado local (Ley de Feriados); verificado 2023, 2025 y 2026'),
  ('GUAYAQUIL', 7, 25, 'Fundación de Guayaquil', 'Feriado local (Ley de Feriados); verificado 2023, 2025 y 2026'),
  ('QUITO',    12,  6, 'Fundación de Quito',     'Feriado local (Ley de Feriados); verificado 2023, 2025 y 2026');

create table feriado_propuesto (
    id            bigserial primary key,
    fecha         date not null,
    ambito        text not null,
    descripcion   text not null,
    origen        text not null check (origen in ('REGLA', 'NAGER')),
    fuente        text,
    estado        text not null default 'PROPUESTO' check (estado in ('PROPUESTO', 'ACEPTADO', 'RECHAZADO')),
    revisado_por  text,
    revisado_en   timestamptz,
    creado_en     timestamptz not null default now(),
    unique (fecha, ambito)
);
