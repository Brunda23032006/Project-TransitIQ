# Analytics methodology

Everything the analytics engine computes, with the exact rule and where it lives in the code. Each constant lives in the module that uses it (weights in `rankings.py`, thresholds in `deterioration.py`, slots in `time_analysis.py`). `GET /analytics/methodology` returns them all at runtime.

## 1. Data flow

```
feedback table ──SELECT (filters in SQL)──▶ pandas DataFrame ──▶ derived columns ──▶ aggregations
                  overview.load_feedback()                        is_complaint
                                                                  is_severe
                                                                  hour, time_slot
                                                                  date
```

`backend/app/analytics/overview.py::load_feedback` is the only place SQL becomes a DataFrame. Every other function accepts that frame. An empty result returns a typed empty frame with all columns present, so no downstream `groupby` raises `KeyError` on a route with no feedback.

## 2. Complaint and severity

File: `backend/app/analytics/severity.py`

**Low rating:** a rating ≤ 2 on the 1–5 scale.

**Complaint:** feedback whose `overall_rating` is low.

**Severity:** for a complaint, count how many of the five ratings (overall + four dimensions) are low.

| `overall_rating` | low ratings out of 5 | severity | complaint? | severe? |
|---|---|---|---|---|
| 3, 4 or 5 | any | `low` | no | no |
| 1 or 2 | 1–2 | `medium` | yes | no |
| 1 or 2 | 3–4 | `high` | yes | yes |
| 1 or 2 | 5 | `critical` | yes | yes |

Why the overall rating decides complaint status: the first version counted *any* low rating as a complaint. With five roughly independent ratings that fires almost always — on the seeded data it labelled **98%** of feedback a complaint, so complaint rate could not distinguish routes. A passenger who rates a trip 4/5 overall but 2/5 on crowding is reporting one weak dimension, not filing a complaint.

Why severity still uses all five: a passenger unhappy overall but fine with the driver and cleanliness is a different problem from one who marks every dimension 1–2.

Test: `tests/test_feedback.py::test_complaint_and_low_severity_are_the_same_statement` checks every combination.

## 3. Rating averages

File: `backend/app/analytics/overview.py::rating_summary`

Plain arithmetic means of each of the five rating columns, rounded to 2 dp. `None` (not `NaN`) when there is no data.

## 4. Complaint counts

File: `overview.py::complaint_summary`

| Field | Definition |
|---|---|
| `total_feedback` | row count |
| `total_complaints` | rows where `is_complaint` |
| `complaints_this_month` | complaints with `submitted_at` ≥ first day of the current calendar month |
| `complaints_this_week` | complaints with `submitted_at` ≥ Monday 00:00 of the current ISO week |
| `severe_complaints` | rows where severity ∈ {high, critical} |
| `complaint_rate` | `total_complaints / total_feedback` (0 when no feedback) |
| `severe_rate` | `severe_complaints / total_feedback` |

## 5. Category and severity distributions

File: `overview.py::category_breakdown`, `severity.py::severity_breakdown`

Category counts are over **complaints only** by default (`complaints_only=True`), because a category on a 5-star review is not an issue. All six categories are always returned, at zero if absent, so charts have a stable shape.

Severity counts are over all feedback, including `low`, so the chart shows the complaint / non-complaint split.

## 6. Top issues

File: `overview.py::top_issues`

The `limit` (default 2) most frequent complaint categories, **excluding `Other`**. Naming "Other" as a route's top issue tells the operator nothing actionable.

## 7. Time slots

File: `time_analysis.py::TIME_SLOTS`, `time_slot_breakdown`, `worst_time_slot`

| Key | Label | Hours |
|---|---|---|
| `06_08` | 6-8 AM | 6 ≤ h < 8 |
| `08_10` | 8-10 AM | 8 ≤ h < 10 |
| `10_13` | 10 AM-1 PM | 10 ≤ h < 13 |
| `13_16` | 1-4 PM | 13 ≤ h < 16 |
| `16_19` | 4-7 PM | 16 ≤ h < 19 |
| `19_22` | 7-10 PM | 19 ≤ h < 22 |
| `22_06` | 10 PM-6 AM | h ≥ 22 or h < 6 |

The hour is taken from `submitted_at`. Slots are chosen to match a bus operator's day: two commute peaks, the blocks between, and one overnight bucket. A test confirms every hour of the day maps to exactly one slot.

**Worst slot** = highest `complaint_rate` among slots with ≥ 5 feedback entries; ties broken by higher `complaint_count`. Rate rather than raw count, so a slot is not flagged just for being busy. The sample floor stops two overnight complaints producing a "100% complaint rate" verdict.

Tests: `test_worst_slot_uses_rate_not_raw_count`, `test_worst_slot_ignores_slots_below_the_sample_floor`.

## 8. Trends

File: `backend/app/analytics/trends.py::trend_series`

pandas `resample` on `submitted_at`:

| period | rule | moving-average window |
|---|---|---|
| daily | `D` | 7 buckets |
| weekly | `W-MON` | 4 buckets |
| monthly | `MS` | 3 buckets |

Each bucket reports feedback count, complaint count, severe count, complaint rate, average overall rating, average punctuality rating, and `rating_moving_average` (`rolling(window, min_periods=1).mean()` so the line starts at the first bucket). Buckets with no feedback have `None` for the rating fields.

