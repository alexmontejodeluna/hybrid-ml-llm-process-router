load("bank_calls.rda")
d <- unclass(bank_calls)
stopifnot(length(d$Calls) == 164 * 169, length(d$DateTime) == length(d$Calls))
day <- format(d$DateTime, "%d/%m/%Y", tz="UTC")
times <- sub("^0", "", format(d$DateTime, "%H:%M", tz="UTC"))
date_labels <- unique(day)
labels <- unique(times)
print(c(length(date_labels), length(labels), head(date_labels, 1), tail(date_labels, 1)))
stopifnot(length(labels)==169, length(date_labels)==164,
          all(times==rep(labels,164)), all(day==rep(date_labels, each=169)))
# Match the original text file's unpadded first date.
date_labels[1] <- sub("^0", "", sub("/0", "/", date_labels[1]))
writeLines(paste(date_labels,collapse="\t"),"callcenter.txt")
grid <- matrix(d$Calls, nrow=169)
write.table(cbind(labels, grid), file="callcenter.txt", row.names=FALSE,
            col.names=FALSE, sep="\t", quote=FALSE, append=TRUE)
