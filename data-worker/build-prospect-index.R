# Local private staging only; no publishing or database writes.
source("data-worker/draft-eligibility.R")
source("data-worker/normalize-player.R")
source("data-worker/ratings.R")
build_prospect_index <- function(roster, stats, league, season_id) {
  stopifnot(all(c("player_id","first_name","last_name","birthdate","position") %in% names(roster)))
  roster <- roster[!is.na(roster$player_id),,drop=FALSE]
  dates <- split(as.character(roster$birthdate),roster$player_id)
  conflicts <- names(Filter(function(x) length(unique(na.omit(x)))>1,dates))
  roster <- roster[!duplicated(roster$player_id),,drop=FALSE]
  roster$birthdate[roster$player_id %in% conflicts] <- NA
  eligible <- pb_draft_cohort(roster)$players
  index <- data.frame(source_player_id=as.character(eligible$player_id),
    display_name=trimws(paste(eligible$first_name,eligible$last_name)),
    birthdate=as.character(eligible$birthdate),league=rep(league,nrow(eligible)),
    source_season_id=rep(as.character(season_id),nrow(eligible)),
    position=as.character(eligible$position),stringsAsFactors=FALSE)
  index$position_group <- ifelse(toupper(index$position) %in% c("C","LW","RW","F","FORWARD"),"F",
    ifelse(toupper(index$position) %in% c("D","LD","RD","DEFENSE","DEFENCE","DEFENSEMAN","DEFENCEMAN"),"D",NA_character_))
  # stats is a named list of raw source tables keyed by source player ID.
  # Ambiguous traded-player totals are withheld, not silently summed.
  metrics <- lapply(index$source_player_id,function(id){
    tryCatch({
      d <- normalize_player(stats[[id]],league,id,season_id)
      d <- d[d$stat_type=="regular",,drop=FALSE]
      if(nrow(d)!=1) stop("Ambiguous regular season rows")
      d
    },error=function(e) NULL)
  })
  ok <- !vapply(metrics,is.null,logical(1))
  index$stats_status <- ifelse(ok,"available","unverified")
  if(any(ok)){
    d <- do.call(rbind,metrics[ok])
    d$position_group <- index$position_group[match(d$source_player_id,index$source_player_id)]
    d <- pb_production(d)
    # Avoid cohort selection bias: suppress rankings until every eligible record has been reconciled.
    if(!all(ok)) d$production_percentile <- NA_real_
  } else d <- data.frame()
  list(index=index,metrics=d,coverage=list(eligible=nrow(index),reconciled=sum(ok)))
}
