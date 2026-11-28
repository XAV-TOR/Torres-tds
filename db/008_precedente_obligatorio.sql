-- Precedentes jurisprudenciales obligatorios (fallos de triple reiteración, art. 185 de la Constitución).
-- Se guardan junto a las sentencias, marcados como obligatorios y con su vigencia: el Pleno puede dejarlos sin efecto.
alter table precedente add column tipo text not null default 'SENTENCIA'
    check (tipo in ('SENTENCIA', 'PRECEDENTE_OBLIGATORIO'));
alter table precedente add column vigente boolean not null default true;
alter table precedente add column derogado_por text;
alter table precedente add column texto_oficial text;     -- punto de derecho tal como lo publica la fuente oficial
