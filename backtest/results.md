# Threshold backtest

Run 2026-11-28. Equity outcome: SPY (adjusted close) from 1993-01-29.
Event A: SPY falls 20%+ below today's close at some point in the next 12 months.
Event B: SPY falls 10%+ below today's close at some point in the next 6 months.
Lift = P(event | Stress) / P(event on any day). p-value from 1,000 circular shifts of the signal (same persistence, random timing). Days overlap heavily and the sample holds only a handful of bear markets, so treat every number as weak evidence.

## Summary

| Indicator | Since | Stress days | P(A) Calm | P(A) Watch | P(A) Stress | P(A) any day | Lift | p | Stress episodes followed by A |
|---|---|---|---|---|---|---|---|---|---|
| orcl_vs_msft_dd | 1993 | 22.0% | 13.4 | 10.2 | 22.5 | 14.1 | 1.6 | 0.111 | 2 of 14 |
| bizd_dd | 2013 | 10.6% | 12.2 | 1.1 | 0.4 | 9.3 | 0.04 | 0.721 | 0 of 9 |
| owl_dd | 2020 | 16.3% | 7.1 | 5.3 | 0.0 | 6.0 | 0.0 | 1.0 | 0 of 3 |
| spy_vs_rsp_gap | 2004 | 0.0% | 12.4 | 0.0 | None | 11.6 | None | None | 0 of 0 |
| qqq_vs_200d | 1999 | 12.9% | 11.2 | 21.1 | 50.7 | 17.8 | 2.85 | 0.005 | 4 of 13 |
| base_spy_below_200d | 1993 | 11.7% | 8.2 | 29.3 | 40.4 | 14.4 | 2.81 | 0.005 | 4 of 13 |
| base_spy_off_high | 1993 | 18.1% | 7.3 | 14.2 | 39.0 | 14.1 | 2.77 | 0.014 | 3 of 16 |

## Event B (10% in 6 months)

| Indicator | Calm | Watch | Stress | Any day |
|---|---|---|---|---|
| orcl_vs_msft_dd | 18.7 | 18.4 | 36.6 | 22.4 |
| bizd_dd | 24.3 | 13.7 | 1.5 | 20.1 |
| owl_dd | 20.8 | 29.9 | 0.0 | 21.5 |
| spy_vs_rsp_gap | 22.6 | 5.6 | None | 21.5 |
| qqq_vs_200d | 18.3 | 34.1 | 62.2 | 26.2 |
| base_spy_below_200d | 16.1 | 40.2 | 51.1 | 22.9 |
| base_spy_off_high | 15.3 | 24.9 | 47.4 | 22.4 |

## Stress onsets vs. each bear market peak

Onset = start of the first Stress episode beginning between 1 year before the peak and the trough. Negative days = before the peak. In brackets: SPY's worst decline over the 12 months after that onset. 'none' = no new Stress episode in that window.

| Indicator | 2000-03 (-48%) | 2007-10 (-55%) | 2020-02 (-34%) | 2022-01 (-24%) |
|---|---|---|---|---|
| orcl_vs_msft_dd | +220d [29.9%] | none | -64d [29.5%] | none |
| bizd_dd | n/a | n/a | +19d [18.2%] | +161d [4.1%] |
| owl_dd | n/a | n/a | n/a | +128d [8.4%] |
| spy_vs_rsp_gap | n/a | none | none | none |
| qqq_vs_200d | +60d [19.2%] | +105d [41.4%] | +22d [9.6%] | +51d [14.5%] |
| base_spy_below_200d | +201d [27.9%] | +91d [44.8%] | +19d [18.2%] | +63d [14.0%] |
| base_spy_off_high | -177d [1.5%] | +91d [44.8%] | +8d [24.6%] | +50d [16.0%] |

- orcl_vs_msft_dd: an episode that began 1999-03-17 was still at Stress one year before the 2000-03 peak

## Same-date comparison: Nasdaq rule vs. free SPY rules (1999 onward)

All rows use identical dates. Base rate of Event A on these dates: 17.8%.

