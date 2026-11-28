-- Patrocinados: la empresa es la unidad de la relación con la firma; sus expedientes cuelgan de ella.
-- La tabla técnica sigue llamándose `cliente` (la misma ficha que usará Torres BMS); en pantalla es «Patrocinado».

-- Reglas de plazo como datos (regla 3): la caducidad de la facultad determinadora no es una constante del código.
create table regla_plazo (
    codigo          text primary key,
    descripcion     text not null,
    cantidad        integer not null,
    unidad          text not null check (unidad in ('DIAS_HABILES', 'MESES', 'ANIOS')),
    base_legal      text not null,
    vigente_desde   date not null,
    nota            text
);
insert into regla_plazo (codigo, descripcion, cantidad, unidad, base_legal, vigente_desde, nota) values
  ('CADUCIDAD_DECLARADO', 'Caducidad de la facultad determinadora: tributo declarado', 3, 'ANIOS',
   'Código Tributario, art. 94 num. 1 (desde la fecha de la declaración)', '2005-06-14',
   'La notificación de la orden de determinación la interrumpe (art. 95). Validar con Xavier.'),
  ('CADUCIDAD_NO_DECLARADO', 'Caducidad de la facultad determinadora: tributo no declarado', 6, 'ANIOS',
   'Código Tributario, art. 94 num. 2 (desde el vencimiento del plazo para declarar)', '2005-06-14',
   'Validar con Xavier.');

-- Declaraciones presentadas por el patrocinado: base para la caducidad y para medir las glosas.
create table declaracion (
    id                  bigserial primary key,
    cliente_id          bigint not null references cliente(id),
    impuesto            text not null,
    ejercicio           integer not null,
    tipo                text not null default 'ORIGINAL' check (tipo in ('ORIGINAL', 'SUSTITUTIVA')),
    serial              text,
    fecha_presentacion  date not null,
    fuente              text,
    unique (cliente_id, impuesto, ejercicio, serial)
);

-- Personas o entidades con interés contrario al patrocinado: base del control de conflicto de intereses.
create table contraparte (
    id              bigserial primary key,
    cliente_id      bigint not null references cliente(id),
    nombre          text not null,
    identificacion  text,
    relacion        text not null,            -- p. ej. «lo demanda en el juicio 01803-2025-00565»
    fuente          text,
    unique (cliente_id, nombre, relacion)
);

-- Pendientes que no son plazos legales (sentencia por reducir a escrito, póliza por retirar…).
alter table tarea add column creado_en timestamptz not null default now();
alter table tarea add column origen text;

-- Precedentes: texto oficial (fuente pública) y ficha propia con criterio Torres, revisada por un abogado.
create table precedente (
    id              bigserial primary key,
    proceso         text not null,
    instancia       text not null check (instancia in ('TRIBUNAL_DISTRITAL', 'CORTE_NACIONAL', 'CORTE_CONSTITUCIONAL')),
    organo          text not null,
    ciudad          text,
    fecha           date not null,
    actor           text,
    administracion  text not null,            -- SRI, SENAE, GAD…
    materia         text,
    resultado       text not null check (resultado in ('FAVORABLE', 'DESFAVORABLE', 'PARCIAL')),  -- para el contribuyente
    regla           text not null,            -- la razón de la decisión, en una o dos oraciones
    resumen         text,
    fuente          text not null,            -- dónde está el texto oficial
    expediente_id   bigint references expediente(id),
    verificado_por  text,                     -- ficha revisada por un abogado (regla 4)
    verificado_en   date,
    creado_en       timestamptz not null default now(),
    unique (proceso, instancia, fecha)
);

create table precedente_causal (
    precedente_id   bigint not null references precedente(id),
    causal          text not null,            -- las mismas causales de las glosas
    resultado       text not null check (resultado in ('FAVORABLE', 'DESFAVORABLE', 'PARCIAL', 'NO_RESUELTO')),
    nota            text,
    primary key (precedente_id, causal)
);
