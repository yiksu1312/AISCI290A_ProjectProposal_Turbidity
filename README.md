# One-hour turbidity forecasting in Little Rock Creek after the Bobcat Fire

## 1. Question

Can the latest three hourly measurements of turbidity and gage height predict Little Rock Creek’s measured turbidity one hour ahead better than carrying forward the latest turbidity reading, as measured by mean absolute error (MAE) in formazin nephelometric units (FNU) on held-out rain events?

## 2. Motivation

Rain can carry ash and sediment from burned slopes into streams. After the 2020 Bobcat Fire, the Palmdale Water District and USGS monitored runoff entering Littlerock Reservoir, a source of drinking water for Palmdale. A one-hour forecast could help staff decide when to sample incoming water during storms. Earlier research modeled daily post-fire turbidity in other watersheds. At Little Rock Creek, hourly measurements let us test whether a rising stream provides information beyond recent turbidity readings. [Los Angeles Times field report](https://www.latimes.com/environment/story/2020-11-01/rescue-operations-underway-in-the-san-gabriel-mountains-for-rare-species-marooned-by-wildfire) · [California Water Board report](https://www.waterboards.ca.gov/lahontan/publications_forms/available_documents/e_o_reports/2021/apr2021eorpt.pdf#page=8) · [Prior research](https://doi.org/10.3390/w17030359)

## 3. Data

[`get_data.py`](get_data.py) downloads public observations from USGS station **342804118011501**, upstream of Littlerock Reservoir. The March 2021–July 2022 download contains **22,032** approved turbidity readings (FNU) and **32,447** approved gage-height readings (feet). Exact-hour alignment yields **6,201** complete forecast samples from March 12, 2021, through June 10, 2022 (UTC). Hourly rain from LTKC1 and LRSC1 identifies evaluation windows. **397** complete samples fall in **13** of the **16** recorded windows. The cached CSVs occupy **2.61 MB**. [USGS station](https://waterdata.usgs.gov/monitoring-location/USGS-342804118011501/) · [Iowa Environmental Mesonet rain archive](https://mesonet.agron.iastate.edu/request/hourlyprecip.phtml)

## 4. The ML task

One sample is one UTC forecast hour. This is regression with six features, the measured turbidity and gage height at the current hour and each of the previous two hours. The target is the same station’s measured turbidity one hour later.

## 5. Approach

The baseline carries forward the latest turbidity reading. Compare ridge regression using turbidity alone with ridge regression that also uses gage height. A wet hour has at least 0.01 inches recorded at either rain gauge. Split events at gaps of at least 24 hours between recorded wet hours and extend each event 24 hours past its last wet hour. Starting in December 2021, hold out whole events in chronological order and fit on earlier observations with no overlapping input or target windows. Score forecasts whose issue and verification hours both fall within the event. Calculate MAE in FNU for each event with at least six complete rows and average the event errors equally.

## 6. Data check

The executed [notebook](data_check.ipynb) reports **29,084** missing feature or target values before filtering and **zero** among retained rows. It plots the target distribution and a December storm hydrograph with rain, stage, and turbidity. To reproduce, run `conda env create -f environment.yml`, `conda activate little-rock-turbidity`, `python get_data.py`, and `jupyter lab data_check.ipynb`.

## 7. Risks

Sensor gaps can omit storm peaks, and the largest peaks occur in only a few storms. If too few events qualify for reliable comparison, evaluate the same one-hour target on a chronological holdout across all eligible hours and report storm cases individually.

## 8. Timeline

- **Weeks 1–2** Reproduce data assembly and finalize event boundaries and splits.
- **Weeks 3–4** Implement persistence and turbidity-only ridge.
- **Weeks 5–6** Add gage height and compare the two ridge models.
- **Weeks 7–8** Evaluate held-out storms and inspect errors around peaks.
- **Weeks 9–10** Rerun the workflow and document results and limits.
