# Run from repo root; requires DBI, RPostgres, jsonlite.
# PG connection settings supplied securely via environment, never committed.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args) %in% 1:2)
stage <- readRDS(args[1]); teams <- if(length(args)==1) stage$teams else read.csv(args[2],colClasses="character")
i <- stage$index; m <- stage$metrics
stopifnot(nrow(i)>0,nrow(i)<=500,length(unique(i$league))==1,length(unique(i$source_season_id))==1,
 !anyDuplicated(i$source_player_id),all(i$birthdate>= "2008-09-16" & i$birthdate<= "2009-09-15"))
league <- unique(i$league); sid <- unique(i$source_season_id)
stopifnot(all(c("source_team_id","team_name") %in% names(teams)),!anyDuplicated(teams$source_team_id))
if(nrow(m)){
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
  if(nrow(m)) call("import_season",m)
 })
 cat("Committed identities:",nrow(i),"season rows:",nrow(m),"\n")
},finally=DBI::dbDisconnect(con))
