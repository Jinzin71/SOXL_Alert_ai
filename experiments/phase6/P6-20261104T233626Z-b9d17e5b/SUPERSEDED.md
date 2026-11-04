# Superseded

The feature-drift section (recent.feature_drift) of this run used a left-rank percentile, which puts
features with many tied values (e.g. counts that are mostly 0) at percentile 0. Fixed with mid-ranks in
commit b51bd9f and re-run as `P6-20261104T233801Z-b9d17e5b`; every other field of rate_study.json is
identical between the two runs. Kept unchanged as a record.
