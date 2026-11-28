-- Búsqueda por texto completo en la jurisprudencia (español, sin importar tildes ni mayúsculas).
--
-- Cada precedente tiene un índice de búsqueda con pesos: A = regla, materia y causales (lo que más importa);
-- B = resumen y criterios del tribunal; C = texto oficial, actor y órgano. El índice se actualiza solo cuando cambia
-- la ficha o sus causales. Sirve para el buscador y para sugerir precedentes a cada glosa aunque las causales no
-- se llamen exactamente igual («Sin sustento documental» encuentra «Sustento documental»).

create extension if not exists unaccent;

do $$ begin
  if not exists (select 1 from pg_ts_config where cfgname = 'es') then
    create text search configuration es (copy = spanish);
    alter text search configuration es alter mapping for hword, hword_part, word with unaccent, spanish_stem;
  end if;
end $$;

alter table precedente add column busqueda tsvector;

create function precedente_indexar(pid bigint) returns void language sql as $$
  update precedente p set busqueda =
      setweight(to_tsvector('es', coalesce(p.regla, '') || ' ' || coalesce(p.materia, '') || ' ' ||
                coalesce((select string_agg(k.causal, ' ') from precedente_causal k where k.precedente_id = p.id), '')), 'A') ||
      setweight(to_tsvector('es', coalesce(p.resumen, '') || ' ' ||
                coalesce((select string_agg(c->>'texto', ' ') from jsonb_array_elements(p.criterios) c), '')), 'B') ||
      setweight(to_tsvector('es', coalesce(p.texto_oficial, '') || ' ' || coalesce(p.actor, '') || ' ' ||
                coalesce(p.organo, '') || ' ' || coalesce(p.administracion, '')), 'C')
  where p.id = pid;
$$;

create function precedente_indexar_trigger() returns trigger language plpgsql as $$
begin
  if tg_table_name = 'precedente' then
    if tg_op = 'INSERT' or new.regla is distinct from old.regla or new.resumen is distinct from old.resumen
       or new.materia is distinct from old.materia or new.criterios is distinct from old.criterios
       or new.texto_oficial is distinct from old.texto_oficial or new.actor is distinct from old.actor then
      perform precedente_indexar(new.id);
    end if;
  else
    perform precedente_indexar(coalesce(new.precedente_id, old.precedente_id));
  end if;
  return null;
end $$;

create trigger precedente_busqueda after insert or update on precedente
  for each row execute function precedente_indexar_trigger();
create trigger precedente_causal_busqueda after insert or update or delete on precedente_causal
  for each row execute function precedente_indexar_trigger();

select precedente_indexar(id) from precedente;
create index precedente_busqueda_idx on precedente using gin (busqueda);
