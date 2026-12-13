-- Exposición por glosa (NIC 37): cuánto está en juego y qué tan probable es perderlo.
--
-- La calificación es PROBABLE (más probable que no: se provisiona), POSIBLE (se revela en notas) o REMOTA (no se
-- revela). El sistema SUGIERE una calificación con la jurisprudencia de la causal de la glosa; la calificación que
-- vale es la que confirma un abogado (regla 4), y queda con su historial y en la bitácora (regla 2).
--
-- Los umbrales de la sugerencia son DATOS con fecha de vigencia (regla 3), no constantes del código.

create table criterio_exposicion (
    codigo          text not null,
    descripcion     text not null,
    valor           numeric(9,4) not null,
    vigente_desde   date not null,
    nota            text,
    primary key (codigo, vigente_desde)
);

insert into criterio_exposicion (codigo, descripcion, valor, vigente_desde, nota) values
  ('MINIMO_CAUSAS', 'Causas decididas mínimas para sugerir con estadística', 3, '2026-12-13',
   'Con menos causas firmes la sugerencia es POSIBLE por falta de base. Validar con Xavier.'),
  ('UMBRAL_PROBABLE', 'Proporción de decisiones en contra desde la cual la pérdida es PROBABLE', 0.5, '2026-12-13',
   'NIC 37 §15: más probable que no (> 50 %). Las decisiones parciales cuentan como media pérdida. Validar con Xavier.'),
  ('UMBRAL_REMOTA', 'Proporción de decisiones en contra hasta la cual la pérdida es REMOTA', 0.1, '2026-12-13',
   'NIC 37 §28 y §86: posibilidad remota de salida de recursos. Validar con Xavier.');

create table glosa_calificacion (
    id              bigserial primary key,
    glosa_id        bigint not null references glosa(id),
    calificacion    text not null check (calificacion in ('PROBABLE', 'POSIBLE', 'REMOTA')),
    sugerida        text check (sugerida in ('PROBABLE', 'POSIBLE', 'REMOTA')),   -- lo que proponía el sistema
    fundamento      text,
    calificado_por  text not null,
    calificado_en   timestamptz not null default now()
);
create index glosa_calificacion_glosa_idx on glosa_calificacion (glosa_id, calificado_en desc);
