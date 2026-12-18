# Pure transformation; no network or database writes.
normalize_player <- function(d, league, player_id, season_id, retrieved_at=Sys.time()) {
  stopifnot(is.data.frame(d), league %in% c("qmjhl","ohl","whl"),
            length(player_id)==1,!is.na(player_id))
  required <- c("season_id","team_id","stat_type","games_played","goals","assists","points")
  stopifnot(all(required %in% names(d)))
  d <- d[!is.na(d$season_id)&as.character(d$season_id)==as.character(season_id),,drop=FALSE]
  if(!nrow(d)) stop("No matching season")
  num <- function(n, nonnegative=TRUE) {
    if(!n %in% names(d)) return(rep(NA_real_,nrow(d)))
    raw <- trimws(as.character(d[[n]]))
    x <- suppressWarnings(as.numeric(raw))
    bad <- !is.na(raw)&!raw %in% c("","-","--","NA","N/A")&!is.finite(x)
    if(any(bad)) stop(paste("Invalid numeric field",n))
    if(any(x!=trunc(x),na.rm=TRUE)) stop("Fractional count")
    if(nonnegative && any(x<0,na.rm=TRUE)) stop(paste("Negative field",n))
    x
  }
  out <- data.frame(source="hockeytech",league=league,
    source_player_id=as.character(player_id),source_season_id=as.character(d$season_id),
    source_team_id=as.character(d$team_id),stat_type=as.character(d$stat_type),
    games_played=num("games_played"),goals=num("goals"),assists=num("assists"),
    points=num("points"),shots=num("shots"),plus_minus=num("plus_minus",FALSE),
    penalty_minutes=num("penalty_minutes"),faceoff_wins=num("faceoff_wins"),
    faceoff_attempts=num("faceoff_attempts"),retrieved_at=format(retrieved_at,tz="UTC",usetz=TRUE))
  keys <- out[c("source_team_id","stat_type")]
  if(anyNA(keys)||any(keys$source_team_id=="")||any(keys$stat_type=="")||anyDuplicated(keys)) stop("Ambiguous team/stat rows; review before import")
  if(anyNA(out[c("games_played","goals","assists","points")])) stop("Incomplete scoring row")
  if(any(out$games_played==0 & out$points>0) || any(out$goals>out$shots,na.rm=TRUE)) stop("Impossible scoring row")
  if(any(out$goals+out$assists!=out$points,na.rm=TRUE)) stop("Scoring reconciliation failed")
  if(any(out$faceoff_wins>out$faceoff_attempts,na.rm=TRUE)) stop("Faceoff reconciliation failed")
  out
}
# Do not infer TOI units, merge player identities, or sum aggregate and team rows.
# Synthetic regression tests (run with Rscript).
if(sys.nframe()==0L) {
  fixture <- data.frame(season_id=214,team_id=1,stat_type="test",games_played=5,goals=2,assists=3,points=5)
  x <- normalize_player(fixture,"qmjhl","test",214)
  stopifnot(nrow(x)==1,is.na(x$shots),x$points==5)
  fixture$points <- 6
  stopifnot(inherits(try(normalize_player(fixture,"qmjhl","test",214),silent=TRUE),"try-error"))
  cat("Synthetic normalization tests passed\n")
}
