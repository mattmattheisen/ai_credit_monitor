# Threshold backtest

Run 2026-11-28. Equity outcome: SPY (adjusted close) from 1997-01-01.
Event A: SPY falls 20%+ below today's close at some point in the next 12 months.
Event B: SPY falls 10%+ below today's close at some point in the next 6 months.
Lift = P(event | Stress) / P(event on any day). p-value from 1,000 circular shifts of the signal (same persistence, random timing). Days overlap heavily and the sample holds only a handful of bear markets, so treat every number as weak evidence.

## Summary

| Indicator | Since | Stress days | P(A) Calm | P(A) Watch | P(A) Stress | P(A) any day | Lift | p | Stress episodes followed by A |
|---|---|---|---|---|---|---|---|---|---|
| ig_oas_widening | 1997 | 6.8% | 15.6 | 28.8 | 28.1 | 17.4 | 1.61 | 0.176 | 1 of 2 |
| hy_oas_widening | 1997 | 7.1% | 18.5 | 18.9 | 2.5 | 17.4 | 0.14 | 0.824 | 2 of 9 |
| ig_effective_yield | 1997 | 55.5% | 55.6 | 19.3 | 8.5 | 17.4 | 0.49 | 0.745 | 1 of 4 |
| orcl_vs_msft_dd | 1997 | 12.4% | 23.9 | 7.9 | 9.4 | 17.4 | 0.54 | 0.745 | 1 of 9 |
| bizd_dd | 2012 | 28.5% | 18.0 | 17.7 | 8.5 | 15.3 | 0.55 | 0.804 | 3 of 11 |
| owl_dd | 2020 | 0.0% | 15.5 | None | None | 15.5 | None | None | 0 of 0 |
| spy_vs_rsp_gap | 2004 | 28.8% | 14.0 | 15.1 | 14.5 | 14.3 | 1.01 | 0.471 | 3 of 13 |
| qqq_vs_200d | 1997 | 13.3% | 22.0 | 8.4 | 2.3 | 15.2 | 0.15 | 0.941 | 1 of 19 |
| base_spy_below_200d | 1997 | 24.0% | 11.5 | 18.4 | 22.6 | 15.2 | 1.49 | 0.098 | 2 of 20 |
| base_spy_off_high | 1997 | 46.4% | 12.3 | 12.8 | 23.5 | 17.4 | 1.35 | 0.039 | 5 of 23 |

## Event B (10% in 6 months)

| Indicator | Calm | Watch | Stress | Any day |
|---|---|---|---|---|
| ig_oas_widening | 34.4 | 34.9 | 30.9 | 34.2 |
| hy_oas_widening | 35.3 | 35.0 | 20.7 | 34.2 |
| ig_effective_yield | 55.1 | 40.1 | 26.3 | 34.2 |
| orcl_vs_msft_dd | 35.8 | 33.9 | 27.1 | 34.2 |
| bizd_dd | 35.5 | 37.5 | 22.4 | 32.5 |
| owl_dd | 34.7 | None | None | 34.7 |
| spy_vs_rsp_gap | 32.6 | 28.6 | 32.9 | 32.2 |
| qqq_vs_200d | 37.9 | 30.8 | 16.4 | 32.9 |
| base_spy_below_200d | 30.6 | 33.8 | 38.2 | 32.9 |
| base_spy_off_high | 27.5 | 31.8 | 39.9 | 34.2 |

## First Stress reading vs. each bear market peak (negative days = before the peak)

| Indicator | 1997-02 (-33%) | 1999-03 (-42%) | 2005-02 (-23%) | 2009-11 (-43%) | 2014-10 (-53%) | 2022-10 (-46%) |
|---|---|---|---|---|---|---|
| ig_oas_widening | +179d | -365d | -203d | none | none | none |
| hy_oas_widening | none | none | none | +33d | none | +438d |
| ig_effective_yield | none | none | +307d | -365d | -365d | -364d |
| orcl_vs_msft_dd | none | none | -365d | +490d | +352d | -311d |
| bizd_dd | n/a | n/a | n/a | n/a | +203d | -348d |
| owl_dd | n/a | n/a | n/a | n/a | n/a | none |
| spy_vs_rsp_gap | n/a | n/a | -305d | -365d | -18d | -313d |
| qqq_vs_200d | n/a | +534d | -365d | -167d | +646d | -364d |
| base_spy_below_200d | n/a | -365d | +124d | +156d | -365d | +113d |
| base_spy_off_high | +84d | -365d | +24d | -254d | -365d | -301d |

