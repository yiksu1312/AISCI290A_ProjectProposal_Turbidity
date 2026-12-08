"""Download the public observations and assemble exact-hour forecast samples."""

import io
import json
import os
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import urlopen

import pandas as pd


DATA_DIR = Path(__file__).resolve().parent / "data"
STATION = "USGS-342804118011501"
USGS_URL = "https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items"
RAIN_URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/hourlyprecip.py"
PARAMETERS = {"63680": "turbidity_fnu", "00065": "gage_height_ft"}
RAIN_STATIONS = ("LTKC1", "LRSC1")
HOUR = pd.Timedelta(hours=1)
EVENT_GAP = pd.Timedelta(hours=24)
WET_INCHES = 0.01
FIRST_TEST_DATE = pd.Timestamp("2021-12-01", tz="UTC")
MIN_EVENT_ROWS = 6
TARGET = "turbidity_fnu_t_plus_1h"
FEATURES = [f"{variable}_lag_{lag}h" for variable in PARAMETERS.values() for lag in range(3)]


def download(url):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=40) as response:
                return response.read()
        except HTTPError as error:
            if error.code != 429 and error.code < 500:
                raise
            if attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def download_usgs(code, name):
    params = {
        "monitoring_location_id": STATION,
        "parameter_code": code,
        "datetime": "2021-03-09T00:00:00Z/2022-07-06T00:00:00Z",
        "limit": 10000,
        "f": "json",
    }
    url = f"{USGS_URL}?{urlencode(params)}"
    records = []
    seen_pages = set()
    while url:
        if url in seen_pages:
            raise ValueError(f"USGS repeated a page for parameter {code}")
        seen_pages.add(url)
        payload = json.loads(download(url))
        records.extend(feature["properties"] for feature in payload["features"])
        next_page = next((link["href"] for link in payload["links"] if link["rel"] == "next"), None)
        url = urljoin(url, next_page) if next_page else None
    frame = pd.DataFrame(records).loc[:, ["time", "value", "approval_status"]]
    frame = frame.rename(columns={"value": name}).sort_values("time")
    if frame["time"].duplicated().any():
        raise ValueError(f"USGS returned duplicate timestamps for parameter {code}")
    return frame


def download_rain():
    params = {
        "station": ",".join(RAIN_STATIONS),
        "network": "CA_DCP",
        "sts": "2021-03-09T00:00:00Z",
        "ets": "2022-06-12T00:00:00Z",
        "tz": "UTC",
    }
    frame = pd.read_csv(io.BytesIO(download(f"{RAIN_URL}?{urlencode(params)}")), comment="#")
    return frame.loc[:, ["station", "valid", "precip_in"]].sort_values(["valid", "station"])


def cached_csv(filename, fetch):
    DATA_DIR.mkdir(exist_ok=True)
    destination = DATA_DIR / filename
    if not destination.exists():
        frame = fetch()
        if frame.empty:
            raise ValueError(f"The public source returned no records for {filename}")
        with tempfile.NamedTemporaryFile(dir=DATA_DIR, suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
        try:
            frame.to_csv(temporary, index=False)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
    return pd.read_csv(destination)


def load_observations():
    usgs = {}
    for code, name in PARAMETERS.items():
        frame = cached_csv(f"usgs_{code}.csv", lambda: download_usgs(code, name))
        frame["time"] = pd.to_datetime(frame["time"], utc=True)
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
        usgs[name] = frame.set_index("time").sort_index()

    rain = cached_csv("iem_rain.csv", download_rain)
    rain["valid"] = pd.to_datetime(rain["valid"], utc=True)
    rain["precip_in"] = pd.to_numeric(rain["precip_in"], errors="coerce")
    return usgs, rain


def align_forecast_hours(usgs):
    series = {
        name: frame.loc[frame["approval_status"].eq("Approved"), name]
        for name, frame in usgs.items()
    }
    # Keep exact clock hours so missing observations never create artificial lags.
    hourly = pd.DataFrame(series).sort_index()
    hourly = hourly.loc[hourly.index == hourly.index.floor("h")].asfreq("h")
    start = max(values.index.min().ceil("h") for values in series.values())
    stop = min(values.index.max().floor("h") for values in series.values())
    hourly = hourly.loc[start:stop].copy()
    # Treat small negative instrument readings as zero turbidity.
    hourly["turbidity_fnu"] = hourly["turbidity_fnu"].clip(lower=0)

    samples = pd.DataFrame(
        {f"{name}_lag_{lag}h": hourly[name].shift(lag) for name in series for lag in range(3)}
    )
    samples[TARGET] = hourly["turbidity_fnu"].shift(-1)
    samples.index.name = "issue_time_utc"
    return hourly, samples.iloc[2:-1]


def rain_windows(rain):
    """Group observed wet hours, retaining missing hours as unknown."""
    rain_by_hour = rain.groupby("valid")["precip_in"].max().sort_index()
    wet = rain_by_hour[rain_by_hour >= WET_INCHES].rename("rain_in").reset_index()
    event_id = wet["valid"].diff().ge(EVENT_GAP).cumsum().add(1)
    events = wet.groupby(event_id).agg(
        start_utc=("valid", "min"), last_wet_utc=("valid", "max"), rain_in=("rain_in", "sum")
    )
    events.index.name = "event_id"
    events["end_utc"] = events["last_wet_utc"] + EVENT_GAP
    return rain_by_hour, events


def label_events(samples, events):
    """Require the issue and target hours to fall in the same rain window."""
    membership = pd.Series(pd.NA, index=samples.index, dtype="Int64", name="event_id")
    target_time = samples.index + HOUR
    for event_id, event in events.iterrows():
        in_event = (samples.index >= event.start_utc) & (target_time <= event.end_utc)
        membership.loc[in_event] = event_id
    return membership


if __name__ == "__main__":
    observations, precipitation = load_observations()
    for name, frame in observations.items():
        print(f"{name}: {len(frame):,} source records")
    print(f"Rain: {len(precipitation):,} station-hour records")
    print(f"Cached under {DATA_DIR}")