| Rule | Days | P(A) | Lift |
|---|---|---|---|
| Nasdaq vs 200d at Stress | 13.4% | 50.7 | 2.85 |
| SPY below 200d at Stress | 14.6% | 41.2 | 2.31 |
| SPY off high at Stress | 22.9% | 40.1 | 2.25 |
| Nasdaq Stress, SPY 200d NOT at Stress | 2.7% | 64.8 | 3.64 |
| SPY 200d Stress, Nasdaq NOT at Stress | 4.0% | 25.3 | 1.42 |
| Nasdaq Stress, neither SPY rule at Stress | 1.0% | 47.6 | 2.67 |

## Threshold sensitivity (lift of Event A above each percentile cutoff)

- **orcl_vs_msft_dd** (current Stress = 30): p50≥17.54: 1.09, p60≥20.6: 1.18, p70≥24.67: 1.28, p80≥31.57: 1.65, p90≥40.32: 2.61, p95≥52.27: 3.9
- **bizd_dd** (current Stress = 15): p50≥4.38: 0.09, p60≥6.17: 0.08, p70≥7.85: 0.09, p80≥10.36: 0.06, p90≥15.72: 0.04, p95≥21.35: 0.0
- **owl_dd** (current Stress = 40): p50≥20.97: 0.77, p60≥26.42: 0.62, p70≥30.4: 0.0, p80≥37.62: 0.0, p90≥44.63: 0.0, p95≥50.09: 0.0
- **spy_vs_rsp_gap** (current Stress = 20): p50≥0.67: 1.77, p60≥1.99: 1.81, p70≥3.01: 1.62, p80≥4.45: 1.01, p90≥7.89: 0.05, p95≥10.79: 0.0
- **qqq_vs_200d** (current Stress = -8): p50≤6.85: 1.41, p60≤4.48: 1.56, p70≤1.53: 1.87, p80≤-3.16: 2.32, p90≤-11.41: 3.06, p95≤-24.64: 3.3
- **base_spy_below_200d** (current Stress = -5): p50≤5.7: 1.53, p60≤4.09: 1.7, p70≤2.09: 2.02, p80≤-0.81: 2.58, p90≤-5.92: 2.67, p95≤-9.84: 2.07
- **base_spy_off_high** (current Stress = 10): p50≥2.08: 1.5, p60≥3.27: 1.73, p70≥5.08: 2.09, p80≥8.87: 2.64, p90≥16.58: 2.46, p95≥22.55: 1.82

## Stress episodes