## Threshold sensitivity (lift of Event A above each percentile cutoff)

- **ig_oas_widening** (current Stress = 50): p50≥0.0: 1.0, p60≥0.0: 1.0, p70≥3.26: 1.12, p80≥12.21: 1.34, p90≥34.11: 1.85, p95≥59.7: 1.37
- **hy_oas_widening** (current Stress = 150): p50≥54.19: 0.86, p60≥67.94: 0.87, p70≥86.12: 0.86, p80≥106.4: 0.78, p90≥138.42: 0.43, p95≥163.36: 0.09
- **ig_effective_yield** (current Stress = 6.5): p50≥6.59: 0.48, p60≥6.7: 0.46, p70≥6.8: 0.57, p80≥6.89: 0.89, p90≥7.49: 1.61, p95≥7.63: 1.68
- **orcl_vs_msft_dd** (current Stress = 30): p50≥11.98: 0.56, p60≥15.88: 0.46, p70≥19.79: 0.44, p80≥24.73: 0.52, p90≥31.42: 0.45, p95≥35.76: 0.07
- **bizd_dd** (current Stress = 15): p50≥9.11: 0.83, p60≥11.7: 0.68, p70≥14.6: 0.59, p80≥18.17: 0.37, p90≥22.37: 0.09, p95≥24.61: 0.0
- **owl_dd** (current Stress = 40): p50≥5.07: 0.5, p60≥6.58: 0.31, p70≥8.61: 0.2, p80≥10.79: 0.1, p90≥12.98: 0.0, p95≥14.38: 0.0
- **spy_vs_rsp_gap** (current Stress = 20): p50≥1.35: 1.09, p60≥9.9: 1.02, p70≥18.97: 1.05, p80≥28.4: 0.74, p90≥40.39: 0.13, p95≥49.88: 0.14
- **qqq_vs_200d** (current Stress = -8): p50≥1.15: 0.48, p60≥-1.18: 0.42, p70≥-3.45: 0.39, p80≥-5.73: 0.28, p90≥-10.02: 0.05, p95≥-13.37: 0.0
- **base_spy_below_200d** (current Stress = -5): p50≥1.88: 1.26, p60≥-0.68: 1.4, p70≥-3.22: 1.49, p80≥-6.27: 1.49, p90≥-10.49: 1.36, p95≥-14.97: 0.59
- **base_spy_off_high** (current Stress = 10): p50≥9.18: 1.3, p60≥11.59: 1.42, p70≥14.32: 1.51, p80≥17.94: 1.37, p90≥25.06: 0.76, p95≥29.83: 0.25

## Stress episodes

