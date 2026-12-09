# Independent R `survey` oracle for benchmarks/synthetic/study_a_weighted_brand.
# NOT RUN YET: R is not installed on the build machine (see R_README.md).
#
#   Rscript benchmarks/oracle/survey_oracle.R            # from the repo root
#   .venv/bin/python benchmarks/oracle/compare_r_oracle.py
#
# Writes benchmarks/oracle/r_oracle_study_a.csv with one line per (table, column, row, statistic).
# Point estimates (weighted %, weighted means, NPS, weighted bases) and the Kish effective base must
# match expected.json to 1e-9. Standard errors from svymean are Taylor-linearisation (with-replacement)
# and are expected to DIFFER from the Kish-based SEs in expected.json; they are written for information
# and for the linearisation cross-check described in research/statistical_methods_review.md section 2.2.

suppressPackageStartupMessages(library(survey))
options(survey.lonely.psu = "fail", digits = 15)

root <- if (file.exists("benchmarks")) "." else "../.."
d <- read.csv(file.path(root, "benchmarks/synthetic/study_a_weighted_brand/data.csv"),
              na.strings = "", stringsAsFactors = FALSE)
cat("rows in file:", nrow(d), "\n")

# STAT-R02: weight <= 0 or missing is excluded from everything (do it BEFORE svydesign: survey
# refuses zero weights in some functions and would keep them in n otherwise).
d <- d[!is.na(d$weight) & d$weight > 0, ]
cat("respondents in universe:", nrow(d), " sum w:", sprintf("%.10f", sum(d$weight)), "\n")

# Banner columns (study_def.json): Total, gender 1/2, age 1..4, bought X/Y/Z (overlapping, from Q3_k == 1)
banner <- list(
  TOTAL    = rep(TRUE, nrow(d)),
  gender_1 = d$gender %in% 1, gender_2 = d$gender %in% 2,
  age_1 = d$age_band %in% 1, age_2 = d$age_band %in% 2, age_3 = d$age_band %in% 3, age_4 = d$age_band %in% 4,
  bought_X = d$Q3_1 %in% 1, bought_Y = d$Q3_2 %in% 1, bought_Z = d$Q3_3 %in% 1
)

out <- list()
emit <- function(tab, col, row, stat, value) {
  out[[length(out) + 1]] <<- data.frame(table = tab, column = col, row = row, statistic = stat,
                                        value = sprintf("%.15g", value), stringsAsFactors = FALSE)
}
kish <- function(w) sum(w)^2 / sum(w^2)

# One design for everyone; domains are analysed with subset() so the design (and the
# linearisation variance) is computed correctly for domains.
d$one <- 1
des <- svydesign(ids = ~1, weights = ~weight, data = d)

# Generic: weighted % of indicator `ind` within base `base`, per banner column.
prop_table <- function(tab, base, rows) {
  for (col in names(banner)) {
    m <- base & banner[[col]]
    n <- sum(m)
    emit(tab, col, "", "unweighted_base", n)
    if (n == 0) next
    emit(tab, col, "", "weighted_base", sum(d$weight[m]))
    emit(tab, col, "", "effective_base", kish(d$weight[m]))
    for (r in names(rows)) {
      # add the indicator to the FULL design, then take the domain (subset after update)
      sub <- subset(update(des, ind = as.numeric(rows[[r]])), m)
      est <- svymean(~ind, sub, deff = "replace")
      emit(tab, col, r, "pct", 100 * coef(est)[["ind"]])
      emit(tab, col, r, "se_linearisation_pct", 100 * SE(est)[["ind"]])
      emit(tab, col, r, "deff_replace", deff(est)[["ind"]])
      p <- coef(est)[["ind"]]
      if (p > 0 && p < 1) {
        # Korn-Graubard ("beta") interval: the planned complex-design CI (STAT-R14 notes)
        ci <- svyciprop(~I(ind == 1), sub, method = "beta")
        emit(tab, col, r, "ci_kg_low", attr(ci, "ci")[[1]])
        emit(tab, col, r, "ci_kg_high", attr(ci, "ci")[[2]])
      }
    }
  }
}

# ---- A02: Q1, base valid (codes 1-4; 99 = DK and blank excluded)
valid_q1 <- d$Q1 %in% 1:4
prop_table("A02", valid_q1, list(net_xyz = d$Q1 %in% 1:3, c1 = d$Q1 %in% 1, c2 = d$Q1 %in% 2,
                                 c3 = d$Q1 %in% 3, c4 = d$Q1 %in% 4))

