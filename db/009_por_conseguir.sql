-- Jurisprudencia: lista «Por conseguir», bandeja de entrada y contraste con fuentes externas.
--
-- Flujo: un abogado ve una sentencia útil en un buscador (La Corte Dice, Lexis) y la anota aquí con el resultado que
-- ese buscador le atribuye. Luego baja el texto OFICIAL (SATJE, Registro Oficial, CNJ) a la bandeja; el sistema lo lee,
-- lo guarda con su huella y propone la ficha. La ficha la redacta la firma; el buscador externo solo sirve de radar y
-- de control: si su resultado no coincide con el nuestro, hay una discrepancia que un abogado debe revisar.

create table sentencia_pendiente (
    id                bigserial primary key,
    proceso           text not null unique,         -- número de proceso tal como lo publica la fuente oficial
    causal            text,                          -- la misma causal de las glosas
    fuente_hallazgo   text not null check (fuente_hallazgo in
                          ('LA_CORTE_DICE', 'LEXIS', 'SATJE', 'REGISTRO_OFICIAL', 'CNJ', 'BANDEJA', 'OTRA')),
    resultado_externo text check (resultado_externo in ('FAVORABLE', 'DESFAVORABLE', 'PARCIAL')),
    nota              text,
    estado            text not null default 'PENDIENTE' check (estado in
                          ('PENDIENTE', 'DESCARGADA', 'FICHADA', 'VALIDADA', 'DESCARTADA')),
    archivo           text,                          -- ruta dentro de la carpeta de jurisprudencia
    huella            text,                          -- SHA-256 del PDF oficial
    propuesta         jsonb,                         -- datos que el lector sacó del PDF, para redactar la ficha
    precedente_id     bigint references precedente(id),
    anotado_por       text not null,
    creado_en         timestamptz not null default now()
);

alter table precedente add column archivo text;
alter table precedente add column huella text;

-- Lo que dice una fuente externa de una ficha nuestra. Solo hechos (resultado, fecha, órgano), anotados caso por caso.
create table precedente_contraste (
    id             bigserial primary key,
    precedente_id  bigint not null references precedente(id),
    fuente         text not null,                    -- LA_CORTE_DICE, LEXIS…
    campo          text not null default 'resultado' check (campo in ('resultado', 'fecha', 'organo', 'materia')),
    valor_externo  text not null,
    revisado_por   text not null,
    revisado_en    date not null default current_date,
    nota           text,
    unique (precedente_id, fuente, campo)
);

create view precedente_discrepancia as
select c.id, c.precedente_id, p.proceso, c.fuente, c.campo, c.valor_externo,
       case c.campo when 'resultado' then p.resultado when 'fecha' then p.fecha::text
                    when 'organo' then p.organo else p.materia end as valor_propio,
       c.revisado_por, c.revisado_en, c.nota
from precedente_contraste c
join precedente p on p.id = c.precedente_id
where upper(trim(c.valor_externo)) is distinct from upper(trim(
       case c.campo when 'resultado' then p.resultado when 'fecha' then p.fecha::text
                    when 'organo' then p.organo else p.materia end));
