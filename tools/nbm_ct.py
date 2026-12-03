#!/usr/bin/env python3
"""Pull NOAA National Blend of Models (NBM) snowfall for Connecticut and save it as nbm/ct.json.

Source: NOAA's NBM GRIB2 files on AWS Open Data (noaa-nbm-grib2-pds), "core" CONUS files.
Only the snowfall records are downloaded (HTTP byte ranges from each file's .idx).

For every 6-hour period of the newest complete 00/06/12/18Z run it keeps:
  det  : NBM 6-hour snowfall (the NBM's own forecast), out to MAX_HOUR
  pct  : the NBM 6-hour snowfall percentiles (1%..99%), which NOAA publishes through about hour 54
Values are hundredths of an inch on a regular lat/lon grid around Connecticut (nearest NBM 2.5 km point).
The web page adds periods up for the chosen days and turns the percentiles into the chance of 1", 2", 3"+.
"""
import json, os, sys, re, time, datetime as dt, urllib.request, concurrent.futures as cf
import numpy as np, eccodes

BUCKET = "https://noaa-nbm-grib2-pds.s3.amazonaws.com"
OUT = os.environ.get("NBM_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nbm", "ct.json")
GRID = dict(lon0=-74.30, lat0=40.60, d=0.05, nx=61, ny=39)   # lon -74.3..-71.3, lat 40.6..42.5
MAX_HOUR = 192                                              # 8 days
M_TO_HUNDREDTHS_IN = 100 / 0.0254


def get(url, rng=None, tries=4):
    for t in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "nbm-ct/1.0"})
            if rng:
                req.add_header("Range", "bytes=%d-%s" % (rng[0], "" if rng[1] is None else rng[1]))
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            err = e
        except Exception as e:  # network hiccup: wait and retry
            err = e
        time.sleep(2 + 3 * t)
    raise RuntimeError("download failed: %s (%s)" % (url, err))


def base(run, fh):
    return "%s/blend.%s/%02d/core/blend.t%02dz.core.f%03d.co.grib2" % (BUCKET, run.strftime("%Y%m%d"), run.hour, run.hour, fh)


def hours():
    # 6-hour periods ending every 6 hours
    return list(range(6, MAX_HOUR + 1, 6))


def run_complete(run):
    return get(base(run, MAX_HOUR) + ".idx") is not None and get(base(run, 54) + ".idx") is not None


def latest_run(now):
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= dt.timedelta(hours=t.hour % 6)
    for k in range(6):
        run = t - dt.timedelta(hours=6 * k)
        if run_complete(run):
            return run
    raise RuntimeError("no complete NBM run found in the last 36 hours")


def records(run, fh):
    """byte ranges for the 6-hour snowfall records in one forecast-hour file"""
    idx = get(base(run, fh) + ".idx")
    if idx is None:
        return None
    lines = idx.decode().strip().split("\n")
    rows = [l.split(":") for l in lines]
    want = "%d-%d hour acc" % (fh - 6, fh)
    out = {}
    for i, r in enumerate(rows):
        if len(r) < 6 or r[3] != "ASNOW" or not r[5].startswith(want):
            continue
        start = int(r[1])
        end = int(rows[i + 1][1]) - 1 if i + 1 < len(rows) else None
        tail = ":".join(r[5:])
        if tail == want + " fcst:":
            out["det"] = (start, end)
        else:
            m = re.search(r"dt=6 hour\),missing=0:(\d+)% level", tail)
            if m:
                out[int(m.group(1))] = (start, end)
    return out


NEAREST = None


