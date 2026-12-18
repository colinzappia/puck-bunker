# Synthetic, ephemeral integration fixture. No remote requests.
source("data-worker/build-prospect-index.R")
roster <- data.frame(player_id=as.character(1:366), first_name="Fixture",last_name=as.character(1:366),
  birthdate=c("2008-09-16","2009-09-15",rep("2009-01-01",358),"2008-09-15","2009-09-16",
              "2009-02-29",NA,"2009-01-02","2009-01-02"),position="C",roster_team_id="team")
roster <- rbind(roster,transform(roster[365,],birthdate="2009-01-03"),
                transform(roster[366,],first_name="Different"))
stat <- data.frame(season_id=214,team_id="team",stat_type="regular",games_played=10,
                   goals=3,assists=4,points=7,shots=20)
stats <- list("1"=rbind(stat,transform(stat,stat_type="playoff",points=NA)),
              "2"=transform(stat,points=6),"3"=transform(stat,goals=2.5,points=6.5),
              "4"=rbind(stat,transform(stat,team_id="other")))
stage <- build_prospect_index(roster,stats,"qmjhl",214)
stage$teams <- data.frame(source_team_id="team",team_name="Fixture Team")
stopifnot(nrow(stage$index)==360,nrow(stage$memberships)==360,
          nrow(stage$metrics)==1,stage$metrics$source_player_id=="1",
          is.na(stage$metrics$production_percentile))
saveRDS(stage,"/tmp/roster.rds")
stage$metrics <- data.frame()
saveRDS(stage,"/tmp/roster-only.rds")
stage$index$birthdate[1] <- "2009-01-01"
stage$index$display_name[2] <- "Changed"
saveRDS(stage,"/tmp/conflict.rds")
