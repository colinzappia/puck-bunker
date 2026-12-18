-- Draft migration; not applied. No public access until source rights are confirmed.
create schema if not exists pb_intelligence;
revoke all on schema pb_intelligence from public, anon, authenticated;
create table pb_intelligence.leagues (
 code text primary key, name text not null, country text
);
create table pb_intelligence.seasons (
 league text references pb_intelligence.leagues(code), source_season_id text,
 label text not null, game_type text not null,
 primary key(league,source_season_id)
);
create table pb_intelligence.players (
 id uuid primary key default gen_random_uuid(), display_name text not null,
 birthdate date not null check (birthdate between date '2008-09-16' and date '2009-09-15')
);
create table pb_intelligence.player_sources (
 source text, league text references pb_intelligence.leagues(code), source_player_id text,
 player_id uuid not null references pb_intelligence.players(id),
 retrieved_at timestamptz not null,
 primary key(source,league,source_player_id)
);
create table pb_intelligence.teams (
 league text references pb_intelligence.leagues(code), source_team_id text, name text not null,
 primary key(league,source_team_id)
);
create table pb_intelligence.player_seasons (
 player_id uuid references pb_intelligence.players(id), league text, source_season_id text,
 source_team_id text, source text, stat_type text,
 games_played integer check(games_played>=0), goals integer check(goals>=0),
 assists integer check(assists>=0), points integer check(points>=0),
 shots integer check(shots>=0), plus_minus integer, penalty_minutes integer,
 faceoff_wins integer, faceoff_attempts integer, ice_time_seconds numeric,
 retrieved_at timestamptz not null, source_payload jsonb,
 foreign key(league,source_season_id) references pb_intelligence.seasons,
 foreign key(league,source_team_id) references pb_intelligence.teams,
 primary key(player_id,league,source_season_id,source_team_id,source,stat_type)
);
alter table pb_intelligence.leagues enable row level security;
alter table pb_intelligence.seasons enable row level security;
alter table pb_intelligence.players enable row level security;
alter table pb_intelligence.player_sources enable row level security;
alter table pb_intelligence.teams enable row level security;
alter table pb_intelligence.player_seasons enable row level security;
-- No client policies or grants. Missing metrics remain NULL.
-- Cross-league identity linking requires verified evidence; never merge by name alone.

create table pb_intelligence.roster_memberships (
 source text, league text, source_player_id text, source_season_id text, source_team_id text,
 position text, retrieved_at timestamptz not null,
 foreign key(source,league,source_player_id) references pb_intelligence.player_sources,
 foreign key(league,source_season_id) references pb_intelligence.seasons,
 foreign key(league,source_team_id) references pb_intelligence.teams,
 primary key(source,league,source_player_id,source_season_id,source_team_id)
);
create table pb_intelligence.production_ratings (
 player_id uuid references pb_intelligence.players(id), league text, source_season_id text,
 model_version text, position_group text not null check(position_group in ('F','D')),
 cohort_size integer not null check(cohort_size>=30),
 percentile numeric not null check(percentile between 0 and 100),
 calculated_at timestamptz not null,
 foreign key(league,source_season_id) references pb_intelligence.seasons,
 primary key(player_id,league,source_season_id,model_version)
);
create index pb_players_name_idx on pb_intelligence.players(lower(display_name));
alter table pb_intelligence.roster_memberships enable row level security;
alter table pb_intelligence.production_ratings enable row level security;
revoke all on all tables in schema pb_intelligence from public, anon, authenticated;
