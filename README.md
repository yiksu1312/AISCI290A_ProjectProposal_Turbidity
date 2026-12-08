# Predicting turbidity at Little Rock Creek after the Bobcat Fire

## 1. Question

Can the last three hourly readings of turbidity (how cloudy the water is) and water level predict Little Rock Creek's turbidity one hour ahead better than using the latest turbidity reading, as measured by mean absolute error (MAE) in FNU on storms left out of training?

**Why I chose this topic.** I wanted to study what happens when heavy rain hits an area that has already burned. I read a Los Angeles Times story about scientists rescuing frogs from Little Rock Creek after the Bobcat Fire, before winter rain could wash mud into the creek. I chose this site because the same USGS station measured turbidity and water level during storms.

## 2. Motivation

Rain can wash ash and soil from burned slopes into Little Rock Creek, which feeds a drinking-water reservoir for Palmdale. The local water district and the USGS monitored the incoming water after the Bobcat Fire. A one-hour forecast could help the water district decide when to take extra samples during a storm.

- [Los Angeles Times story on Little Rock Creek](https://www.latimes.com/environment/story/2020-11-01/rescue-operations-underway-in-the-san-gabriel-mountains-for-rare-species-marooned-by-wildfire)
- [California Water Board reservoir report](https://www.waterboards.ca.gov/lahontan/publications_forms/available_documents/e_o_reports/2021/apr2021eorpt.pdf#page=8)
- [Earlier study of daily turbidity after wildfires](https://doi.org/10.3390/w17030359)

## 3. Data

[`get_data.py`](get_data.py) downloads public records from USGS station **342804118011501**. The March 2021–July 2022 records include **22,032** turbidity readings (FNU) and **32,447** water-level readings (feet). Matching readings by hour gives **6,201** usable rows from March 12, 2021, to June 10, 2022 (UTC). Rain gauges LTKC1 and LRSC1 identify **16** storm windows, with **397** usable rows across **13** of them. The CSVs total **2.61 MB**. [USGS station](https://waterdata.usgs.gov/monitoring-location/USGS-342804118011501/) · [Hourly rain records](https://mesonet.agron.iastate.edu/request/hourlyprecip.phtml)

## 4. The ML task

Each row is one hour at the creek. I use turbidity and water level from that hour and the previous two hours, for six inputs. The goal is to predict one number, the turbidity the same station measures an hour later. This is a regression task.

## 5. Approach

My baseline is that the water will be just as cloudy in an hour. I'll try ridge regression with recent turbidity readings, then add water level to see whether it helps.

At least 0.01 inches at either gauge marks a wet hour. Gaps of 24 hours or more between recorded wet hours separate storms. Each storm window ends 24 hours after the last wet hour. Starting in December 2021, I'll test one whole storm at a time and train only on earlier data without overlapping readings. I'll score forecasts whose start and target are both inside the window. I'll calculate MAE in FNU for storms with at least six usable forecasts and give each storm equal weight.

## 6. Data check

I ran the [data notebook](data_check.ipynb). It shows the sample count, six inputs, and **29,084** missing values before filtering. The rows I kept have **zero** missing values. I plotted the target distribution and the rain, water level, and turbidity during a December storm.

To run it:

```sh
conda env create -f environment.yml
conda activate little-rock-turbidity
python get_data.py
jupyter lab data_check.ipynb
```

## 7. Risks

Some storm readings are missing, and very high turbidity shows up in only a few storms. If too few storms have enough readings, I'll test on a later block of usable hours and show each storm separately.

## 8. Timeline

- **Weeks 1–2** Check the downloads and decide which readings belong to each storm.
- **Weeks 3–4** Try the simple baseline and the model that only uses turbidity.
- **Weeks 5–6** Add water level and see whether it improves the predictions.
- **Weeks 7–8** Test on the storms I held out and look at errors when the water gets cloudiest.
- **Weeks 9–10** Run everything again and write up what I found.