## 9. Deterioration

File: `deterioration.py::compare_periods`, `classify_trend`

Two windows of **equal length** N days (default 30, `days` query parameter, 1–365):

- current: the last N calendar days including today, i.e. `today 00:00 − (N−1) days` → `now`
- previous: the N days before that, `current_start − N days` → `current_start`

Windows are aligned to midnight so the figures do not drift through the day.

Equal lengths matter: comparing a 30-day window against a 60-day one would halve the apparent complaint volume for no reason.

For every metric in section 4 plus each rating average:

```
change_pct = (current − previous) / |previous| × 100
```

The change is computed from the unrounded window means; the means shown in the
response are rounded to 2 dp for display only. `rating_change_pct` is published
only when both windows clear the sample floor - otherwise it is `null` and the
per-metric changes remain available as the working.

**Status** is decided by `overall_rating` change:

| condition | status |
|---|---|
| either window has < 5 entries | `insufficient_data` |
| change ≤ −10% | `deteriorating` |
| change ≥ +10% | `improving` |
| otherwise | `stable` |

Why ±10%: on a 1–5 scale at typical averages (2.5–4) it is roughly a third of a star, which is large enough not to be sampling noise at the volumes a route sees in a month. Why a minimum of 5 per window: two bad reviews must not be enough to condemn a route. Both constants are in `deterioration.py` and were not tuned to make the demo data look a particular way — the generator was given a recent decline on three routes precisely so the detector had something real to find at these thresholds.

Tests: `test_deterioration_is_detected` (−50% synthetic case), `test_thin_data_is_labelled_insufficient_not_deteriorating`, `test_trend_thresholds` (boundary values).

## 10. Route Health Score

File: `backend/app/analytics/rankings.py`

```
score = 100 × Σ weight_i × component_i
```

| component | raw value | normalised (0 = worst, 1 = best) | weight |
|---|---|---|---|
| rating | mean `overall_rating` | `(raw − 1) / 4` | 0.35 |
| punctuality | mean `punctuality_rating` | `(raw − 1) / 4` | 0.20 |
| complaint_rate | complaints / feedback | `1 − raw` | 0.20 |
| severity_rate | severe / feedback | `1 − raw` | 0.15 |
| trend | `rating_change_pct` (section 9) | `0.5 + raw / 40`, clamped 0–1 | 0.10 |

Weights sum to 1.0 (asserted at import time).

Rationale for the weights: the passenger's own overall verdict carries the most weight; punctuality is the operator's core promise so it gets its own slot rather than being folded into the average; complaint rate and severe rate measure how many journeys go wrong and how badly; trend gets the smallest weight because it is the noisiest input and is already visible as its own badge. These are a documented judgement, not a fitted model.

Trend saturation: ±20% change maps to 1.0 / 0.0. When `compare_periods` reports `insufficient_data`, trend is a neutral 0.5 so a new route is neither rewarded nor punished for having no history.

**Confidence:** a route with fewer than 10 feedback entries gets `confident: false` and a `reason` string. The score is still returned. Routes with no feedback return `health_score: null` and appear at the end of the ranking rather than being dropped, so an admin can tell "unmeasured" from "healthy".

Every ranking row returns `components.raw`, `components.normalised` and `components.weighted_contribution`. Test `test_score_components_reconstruct_the_score` checks the published parts add up to the published score.

Worked example, Route 42 on the seeded data:

| component | normalised | weight | points |
|---|---|---|---|
| rating | 0.33 | 0.35 | 11.4 |
| punctuality | 0.24 | 0.20 | 4.8 |
| complaint_rate | 0.42 | 0.20 | 8.3 |
| severity_rate | 0.47 | 0.15 | 7.0 |
| trend | 0.00 | 0.10 | 0.0 |
| **score** | | | **31.5** |

## 11. Insights

File: `backend/app/analytics/overview.py::route_insights`, `network_insights`

Template sentences filled from the numbers above. Nothing here computes anything new. Gates:

| insight | emitted when |
|---|---|
| rating decline / improvement | status is `deteriorating` / `improving` (so ≥ 5 per window) |
| dominant category | top issue ≥ 25% of complaints |
| worst time slot | worst slot exists (≥ 5 entries) and has ≥ 1 complaint |
| network worst slot | same, over all routes |
| network top category | ≥ 25% of all complaints |
| highest severe rate | among routes with ≥ 10 entries, rate > 0 |
| deteriorating count | ≥ 1 route deteriorating |

Nothing is emitted for a route with fewer than 10 feedback entries. Test `test_insights_are_generated_from_real_numbers` checks the sentence quotes the same percentage the comparison reports.

## 12. Empty data

Every function returns a valid, typed result on an empty frame: averages are `None`, rates are `0.0`, lists are empty or all-zero, status is `insufficient_data`. `test_every_aggregation_survives_an_empty_dataset` and `test_analytics_endpoints_work_with_no_data` cover this.

## 13. What is deliberately *not* done

- No hidden weighting or machine-learned scoring. The ranking is a documented weighted sum.
- No smoothing of the deterioration comparison beyond the equal-window rule.
- No extrapolation. If the data is thin, the API says so instead of guessing.
- No caching. Every request recomputes from the database. This is fine at 10k rows and is the first thing to change at 1M.
