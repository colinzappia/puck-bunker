# PuckBunker product scope: inclusive birthdate window, not a general NHL eligibility ruling.
pb_draft_cohort <- function(d, birthdate_col="birthdate") {
  stopifnot(is.data.frame(d),birthdate_col %in% names(d))
  raw <- trimws(as.character(d[[birthdate_col]]))
  iso <- !is.na(raw) & grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$",raw)
  dob <- rep(as.Date(NA_character_),length(raw))
  dob[iso] <- as.Date(raw[iso],format="%Y-%m-%d")
  valid <- !is.na(dob) & format(dob,"%Y-%m-%d")==raw
  eligible <- valid & dob>=as.Date("2008-09-16") & dob<=as.Date("2009-09-15")
  eligible[is.na(eligible)] <- FALSE
  list(players=d[eligible,,drop=FALSE],unverified=d[!valid | is.na(valid),,drop=FALSE],
       excluded_count=sum(valid & !eligible,na.rm=TRUE))
}
# Apply before indexing, ranking, cohort statistics and report generation.
# Non-ISO dates must be normalized from verified source formats first.
if(sys.nframe()==0L) {
  f <- data.frame(birthdate=c("2008-09-15","2008-09-16","2009-09-15","2009-09-16",NA,"2009"))
  x <- pb_draft_cohort(f)
  stopifnot(nrow(x$players)==2,nrow(x$unverified)==2,x$excluded_count==2)
  cat("Draft cohort boundary tests passed\n")
}
