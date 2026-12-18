# Run with Rscript data-worker/probe.R
# Local diagnostic only; no database writes or public redistribution.
if (!requireNamespace("fastRhockey", quietly=TRUE)) stop("Install fastRhockey from its official repository first")
exports <- getNamespaceExports("fastRhockey")
for (league in c("qmjhl","ohl","whl")) {
  cat("\nLEAGUE:",league,"\n")
  candidates <- grep(paste0("^",league,"_.*(leader|roster|player|season)"),exports,value=TRUE)
  for (name in sort(candidates)) {
    cat(name,":",paste(names(formals(getExportedValue("fastRhockey",name))),collapse=", "), "\n")
  }
  name <- paste0(league,"_schedule")
  if (name %in% exports) {
    result <- tryCatch(getExportedValue("fastRhockey",name)(season=2027),error=function(e)e)
    if (inherits(result,"error")) cat("ERROR:",conditionMessage(result),"\n")
    else { cat("Schedule rows:",NROW(result),"\n"); print(names(result)) }
  }
  Sys.sleep(2)
}
# Do not treat missing fields as zero. Confirm season and source rights before importing.
