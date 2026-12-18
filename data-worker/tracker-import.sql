-- Bind a private verified JSON array. Record roster context without implying game totals.
begin;
set local standard_conforming_strings = on;
create temporary table pb_batch on commit drop as select :batch::jsonb as payload;
do $$
declare r jsonb; code_key text; tid text;
begin
 for r in select value from jsonb_array_elements((select payload from pb_batch)) loop
  code_key:=r->>'league';
  perform pg_advisory_xact_lock(hashtextextended('wikidata+tracker:'||(r->>'source_player_id'),0));
  if exists(select 1 from pb_intelligence.player_sources
            where source='wikidata+tracker' and source_player_id=r->>'source_player_id' and league<>code_key)
  then raise exception 'Cross-league identity requires review'; end if;
  tid:='tracker:'||(r->>'team');
  insert into pb_intelligence.leagues values(code_key,r->>'label',r->>'country') on conflict do nothing;
  insert into pb_intelligence.seasons values(code_key,'2026-27','2026-27','regular') on conflict do nothing;
  perform pb_intelligence.import_prospects('wikidata+tracker',code_key,'2026-27',jsonb_build_array(r));
  insert into pb_intelligence.teams values(code_key,tid,r->>'team') on conflict do nothing;
  insert into pb_intelligence.roster_memberships values('wikidata+tracker',code_key,r->>'source_player_id','2026-27',tid,r->>'position',now())
   on conflict(source,league,source_player_id,source_season_id,source_team_id)
   do update set position=excluded.position,retrieved_at=excluded.retrieved_at;
 end loop;
end $$;
select count(*) as matches from pb_intelligence.directory_rows where source='wikidata+tracker';
commit;
