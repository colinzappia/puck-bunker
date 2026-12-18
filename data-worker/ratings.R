# Experimental production percentiles, not a validated overall player rating.
# Input must contain one reconciled regular-season row per player, per league.
pb_production <- function(d,min_gp=10,min_cohort=30) {
  required <- c("source_player_id","league","source_season_id","position_group","games_played","goals","assists","points","shots")
  stopifnot(all(required %in% names(d)))
  stopifnot(!anyDuplicated(d[c("source_player_id","league","source_season_id")]))
  d$ppg <- ifelse(d$games_played>0,d$points/d$games_played,NA_real_)
  d$gpg <- ifelse(d$games_played>0,d$goals/d$games_played,NA_real_)
  d$spg <- ifelse(d$games_played>0,d$shots/d$games_played,NA_real_)
  d$production_percentile <- NA_real_
  d$cohort_size <- NA_integer_
  eligible <- which(d$games_played>=min_gp & d$position_group %in% c("F","D") &
    is.finite(d$ppg)&is.finite(d$gpg)&is.finite(d$spg))
  groups <- split(eligible,interaction(d$league[eligible],d$source_season_id[eligible],d$position_group[eligible],drop=TRUE))
  pct <- function(x) 100*(rank(x,ties.method="average")-1)/(length(x)-1)
  for(i in groups) {
    d$cohort_size[i] <- length(i)
    if(length(i)<min_cohort || length(i)<2) next
    d$production_percentile[i] <- round(.5*pct(d$ppg[i])+.25*pct(d$gpg[i])+.25*pct(d$spg[i]),1)
  }
  d$model_version <- "production-v0.1"
  d
}
# No talent, scouting or projection score is inferred from box-score production.
# No cross-league equivalency, age adjustment or defensive rating is claimed.
if(sys.nframe()==0L) {
  f <- data.frame(source_player_id=as.character(1:30),league="test",source_season_id="1",
    position_group="F",games_played=20,goals=1:30,assists=1:30,points=2*(1:30),shots=3*(1:30))
  x <- pb_production(f)
  stopifnot(x$production_percentile[1]==0,x$production_percentile[30]==100,
    all(x$cohort_size==30),all(is.na(pb_production(f,min_cohort=31)$production_percentile)))
  cat("Synthetic production percentile tests passed\n")
}
