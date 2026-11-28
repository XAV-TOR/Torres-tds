-- La unidad de la jurisprudencia es la CAUSA, no la sentencia suelta.
--
-- Una causa reúne sus sentencias por instancia (tribunal distrital → casación en la Corte Nacional → acción
-- extraordinaria en la Corte Constitucional). En el SATJE conserva el mismo número de proceso en todas las instancias.
-- La decisión que cuenta en la estadística es la de la última instancia; mientras la causa no esté concluida se
-- cuenta aparte como «no firme». Los precedentes obligatorios (resoluciones del Pleno) no tienen causa.

create table causa (
    id                bigserial primary key,
    numero            text not null unique,          -- número de proceso del SATJE
    actor             text,
    administracion    text,
    materia           text,
    tipo_accion       text check (tipo_accion in ('IMPUGNACION', 'DIRECTA', 'ESPECIAL', 'EXCEPCIONES', 'PAGO_INDEBIDO', 'OTRA')),
    cuantia           numeric(18,2),
    objeto            text,                          -- objeto de la controversia, en una oración
    actos_impugnados  text,
    estado            text not null default 'SIN_DATO' check (estado in
                          ('SIN_DATO', 'EN_TRIBUNAL', 'EN_CASACION', 'EN_CORTE_CONSTITUCIONAL', 'CONCLUIDA', 'ARCHIVADA')),
    expediente_id     bigint references expediente(id),
    creado_en         timestamptz not null default now()
);

alter table precedente add column causa_id bigint references causa(id);
alter table precedente add column juez_ponente text;
alter table precedente add column otros_jueces text;
alter table precedente add column voto_salvado boolean;
alter table precedente add column causal_casacion int check (causal_casacion between 1 and 5);   -- art. 268 COGEP
alter table precedente add column criterios jsonb not null default '[]';      -- [{"texto", "seccion"}] del texto oficial
alter table precedente add column jurisprudencia_citada jsonb not null default '[]';   -- [{"proceso", "organo", "fecha"}]

-- Las sentencias ya cargadas se agrupan por su número de proceso.
insert into causa (numero, actor, administracion, materia, expediente_id, estado)
select distinct on (p.proceso) p.proceso, p.actor, p.administracion, p.materia, p.expediente_id,
       case when exists (select 1 from precedente q where q.proceso = p.proceso and q.instancia <> 'TRIBUNAL_DISTRITAL')
            then 'CONCLUIDA' else 'SIN_DATO' end
from precedente p
where p.tipo = 'SENTENCIA'
order by p.proceso, p.fecha;

update precedente p set causa_id = c.id from causa c where c.numero = p.proceso and p.tipo = 'SENTENCIA';
