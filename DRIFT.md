# Drift Report — Nour Pharmacy Shortage Model

## Feature Drift Summary (`reference.csv` vs `current.csv`, threshold = 0.20)

| Column | Type | PSI | Missing Rate (Ref) | Missing Rate (Cur) | Drifted |
| :--- | :--- | ---: | ---: | ---: | :---: |
| `weeks_of_cover` | numeric | 1.2173 | 0.0% | 0.0% | **Yes** |
| `supplier_lead_time_days` | numeric | 3.3172 | 0.0% | 0.0% | **Yes** |
| `orders_last_4w` | numeric | 0.0037 | 0.0% | 0.0% | No |
| `supplier_fill_rate` | numeric | 3.7145 | 3.1% | 15.7% | **Yes** |
| `therapeutic_class` | categorical | 0.0023 | 0.0% | 0.0% | No |

**Drifted columns:** `supplier_fill_rate`, `supplier_lead_time_days`, `weeks_of_cover`

## Summary for Dr. Mona

Three supply-side features shifted dramatically compared to our reference month: `supplier_fill_rate` (PSI 3.71), `supplier_lead_time_days` (PSI 3.32), and `weeks_of_cover` (PSI 1.22), while branch demand (`orders_last_4w`, PSI 0.004) and `therapeutic_class` (PSI 0.002) remained completely stable. In addition to the distribution shift, the missing rate for `supplier_fill_rate` jumped by 12.6 percentage points (from 3.1% to 15.7%), breaching our 0.10 missing-rate alert threshold. Because ordering volume and therapeutic mix have not changed, this pattern strongly points to an upstream supply shock—where suppliers are delivering slower, fulfilling fewer items, and failing to report fill rates consistently—rather than a change in patient demand. While this shock persists, the service should continue enforcing `training_ranges` so extreme lead times and low stock cover route safely to our rule-based fallback, and IT should inspect the supplier data feed behind the missing fill rates. In parallel, we should watch the `/metrics` fallback rate closely and retrain the model on post-shock data once enough labeled shortage outcomes are collected.