def decode(buf):
    global NEAREST
    g = eccodes.codes_new_from_message(buf)
    try:
        if NEAREST is None:
            lat = eccodes.codes_get_array(g, "latitudes")
            lon = eccodes.codes_get_array(g, "longitudes")
            lon = np.where(lon > 180, lon - 360, lon)
            sel = np.where((lat > GRID["lat0"] - 0.3) & (lat < GRID["lat0"] + GRID["d"] * GRID["ny"] + 0.3) &
                           (lon > GRID["lon0"] - 0.3) & (lon < GRID["lon0"] + GRID["d"] * GRID["nx"] + 0.3))[0]
            la, lo = lat[sel], lon[sel]
            idx = []
            for j in range(GRID["ny"]):
                for i in range(GRID["nx"]):
                    py, px = GRID["lat0"] + j * GRID["d"], GRID["lon0"] + i * GRID["d"]
                    dd = (la - py) ** 2 + ((lo - px) * np.cos(np.radians(py))) ** 2
                    idx.append(sel[int(np.argmin(dd))])
            NEAREST = np.array(idx)
        v = eccodes.codes_get_values(g)
        missing = eccodes.codes_get(g, "missingValue")
        if eccodes.codes_get(g, "alternativeRowScanning"):
            # NBM stores every other row right-to-left; the decoder hands them back as stored
            nx, ny = eccodes.codes_get(g, "Nx"), eccodes.codes_get(g, "Ny")
            v = v.reshape(ny, nx)
            v[1::2] = v[1::2, ::-1]
            v = v.reshape(-1)
    finally:
        eccodes.codes_release(g)
    v = v[NEAREST]
    v = np.where((v == missing) | ~np.isfinite(v) | (v < 0), 0, v)
    return [int(round(x)) for x in v * M_TO_HUNDREDTHS_IN]


def pack(vals):
    return None if not any(vals) else vals


def main():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    # NBM_RUN=YYYYMMDDHH pulls a past run (for testing); NBM_OUT writes somewhere else
    run = dt.datetime.strptime(os.environ["NBM_RUN"], "%Y%m%d%H") if os.environ.get("NBM_RUN") else latest_run(now)
    tag = run.strftime("%Y-%m-%dT%H:00Z")
    if os.path.exists(OUT) and "--force" not in sys.argv:
        try:
            if json.load(open(OUT)).get("run") == tag:
                print("already have", tag)
                return
        except Exception:
            pass
    print("NBM run", tag)
    jobs = {fh: records(run, fh) for fh in hours()}
    # percentile levels: whichever ones this run publishes (15 since NBM 4.3, 7 before)
    sets = [sorted(k for k in r if k != "det") for r in jobs.values() if r]
    sets = [x for x in sets if len(x) >= 5]
    PCT = sorted(set(sets[0]).intersection(*sets)) if sets else []
    periods = []

    def fetch(fh, key, rng):
        return fh, key, get(base(run, fh), rng)

    tasks = [(fh, k, r) for fh, recs in jobs.items() if recs for k, r in recs.items()]
    data = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for fh, k, buf in ex.map(lambda a: fetch(*a), tasks):
            data[(fh, k)] = buf
    for fh in hours():
        recs = jobs.get(fh)
        if not recs or "det" not in recs:
            continue
        det = decode(data[(fh, "det")])
        p = {"s": fh - 6, "e": fh, "det": pack(det)}
        if PCT and all(q in recs for q in PCT):
            lv = [decode(data[(fh, q)]) for q in PCT]
            # keep the percentiles in order (they are, but rounding can tie them)
            for q in range(1, len(lv)):
                lv[q] = [max(a, b) for a, b in zip(lv[q], lv[q - 1])]
            p["pct"] = None if not any(any(x) for x in lv) else lv
        periods.append(p)
    out = {
        "source": "NOAA National Blend of Models (NBM) core CONUS 2.5 km, via AWS Open Data",
        "run": tag,
        "made": now.strftime("%Y-%m-%dT%H:%MZ"),
        "units": "hundredths of an inch, 6-hour snowfall",
        "grid": GRID,
        "pctLevels": PCT,
        "periods": periods,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT), "bytes,", len(periods), "periods,",
          sum(1 for p in periods if "pct" in p), "with percentiles")


if __name__ == "__main__":
    main()
