# Boundary cases, frozen v1: agents package `agents` with `configs/config.yaml`

60 Boundary cases (mixed sites at a doped-patch edge), made with `generate_dataset.py --boundary 60 --boundary-only` (seed 250). The right answer is **Inconclusive** every time, before and after follow-ups: the peak moved left by 0.06 eV or more and nitrogen is present, but the peak is broader, not narrower. The rows come from the same 4 maps as practice and exam (every row, no block split), so this is a new case type, not new data. These thresholds were NOT tuned on these cases.

## One measurement: 29/60 = 48.3% right

| true \ predicted | Consistent | Distinct | Inconclusive |
|---|---|---|---|
| Consistent | 0 | 0 | 0 |
| Distinct | 0 | 0 | 0 |
| Inconclusive | 0 | 31 | 29 |

Called Distinct (the costly mistake here): 31

## After follow-ups: 28/60 = 46.7% right

| true \ predicted | Consistent | Distinct | Inconclusive |
|---|---|---|---|
| Consistent | 0 | 0 | 0 |
| Distinct | 0 | 0 | 0 |
| Inconclusive | 0 | 32 | 28 |

Called Distinct (the costly mistake here): 32

## In plain words

32 of 60 cases were called wrong after follow-ups; the rules behind them: distinct_strong 31, distinct 1.
Rule names are the Orchestrator's (agents/orchestrator/orchestrator.py RULES). distinct_strong means 'peak moved far left and nitrogen is present', and it ignores the width, so it cannot see that a Boundary peak got broader. not_narrow means 'moved left with nitrogen, but not narrower', the right call here.

## Which rule decided

| rule | first call | after follow-ups |
|---|---|---|
| distinct_strong | 30 | 31 |
| not_narrow | 28 | 25 |
| grey_zone | 1 | 3 |
| distinct | 1 | 1 |

## Per map

| map | cases | right (one measurement) | right (after follow-ups) | first-call rules |
|---|---|---|---|---|
| 4b | 19 | 11/19 | 11/19 | not_narrow 11, distinct_strong 8 |
| 5b | 18 | 11/18 | 11/18 | not_narrow 11, distinct_strong 6, distinct 1 |
| 5c | 23 | 7/23 | 6/23 | distinct_strong 16, not_narrow 6, grey_zone 1 |

Width ratio as measured by the Spectroscopy agent: 1/60 cases looked narrower than 0.95.

## Every case

| case | map | shift (eV) | width ratio | N present | first call (rule) | after follow-ups (rule) |
|---|---|---|---|---|---|---|
| B0001 | 5c | -0.195 | 1.58 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0002 | 4b | -0.085 | 1.07 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0003 | 5b | -0.074 | 0.95 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0004 | 5c | -0.175 | 1.85 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0005 | 5c | -0.068 | 1.34 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0006 | 5b | -0.100 | 1.04 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0007 | 5b | -0.110 | 1.02 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0008 | 4b | -0.066 | 1.11 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0009 | 4b | -0.080 | 1.14 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0010 | 5b | -0.100 | 1.05 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0011 | 4b | -0.081 | 1.12 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0012 | 5b | -0.061 | 1.00 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0013 | 5c | -0.070 | 1.29 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0014 | 4b | -0.066 | 1.11 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0015 | 4b | -0.062 | 1.12 | True | Inconclusive (not_narrow) | Inconclusive (grey_zone) |
| B0016 | 5b | -0.071 | 1.04 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0017 | 5c | -0.223 | 1.16 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0018 | 5c | -0.118 | 1.26 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0019 | 5b | -0.072 | 0.98 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0020 | 4b | -0.061 | 1.09 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0021 | 5b | -0.064 | 1.00 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0022 | 4b | -0.076 | 1.10 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0023 | 5c | -0.074 | 1.31 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0024 | 5c | -0.084 | 1.31 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0025 | 5b | -0.088 | 1.13 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0026 | 5c | -0.147 | 1.98 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0027 | 4b | -0.066 | 1.05 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0028 | 5c | -0.168 | 1.82 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0029 | 5c | -0.075 | 1.46 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0030 | 5c | -0.105 | 1.76 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0031 | 4b | -0.070 | 1.01 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0032 | 5b | -0.076 | 1.22 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0033 | 4b | -0.071 | 1.14 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0034 | 4b | -0.116 | 0.97 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0035 | 5c | -0.231 | 1.22 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0036 | 5c | -0.058 | 1.28 | True | Inconclusive (grey_zone) | Inconclusive (grey_zone) |
| B0037 | 5c | -0.113 | 1.16 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0038 | 5b | -0.106 | 1.01 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0039 | 5b | -0.069 | 0.95 | True | Distinct (distinct) | Distinct (distinct) |
| B0040 | 5c | -0.090 | 1.60 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0041 | 5c | -0.077 | 1.29 | True | Inconclusive (not_narrow) | Distinct (distinct_strong) |
| B0042 | 5b | -0.101 | 1.06 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0043 | 4b | -0.100 | 1.07 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0044 | 5c | -0.218 | 1.27 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0045 | 5c | -0.130 | 1.69 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0046 | 5b | -0.066 | 1.25 | True | Inconclusive (not_narrow) | Inconclusive (grey_zone) |
| B0047 | 5b | -0.077 | 1.16 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0048 | 4b | -0.110 | 0.98 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0049 | 4b | -0.070 | 1.01 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0050 | 4b | -0.111 | 0.98 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0051 | 5c | -0.132 | 1.20 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0052 | 5c | -0.068 | 1.29 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0053 | 5b | -0.077 | 1.20 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0054 | 4b | -0.061 | 1.11 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0055 | 5c | -0.139 | 1.09 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0056 | 4b | -0.115 | 0.97 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0057 | 5c | -0.206 | 1.41 | True | Distinct (distinct_strong) | Distinct (distinct_strong) |
| B0058 | 5b | -0.075 | 0.96 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0059 | 4b | -0.064 | 1.05 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
| B0060 | 5b | -0.064 | 1.03 | True | Inconclusive (not_narrow) | Inconclusive (not_narrow) |