# ---- A01: Q1, base answering (DK kept)
ans_q1 <- d$Q1 %in% c(1:4, 99)
prop_table("A01", ans_q1, list(net_xyz = d$Q1 %in% 1:3, c1 = d$Q1 %in% 1, c2 = d$Q1 %in% 2,
                               c3 = d$Q1 %in% 3, c4 = d$Q1 %in% 4, c99 = d$Q1 %in% 99))

# ---- A06: Q2, asked if Q1 in 1:3, base valid; plus weighted mean
asked_q2 <- d$Q1 %in% 1:3
valid_q2 <- asked_q2 & d$Q2 %in% 1:5
prop_table("A06", valid_q2, list(net_t2b = d$Q2 %in% 4:5, c1 = d$Q2 %in% 1, c2 = d$Q2 %in% 2,
                                 c3 = d$Q2 %in% 3, c4 = d$Q2 %in% 4, c5 = d$Q2 %in% 5))
# ---- A03 total / A04 asked bases: only the base sizes differ; percentages for the blank row
prop_table("A03", rep(TRUE, nrow(d)), list(c4 = d$Q2 %in% 4 & asked_q2, c99 = d$Q2 %in% 99 & asked_q2,
                                           blank = !(asked_q2 & d$Q2 %in% c(1:5, 99))))
prop_table("A04", asked_q2, list(c4 = d$Q2 %in% 4, blank = !(d$Q2 %in% c(1:5, 99))))

mean_table <- function(tab, base, var) {
  for (col in names(banner)) {
    m <- base & banner[[col]]
    if (sum(m) < 2) next
    sub <- subset(des, m)
    f <- as.formula(paste0("~", var))
    est <- svymean(f, sub)
    emit(tab, col, "__mean", "mean", coef(est)[[1]])
    emit(tab, col, "__mean", "se_linearisation", SE(est)[[1]])
    w <- d$weight[m]; x <- d[[var]][m]; e <- kish(w); mu <- sum(w * x) / sum(w)
    # STAT-R12 reproduced in R for a second-language check of the Kish SE
    s2 <- sum(w * (x - mu)^2) / sum(w) * e / (e - 1)
    emit(tab, col, "__mean", "sd_kish", sqrt(s2))
    emit(tab, col, "__mean", "se_kish", sqrt(s2 / e))
    emit(tab, col, "__mean", "stats_effective_base", e)
  }
}
mean_table("A06", valid_q2, "Q2")

# ---- A07: Q3 MR, base answering = any member non-blank
q3 <- d[, c("Q3_1", "Q3_2", "Q3_3", "Q3_4")]
ans_q3 <- rowSums(!is.na(q3)) > 0
prop_table("A07", ans_q3, list(net_xyz = (d$Q3_1 %in% 1) | (d$Q3_2 %in% 1) | (d$Q3_3 %in% 1),
                               m1 = d$Q3_1 %in% 1, m2 = d$Q3_2 %in% 1, m3 = d$Q3_3 %in% 1, m4 = d$Q3_4 %in% 1))

# ---- A09: NPS = weighted mean of score {+100 promoter, 0 passive, -100 detractor} over valid 0..10
valid_q4 <- d$Q4 %in% 0:10
d$nps_score <- ifelse(d$Q4 %in% 9:10, 100, ifelse(d$Q4 %in% 0:6, -100, 0))
des <- update(des, nps_score = d$nps_score)
for (col in names(banner)) {
  m <- valid_q4 & banner[[col]]
  if (sum(m) < 2) next
  est <- svymean(~nps_score, subset(des, m))
  emit("A09", col, "__nps", "nps", coef(est)[[1]])
  emit("A09", col, "__nps", "se_linearisation", SE(est)[[1]])
}

# ---- A10: numeric Q5, 999 refused and blanks excluded
valid_q5 <- !is.na(d$Q5) & d$Q5 != 999
mean_table("A10", valid_q5, "Q5")

res <- do.call(rbind, out)
write.csv(res, file.path(root, "benchmarks/oracle/r_oracle_study_a.csv"), row.names = FALSE)
cat("wrote", nrow(res), "lines; R", R.version.string, "; survey", as.character(packageVersion("survey")), "\n")