- **ig_oas_widening**: 1997-08-01→1999-03-02 (next-12m loss 22.6%); 2004-07-30→2005-03-07 (next-12m loss 0.4%)
- **hy_oas_widening**: 2006-11-30→2007-08-17 (next-12m loss 9.7%); 2009-12-28→2009-12-29 (next-12m loss 27.8%); 2010-03-19→2010-05-05 (next-12m loss 25.5%); 2010-10-15→2010-10-26 (next-12m loss 19.0%); 2018-03-08→2019-02-22 (next-12m loss 1.9%); 2020-03-24→2020-07-15 (next-12m loss 12.9%); 2020-10-20→2020-10-30 (next-12m loss 5.6%); 2024-01-12→2024-03-18 (next-12m loss 9.5%); 2024-07-01→2024-07-22 (next-12m loss 8.3%)
- **ig_effective_yield**: 2005-12-22→2010-04-08 (next-12m loss 20.1%); 2010-10-28→2014-08-11 (next-12m loss 17.6%); 2017-03-20→2017-06-13 (next-12m loss 2.9%); 2017-10-30→2026-11-27 (next-12m loss 7.1%)
- **orcl_vs_msft_dd**: 2002-08-12→2002-08-22 (next-12m loss 12.9%); 2003-12-09→2004-02-26 (next-12m loss 0.7%); 2007-09-14→2008-08-27 (next-12m loss 5.4%); 2011-03-30→2011-08-18 (next-12m loss 19.5%); 2015-10-01→2016-02-15 (next-12m loss 32.7%); 2017-02-23→2018-05-30 (next-12m loss 1.9%); 2018-10-03→2018-10-10 (next-12m loss 10.1%); 2021-12-24→2023-02-23 (next-12m loss 4.5%); 2023-10-24→2023-11-20 (next-12m loss 13.6%); 2025-12-17→2026-01-20 (next-12m loss None%); 2026-11-04→2026-11-27 (next-12m loss None%)
- **bizd_dd**: 2015-05-05→2015-05-15 (next-12m loss 37.5%); 2015-07-15→2015-07-28 (next-12m loss 35.0%); 2015-10-08→2016-06-28 (next-12m loss 34.2%); 2016-09-07→2016-09-07 (next-12m loss 16.9%); 2017-11-29→2018-05-23 (next-12m loss 5.2%); 2018-09-03→2021-01-06 (next-12m loss 0.5%); 2021-03-23→2021-03-23 (next-12m loss 11.2%); 2021-11-17→2022-12-08 (next-12m loss 5.7%); 2023-02-09→2023-02-13 (next-12m loss 8.3%); 2023-05-25→2023-06-20 (next-12m loss 7.4%); 2023-08-28→2023-09-12 (next-12m loss 12.7%); 2026-05-05→2026-11-27 (next-12m loss None%)
- **owl_dd**: 
- **spy_vs_rsp_gap**: 2004-04-19→2005-06-21 (next-12m loss 3.8%); 2007-03-23→2007-08-06 (next-12m loss 15.2%); 2008-06-03→2009-05-14 (next-12m loss 0.6%); 2009-11-20→2009-12-18 (next-12m loss 29.4%); 2010-02-22→2010-09-08 (next-12m loss 27.6%); 2012-10-05→2012-10-09 (next-12m loss 10.0%); 2013-01-14→2013-06-24 (next-12m loss 5.1%); 2014-09-26→2014-10-29 (next-12m loss 21.1%); 2015-01-06→2015-05-13 (next-12m loss 19.1%); 2017-04-12→2017-07-14 (next-12m loss 6.2%); 2017-10-16→2017-10-23 (next-12m loss 13.7%); 2019-02-04→2020-12-25 (next-12m loss -0.6%); 2021-12-22→2023-06-16 (next-12m loss 8.3%)
- **qqq_vs_200d**: 1997-11-06→1997-12-12 (next-12m loss 21.7%); 2000-08-31→2000-09-04 (next-12m loss 14.3%); 2000-11-07→2000-12-19 (next-12m loss 13.5%); 2001-10-22→2001-12-12 (next-12m loss 0.4%); 2002-10-11→2002-10-11 (next-12m loss -2.5%); 2002-12-24→2004-07-01 (next-12m loss 12.2%); 2007-03-15→2007-06-14 (next-12m loss 12.0%); 2007-12-25→2008-07-09 (next-12m loss 3.8%); 2008-09-30→2008-10-01 (next-12m loss 3.6%); 2009-06-11→2009-06-15 (next-12m loss 6.1%); 2009-10-23→2009-12-18 (next-12m loss 14.8%); 2016-07-21→2016-10-04 (next-12m loss 8.6%); 2017-02-14→2017-02-21 (next-12m loss -3.0%); 2017-08-25→2017-10-18 (next-12m loss 16.6%); 2018-01-29→2018-05-22 (next-12m loss 1.7%); 2019-01-25→2019-01-28 (next-12m loss -0.4%); 2019-10-29→2020-09-04 (next-12m loss 6.4%); 2021-08-23→2022-03-16 (next-12m loss 4.3%); 2022-10-18→2022-10-18 (next-12m loss 16.6%); 2026-05-22→2026-05-22 (next-12m loss None%); 2026-08-07→2026-11-27 (next-12m loss None%)
- **base_spy_below_200d**: 1997-10-07→1998-06-17 (next-12m loss 22.0%); 1999-07-13→2000-04-18 (next-12m loss 31.1%); 2000-11-22→2001-04-03 (next-12m loss 6.5%); 2002-07-19→2002-10-14 (next-12m loss 10.5%); 2003-07-11→2003-07-15 (next-12m loss 0.7%); 2005-06-22→2005-09-29 (next-12m loss 9.6%); 2006-03-24→2006-08-01 (next-12m loss 10.1%); 2007-09-14→2008-02-18 (next-12m loss 5.4%); 2010-04-30→2010-04-30 (next-12m loss 18.3%); 2010-07-01→2011-11-08 (next-12m loss 19.6%); 2012-01-30→2012-04-17 (next-12m loss 5.4%); 2013-07-22→2013-10-18 (next-12m loss 6.0%); 2013-12-25→2014-01-03 (next-12m loss 2.3%); 2014-12-12→2016-11-28 (next-12m loss 14.6%); 2017-02-03→2017-02-14 (next-12m loss 0.4%); 2018-01-11→2018-03-12 (next-12m loss 4.9%); 2021-05-03→2021-05-20 (next-12m loss 0.5%); 2023-02-21→2023-06-22 (next-12m loss 5.5%); 2024-01-04→2024-08-08 (next-12m loss 7.2%); 2025-05-08→2026-11-27 (next-12m loss 17.3%)
- **base_spy_off_high**: 1997-04-28→1998-10-05 (next-12m loss 24.9%); 1999-04-07→2001-10-18 (next-12m loss 34.0%); 2002-05-09→2002-12-11 (next-12m loss 14.9%); 2003-02-11→2003-10-09 (next-12m loss 5.7%); 2005-03-14→2005-10-07 (next-12m loss 9.7%); 2006-01-23→2006-08-25 (next-12m loss 14.0%); 2007-09-14→2008-02-21 (next-12m loss 5.4%); 2009-03-16→2009-04-14 (next-12m loss 0.8%); 2009-07-28→2009-07-28 (next-12m loss -0.9%); 2009-12-31→2012-05-03 (next-12m loss 26.1%); 2012-07-05→2012-07-05 (next-12m loss -2.7%); 2012-11-14→2012-11-23 (next-12m loss 0.8%); 2013-06-14→2014-03-19 (next-12m loss 12.7%); 2014-11-03→2017-02-16 (next-12m loss 21.2%); 2017-10-26→2018-05-02 (next-12m loss 5.7%); 2019-01-08→2019-01-14 (next-12m loss 1.3%); 2019-08-07→2019-10-10 (next-12m loss 1.4%); 2020-04-22→2020-05-26 (next-12m loss 3.0%); 2020-12-21→2021-06-01 (next-12m loss 6.1%); 2021-08-06→2021-09-29 (next-12m loss 3.7%); 2022-01-03→2022-01-03 (next-12m loss -2.3%); 2023-01-10→2024-09-10 (next-12m loss 11.0%); 2025-05-06→2026-11-27 (next-12m loss 20.1%)

Not testable (no long history): capex_to_ocf, oracle_cds_5y_bp, coreweave_bond_yield_pct, bizd_price_to_nav, h100_rental_usd_hr, b200_rental_usd_hr, dc_vacancy_pct, memory_price_mom_pct, tsmc_rev_yoy_pct, rev_minus_capex_growth, roic_avg, cloud_rev_growth_yoy_pct, anthropic_rev_growth_qoq_pct, open_weight_share_pct, top10_weight, cape, margin_debt_yoy_pct, sox_fwd_pe
