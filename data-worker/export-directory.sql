-- Private server-side read model; no browser or public grants.
create or replace view pb_intelligence.directory_rows with (security_invoker=true) as
select p.id as player_id,p.display_name,p.birthdate,r.league,r.source_season_id,
 t.name as team_name,r.position,r.source,r.source_player_id,
 s.games_played,s.goals,s.assists,s.points,s.shots,
 case when s.games_played>0 then round(s.points::numeric/s.games_played,3) end as points_per_game,
 s.retrieved_at
from pb_intelligence.players p
join pb_intelligence.player_sources ps on ps.player_id=p.id
join pb_intelligence.roster_memberships r on (r.source,r.league,r.source_player_id)=(ps.source,ps.league,ps.source_player_id)
join pb_intelligence.teams t on (t.league,t.source_team_id)=(r.league,r.source_team_id)
left join pb_intelligence.player_seasons s on (s.player_id,s.league,s.source_season_id,s.source_team_id,s.source)=(p.id,r.league,r.source_season_id,r.source_team_id,r.source) and s.stat_type='regular';
revoke all on pb_intelligence.directory_rows from public,anon,authenticated;
