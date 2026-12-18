create or replace function pb_intelligence.import_season(p_source text,p_league text,p_season text,p_rows jsonb)
returns integer language plpgsql security invoker set search_path=pg_catalog,pb_intelligence as $$
declare r jsonb; pid uuid; tid text; g integer; a integer; pts integer; n integer:=0;
begin
 if jsonb_typeof(p_rows) is distinct from 'array' or jsonb_array_length(p_rows)>500 then raise exception 'Invalid batch'; end if;
 for r in select value from jsonb_array_elements(p_rows) loop
 select player_id into strict pid from pb_intelligence.player_sources where source=p_source and league=p_league and source_player_id=r->>'source_player_id';
 tid:=nullif(trim(r->>'source_team_id'),'');
 g:=(r->>'goals')::integer; a:=(r->>'assists')::integer; pts:=(r->>'points')::integer;
 if tid is null or nullif(trim(r->>'team_name'),'') is null or nullif(trim(r->>'stat_type'),'') is null or (g+a<>pts) or (r->>'faceoff_wins')::integer>(r->>'faceoff_attempts')::integer then raise exception 'Invalid stats'; end if;
 insert into pb_intelligence.teams values(p_league,tid,r->>'team_name') on conflict(league,source_team_id) do update set name=excluded.name;
 insert into pb_intelligence.roster_memberships(source,league,source_player_id,source_season_id,source_team_id,position,retrieved_at) values(p_source,p_league,r->>'source_player_id',p_season,tid,r->>'position',now()) on conflict(source,league,source_player_id,source_season_id,source_team_id) do update set position=excluded.position,retrieved_at=excluded.retrieved_at;
 insert into pb_intelligence.player_seasons(player_id,league,source_season_id,source_team_id,source,stat_type,games_played,goals,assists,points,shots,plus_minus,penalty_minutes,faceoff_wins,faceoff_attempts,ice_time_seconds,retrieved_at)
 values(pid,p_league,p_season,tid,p_source,r->>'stat_type',(r->>'games_played')::integer,g,a,pts,(r->>'shots')::integer,(r->>'plus_minus')::integer,(r->>'penalty_minutes')::integer,(r->>'faceoff_wins')::integer,(r->>'faceoff_attempts')::integer,(r->>'ice_time_seconds')::numeric,now())
 on conflict(player_id,league,source_season_id,source_team_id,source,stat_type) do update set games_played=excluded.games_played,goals=excluded.goals,assists=excluded.assists,points=excluded.points,shots=excluded.shots,plus_minus=excluded.plus_minus,penalty_minutes=excluded.penalty_minutes,faceoff_wins=excluded.faceoff_wins,faceoff_attempts=excluded.faceoff_attempts,ice_time_seconds=excluded.ice_time_seconds,retrieved_at=excluded.retrieved_at;
 n:=n+1;
 end loop;
 return n;
end $$;
revoke all on function pb_intelligence.import_season(text,text,text,jsonb) from public,anon,authenticated;
