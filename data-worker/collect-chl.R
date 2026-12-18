# Diagnostic collector: local files only. Requires fastRhockey.
# Usage: Rscript data-worker/collect-chl.R qmjhl 2027 SEASON_ID [PLAYER_ID] [GAME_ID]
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)>=3, args[1] %in% c("qmjhl","ohl","whl"), grepl("^[0-9]{4}$",args[2]), grepl("^[0-9]+$",args[3]))
league <- args[1]; season <- as.integer(args[2]); sid <- args[3]
out <- file.path("data-private",league,paste0(season,"-",sid))
dir.create(out,recursive=TRUE,showWarnings=FALSE)
if (!requireNamespace("fastRhockey",quietly=TRUE)) stop("fastRhockey required")
call <- function(endpoint, params=list()) {
  f <- getExportedValue("fastRhockey",paste0(league,"_",endpoint))
  Sys.sleep(2)
  d <- do.call(f,params)
  if (!is.data.frame(d) || !nrow(d)) stop(paste("Empty or invalid:",endpoint))
  saveRDS(d,file.path(out,paste0(endpoint,".rds")))
  cat(endpoint,":",nrow(d),"rows;",paste(names(d),collapse=", "), "\n")
  d
}
seasons <- call("season_id")
if (!all(c("season_id","season_yr","game_type_label") %in% names(seasons))) stop("Inspect season schema")
selected <- seasons[as.character(seasons$season_id)==sid & as.character(seasons$season_yr)==as.character(season),,drop=FALSE]
if(nrow(selected)!=1 || !grepl("regular",selected$game_type_label,ignore.case=TRUE)) stop("Explicit regular season ID required")
p <- list(season_id=sid)
teams <- call("teams",p)
leaders <- call("leaders",p)
schedule <- call("schedule",p)
if(length(args)>=4 && grepl("^[0-9]+$",args[4])) call("player_stats",list(player_id=args[4]))
if(length(args)>=5 && grepl("^[0-9]+$",args[5])) {
 for(e in c("pbp","game_shifts","player_toi","game_corsi")) {
  tryCatch(call(e,list(game_id=args[5])),error=function(e) message(conditionMessage(e)))
 }
}
writeLines(c(paste("source=HockeyTech via fastRhockey"),paste("version=",packageVersion("fastRhockey")),paste("retrieved=",format(Sys.time(),tz="UTC",usetz=TRUE)),paste("season_id=",sid),"publication=not approved"),file.path(out,"provenance.txt"))
