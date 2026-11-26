-- Torres TDS — 002: cronología del proceso desde la orden de determinación, requerimientos con sus ítems,
-- plazos en días hábiles con ampliaciones, representante legal con vigencia y bitácora.

-- Tipos de acto que faltaban: el proceso real alterna actos del SRI y escritos del contribuyente
insert into etapa (codigo, nombre, orden) values
    ('OFICIO',          'Oficio (ampliación de plazo, atención de escrito, otros)', 3),
    ('ACTA_RECEPCION',  'Acta de recepción de información',                          3),
    ('ESCRITO',         'Escrito o trámite del contribuyente',                        3),
    ('DILIGENCIA',      'Diligencia de inspección o comparecencia',                   3),
    ('RESOLUCION_PAGO', 'Resolución de extinción, pago o remisión',                  11)
on conflict (codigo) do nothing;

alter table acto
    add column origen          text not null default 'SRI'  check (origen in ('SRI', 'CONTRIBUYENTE')),
    add column tramite         text,                    -- número de trámite del portal del SRI
    add column asunto          text,
    add column firmado_por     text,                    -- quién firma el acto o el escrito
    add column responde_a      bigint references acto(id),
    add column creado_en       timestamptz not null default now();

alter table expediente
    add column auditor_responsable text,
    add column auditor_alterno     text,
    add column contador_ejercicio  text,
    add column contador_actual     text;

-- Representante legal con vigencia: cada escrito se valida contra quien representaba a la fecha de su firma
create table representante (
    id              bigserial primary key,
    cliente_id      bigint not null references cliente(id),
    nombre          text not null,
    identificacion  text,
    desde           date,
    hasta           date,
    fuente          text                     -- dónde consta (orden, nombramiento, RUC...)
);

-- Ítems de un requerimiento de información: la trazabilidad de qué pidió el SRI y qué se entregó
create table requerimiento_item (
    id              bigserial primary key,
    acto_id         bigint not null references acto(id),     -- el requerimiento
    numero          text not null,                           -- '1', '1.1', '6'...
    descripcion     text not null,
    casilla         text,                                    -- casilla del formulario a la que se refiere, si aplica
    monto_referencia numeric(18,2),                          -- valor declarado que el SRI pide sustentar
    estado          text not null default 'POR_VERIFICAR'
                    check (estado in ('POR_VERIFICAR', 'PENDIENTE', 'PARCIAL', 'ENTREGADO', 'NO_DISPONIBLE')),
    entregado_en    bigint references acto(id),              -- escrito o trámite con que se entregó
    responsable     text,
    observacion     text,
    unique (acto_id, numero)
);

-- Una glosa puede nacer de un ítem no entregado o entregado parcialmente
alter table glosa add column origen_item_id bigint references requerimiento_item(id);

-- Plazos: el SRI fija los días hábiles en cada acto; la ampliación no puede exceder la mitad (art. 161 COA)
alter table plazo
    add column ampliacion_de   bigint references plazo(id),   -- en una ampliación, acto_id es el oficio que la concede
    add column fuente          text;                         -- de dónde sale el plazo (texto del acto)

-- Feriados nacionales 2026 (Viceministerio de Turismo / Ministerio del Trabajo). Datos, no código:
-- se actualizan con cada decreto. El 2 de enero de 2026 fue día de descanso recuperable: no se incluye.
insert into feriado (fecha, ambito, descripcion) values
    ('2026-01-01', 'NACIONAL', 'Año Nuevo'),
    ('2026-02-16', 'NACIONAL', 'Carnaval'),
    ('2026-02-17', 'NACIONAL', 'Carnaval'),
    ('2026-04-03', 'NACIONAL', 'Viernes Santo'),
    ('2026-05-01', 'NACIONAL', 'Día del Trabajo'),
    ('2026-05-25', 'NACIONAL', 'Batalla de Pichincha (trasladado del domingo 24)'),
    ('2026-08-10', 'NACIONAL', 'Primer Grito de la Independencia'),
    ('2026-10-09', 'NACIONAL', 'Independencia de Guayaquil'),
    ('2026-11-02', 'NACIONAL', 'Día de Difuntos'),
    ('2026-11-03', 'NACIONAL', 'Independencia de Cuenca'),
    ('2026-12-25', 'NACIONAL', 'Navidad')
on conflict do nothing;

-- Cronología del expediente con el estado de cada plazo
create view cronologia as
select a.id as acto_id, a.expediente_id, a.etapa, e.nombre as tipo, a.numero, a.asunto, a.origen, a.tramite,
       a.firmado_por, a.fecha_emision, a.fecha_notificacion, a.responde_a,
       p.id as plazo_id, p.dias_habiles, p.vencimiento, p.cumplido_en, p.ampliacion_de,
       case
         when p.id is null then null
         when p.cumplido_en is not null and p.cumplido_en <= p.vencimiento then 'CUMPLIDO'
         when p.cumplido_en is not null then 'CUMPLIDO_TARDE'
         when exists (select 1 from plazo q where q.ampliacion_de = p.id) then 'AMPLIADO'
         when p.vencimiento < current_date then 'VENCIDO'
         else 'EN_CURSO'
       end as estado_plazo
from acto a
join etapa e on e.codigo = a.etapa
left join plazo p on p.acto_id = a.id
order by coalesce(a.fecha_notificacion, a.fecha_emision), a.id;