- **orcl_vs_msft_dd**: 1994-04-20→1994-04-20 (next-12m loss 0.0%); 1994-12-06→1994-12-16 (next-12m loss 1.7%); 1995-04-25→1995-07-17 (next-12m loss -0.1%); 1996-12-19→1998-12-07 (next-12m loss 1.4%); 1999-03-17→1999-06-15 (next-12m loss 3.3%); 2000-10-30→2002-12-18 (next-12m loss 29.9%); 2004-07-16→2004-09-09 (next-12m loss 3.5%); 2011-12-21→2012-06-22 (next-12m loss -0.5%); 2013-06-21→2013-08-23 (next-12m loss 1.3%); 2013-10-25→2013-12-17 (next-12m loss 0.6%); 2015-10-23→2016-04-07 (next-12m loss 11.4%); 2018-03-20→2018-10-25 (next-12m loss 12.2%); 2019-12-17→2020-11-12 (next-12m loss 29.5%); 2025-11-12→2026-11-27 (next-12m loss 7.0%)
- **bizd_dd**: 2015-09-29→2015-09-29 (next-12m loss 2.2%); 2016-01-13→2016-02-25 (next-12m loss 3.2%); 2018-12-20→2018-12-31 (next-12m loss 4.6%); 2020-03-09→2020-11-18 (next-12m loss 18.2%); 2022-06-13→2022-06-30 (next-12m loss 4.1%); 2022-09-22→2022-12-19 (next-12m loss 4.7%); 2023-03-13→2023-03-13 (next-12m loss -1.0%); 2025-04-07→2025-04-21 (next-12m loss 1.6%); 2025-10-09→2025-11-20 (next-12m loss 5.3%); 2026-02-03→2026-07-27 (next-12m loss None%)
- **owl_dd**: 2022-05-11→2022-07-18 (next-12m loss 8.4%); 2022-09-22→2022-11-03 (next-12m loss 4.7%); 2025-10-10→2026-11-24 (next-12m loss 2.7%)
- **spy_vs_rsp_gap**: 
- **qqq_vs_200d**: 2000-05-23→2000-05-23 (next-12m loss 19.2%); 2000-10-02→2001-11-21 (next-12m loss 31.5%); 2002-02-04→2002-12-31 (next-12m loss 28.1%); 2004-08-06→2004-08-16 (next-12m loss -0.1%); 2006-06-13→2006-08-14 (next-12m loss -0.8%); 2008-01-22→2008-04-15 (next-12m loss 41.4%); 2008-09-09→2009-04-08 (next-12m loss 44.0%); 2011-08-08→2011-10-03 (next-12m loss 1.6%); 2016-02-05→2016-02-12 (next-12m loss 2.7%); 2018-12-17→2019-01-04 (next-12m loss 7.7%); 2020-03-12→2020-04-01 (next-12m loss 9.6%); 2022-02-23→2023-01-09 (next-12m loss 14.5%); 2025-04-03→2025-04-22 (next-12m loss 7.5%); 2026-11-20→2026-11-20 (next-12m loss None%)
- **base_spy_below_200d**: 1998-08-31→1998-10-14 (next-12m loss -1.0%); 2000-10-11→2001-11-12 (next-12m loss 27.9%); 2002-01-29→2002-02-22 (next-12m loss 28.4%); 2002-04-29→2003-03-14 (next-12m loss 26.3%); 2008-01-08→2009-05-15 (next-12m loss 44.8%); 2010-06-29→2010-08-31 (next-12m loss 1.9%); 2011-08-04→2011-11-28 (next-12m loss 8.1%); 2015-08-24→2015-10-01 (next-12m loss 2.4%); 2016-01-08→2016-02-16 (next-12m loss 4.7%); 2018-12-14→2019-01-14 (next-12m loss 9.5%); 2020-03-09→2020-05-13 (next-12m loss 18.2%); 2022-03-07→2022-12-28 (next-12m loss 14.0%); 2025-04-03→2025-04-23 (next-12m loss 7.5%); 2026-11-20→2026-11-20 (next-12m loss None%)
- **base_spy_off_high**: 1997-04-11→1997-04-11 (next-12m loss -1.3%); 1997-10-27→1997-10-27 (next-12m loss -3.2%); 1998-08-14→1998-10-16 (next-12m loss 9.5%); 1999-09-29→1999-10-19 (next-12m loss 1.5%); 2000-04-14→2000-05-26 (next-12m loss 18.0%); 2000-10-11→2003-05-27 (next-12m loss 27.9%); 2008-01-08→2009-09-25 (next-12m loss 44.8%); 2010-05-20→2010-09-01 (next-12m loss 4.5%); 2011-08-04→2011-12-19 (next-12m loss 8.1%); 2015-08-24→2015-09-29 (next-12m loss 2.4%); 2016-01-13→2016-02-12 (next-12m loss 3.2%); 2018-02-08→2018-02-08 (next-12m loss 7.3%); 2018-12-14→2019-01-16 (next-12m loss 9.5%); 2020-02-27→2020-06-26 (next-12m loss 24.6%); 2022-02-22→2023-03-30 (next-12m loss 16.0%); 2025-03-13→2025-04-24 (next-12m loss 9.7%); 2026-11-20→2026-11-20 (next-12m loss None%)

Not testable: capex_to_ocf, oracle_cds_5y_bp, coreweave_bond_yield_pct, ig_oas_widening, hy_oas_widening, ig_effective_yield, bizd_price_to_nav, h100_rental_usd_hr, b200_rental_usd_hr, dc_vacancy_pct, memory_price_mom_pct, tsmc_rev_yoy_pct, rev_minus_capex_growth, roic_avg, cloud_rev_growth_yoy_pct, anthropic_rev_growth_qoq_pct, open_weight_share_pct, top10_weight, cape, margin_debt_yoy_pct, sox_fwd_pe

Credit spreads not tested: FRED does not respond to GitHub Actions servers, and since April 2026 FRED carries only 3 years of ICE BofA history.
