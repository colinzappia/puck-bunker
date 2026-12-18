-- Review before applying. Private, invoker-only; no client access.
create or replace function pb_intelligence.import_prospects(p_source text,p_league text,p_season text,p_rows jsonb)
returns integer language plpgsql security invoker set search_path = pg_catalog,pb_intelligence as $$
declare r jsonb; pid uuid; n integer:=0; dob date;
begin
 if p_source is null or p_source='' or jsonb_typeof(p_rows) is distinct from 'array' or jsonb_array_length(p_rows)>500 then raise exception 'Invalid batch'; end if;
 if not exists(select 1 from pb_intelligence.seasons where league=p_league and source_season_id=p_season) then raise exception 'Unknown season'; end if;
 for r in select value from jsonb_array_elements(p_rows) loop
  dob := (r->>'birthdate')::date;
  if dob is null or dob not between date '2008-09-16' and date '2009-09-15' or nullif(trim(r->>'display_name'),'') is null or nullif(trim(r->>'source_player_id'),'') is null then raise exception 'Invalid prospect'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_source||':'||p_league||':'||(r->>'source_player_id'),0));
  select player_id into pid from pb_intelligence.player_sources where source=p_source and league=p_league and source_player_id=r->>'source_player_id';
  if pid is null then
   insert into pb_intelligence.players(display_name,birthdate) values(r->>'display_name',dob) returning id into pid;
   insert into pb_intelligence.player_sources(source,league,source_player_id,player_id,retrieved_at) values(p_source,p_league,r->>'source_player_id',pid,now());
  else
   if not exists(select 1 from pb_intelligence.players where id=pid and birthdate=dob) then raise exception 'Conflicting identity'; end if;
   update pb_intelligence.player_sources set retrieved_at=now() where source=p_source and league=p_league and source_player_id=r->>'source_player_id';
  end if;
  n:=n+1;
 end loop;
 return n;
end $$;
revoke all on function pb_intelligence.import_prospects(text,text,text,jsonb) from public,anon,authenticated;
