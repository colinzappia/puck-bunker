# Run from repo root; requires DBI, RPostgres, jsonlite.
# PG connection settings supplied securely via environment, never committed.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args) %in% 1:2)
stage <- readRDS(args[1]); teams <- if(length(args)==1) stage$teams else read.csv(args[2],colClasses="character")
source("data-worker/draft-eligibility.R")
i <- stage$index; m <- stage$metrics; memberships <- stage$memberships
stopifnot(is.data.frame(i),is.data.frame(m),nrow(pb_draft_cohort(i)$players)==nrow(i),
          !anyNA(i[c("league","source_season_id","source_player_id","display_name")]))
stopifnot(nrow(i)>0,nrow(i)<=500,length(unique(i$league))==1,length(unique(i$source_season_id))==1,
 !anyDuplicated(i$source_player_id),all(i$birthdate>= "2008-09-16" & i$birthdate<= "2009-09-15"))
league <- unique(i$league); sid <- unique(i$source_season_id)
stopifnot(all(c("source_team_id","team_name") %in% names(teams)),!anyDuplicated(teams$source_team_id))
if(!is.null(memberships) && nrow(memberships)){
 stopifnot(all(memberships$source_player_id %in% i$source_player_id),
           !anyDuplicated(memberships[c("source_player_id","source_team_id")]))
 memberships$team_name <- teams$team_name[match(memberships$source_team_id,teams$source_team_id)]
 stopifnot(!anyNA(memberships$team_name),all(nzchar(trimws(memberships$team_name))))
}
if(nrow(m)){
 stopifnot(!anyDuplicated(m$source_player_id))
 stopifnot(!anyNA(m[c("games_played","goals","assists","points")]),all(m$points==m$goals+m$assists),all(m$stat_type=="regular"))
 stopifnot(all(m$source_player_id %in% i$source_player_id),all(m$league==league),all(m$source_season_id==sid),all(m$source=="hockeytech"))
 m$team_name <- teams$team_name[match(m$source_team_id,teams$source_team_id)]
 m$position <- i$position[match(m$source_player_id,i$source_player_id)]
 stopifnot(!anyNA(m$team_name),all(nzchar(m$team_name)))
}
if(Sys.getenv("PB_DATA_COLLECTION_AUTHORIZED")!="yes") stop("Source permission required before database import")
con <- DBI::dbConnect(RPostgres::Postgres())
tryCatch({
 DBI::dbWithTransaction(con,{
  call <- function(fn,rows){
   sql <- paste0("select pb_intelligence.",fn,"($1,$2,$3,$4::jsonb) as n")
   result <- DBI::dbGetQuery(con,sql,params=list("hockeytech",league,sid,as.character(jsonlite::toJSON(rows,dataframe="rows",na="null"))))
   stopifnot(result$n==nrow(rows))
  }
  call("import_prospects",i[c("source_player_id","display_name","birthdate")])
  if(!is.null(memberships) && nrow(memberships)){
    # A roster is evidence of membership only. Never synthesize a season row.
    payload <- as.character(jsonlite::toJSON(memberships,dataframe="rows",na="null"))
    DBI::dbExecute(con,"
      insert into pb_intelligence.teams(league,source_team_id,name)
      select distinct $1, r->>'source_team_id', r->>'team_name'
      from jsonb_array_elements($2::jsonb) r
      on conflict(league,source_team_id) do update set name=excluded.name",
      params=list(league,payload))
    DBI::dbExecute(con,"
      insert into pb_intelligence.roster_memberships
        (source,league,source_player_id,source_season_id,source_team_id,position,retrieved_at)
      select 'hockeytech',$1,r->>'source_player_id',$2,r->>'source_team_id',r->>'position',now()
      from jsonb_array_elements($3::jsonb) r
      on conflict(source,league,source_player_id,source_season_id,source_team_id)
      do update set position=excluded.position,retrieved_at=excluded.retrieved_at",
      params=list(league,sid,payload))
  }
  if(nrow(m)) call("import_season",m)
 })
 cat("Committed identities:",nrow(i),"season rows:",nrow(m),"\n")
},finally=DBI::dbDisconnect(con))
