#!/usr/bin/env python3
"""Pull NOAA National Blend of Models (NBM) total precipitation for Connecticut and save it as nbm/precip.json.

Separate from the snow job (tools/nbm_ct.py): nothing here reads or writes the snow file.
Total precipitation = rain plus the water in any snow or ice.

Source: NOAA's NBM GRIB2 files on AWS Open Data (noaa-nbm-grib2-pds). Only the records needed are downloaded.
  amount : "core" files, per 6 hours out to MAX_HOUR (hundredths of an inch). Where NOAA has hour-by-hour amounts
           (about the first 48 hours) the six hours are added up, which is how WeatherBELL's NBM total map does it.
           After that, NOAA's own 6-hour amount. The two differ: the 6-hour amount is a separate blend with lower peaks.
           Saved on a finer grid than the odds (about NOAA's own 2.5 km) so small changes show.
  odds   : "qmd" files, NOAA's own chance of more than 0.50", 1", 2", 3" and 5" for every 24, 48 and 72 hour window it
           publishes (whole percent). Windows are never added together. NOAA has no 4" or 6" odds, and no 0.50" odds
           for 72 hours, so those are read off NOAA's percentiles for the same window.
The qmd files are posted hours after the core files, so the two parts can come from different runs.
"""
import datetime as dt, json, os, re, sys, time, urllib.error, urllib.request, concurrent.futures as cf
import numpy as np, eccodes

BUCKET = "https://noaa-nbm-grib2-pds.s3.amazonaws.com"
OUT = os.environ.get("NBM_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nbm", "precip.json")
GRID = dict(lon0=-74.30, lat0=40.60, d=0.05, nx=61, ny=39)   # same Connecticut box as the snow file
FINE = dict(lon0=-74.30, lat0=40.60, d=0.025, nx=121, ny=77)  # same box, for the amounts
MAX_HOUR = 192
HOURLY = 48                                                  # last forecast hour with hour-by-hour amounts
MAX_ODDS = 204                                               # last window end kept, so day 7 is covered
LIMITS = {"0.5": 12.7, "1": 25.4, "2": 50.8, "3": 76.2, "4": 101.6, "5": 127.0, "6": 152.4}   # inches: mm
DIRECT = ("0.5", "1", "2", "3", "5")                        # odds NOAA publishes itself
LEVELS = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100]


def get(url, rng=None, tries=4):
    err = None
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
        except Exception as e:
            err = e
        time.sleep(2 + 3 * t)
    raise RuntimeError("download failed: %s (%s)" % (url, err))


def url(kind, run, fh):
    return "%s/blend.%s/%02d/%s/blend.t%02dz.%s.f%03d.co.grib2" % (BUCKET, run.strftime("%Y%m%d"), run.hour, kind, run.hour, kind, fh)


def latest(kind, now, hours):
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= dt.timedelta(hours=t.hour % 6)
    for k in range(8):
        run = t - dt.timedelta(hours=6 * k)
        if all(get(url(kind, run, h) + ".idx") is not None for h in hours):
            return run
    raise RuntimeError("no complete NBM %s run found in the last 48 hours" % kind)


def index(kind, run, fh):
    """precipitation records in one file: (start hour, end hour, what, byte range)"""
    raw = get(url(kind, run, fh) + ".idx")
    if raw is None:
        return []
    rows = [l.split(":") for l in raw.decode().strip().split("\n")]
    out = []
    for i, r in enumerate(rows):
        if len(r) < 6 or r[3] != "APCP":
            continue
        m = re.match(r"(\d+)-(\d+) (hour|day) acc fcst$", r[5])
        if not m:
            continue
        k = 24 if m[3] == "day" else 1
        rng = (int(r[1]), int(rows[i + 1][1]) - 1 if i + 1 < len(rows) else None)
        out.append((int(m[1]) * k, int(m[2]) * k, ":".join(r[6:]), rng))
    return out


NEAREST = {}


def decode(buf, GRID=GRID):
    g = eccodes.codes_new_from_message(buf)
    try:
        nx, ny = eccodes.codes_get(g, "Nx"), eccodes.codes_get(g, "Ny")
        if (nx, ny, GRID["nx"]) not in NEAREST:
            lat = eccodes.codes_get_array(g, "latitudes")
            lon = eccodes.codes_get_array(g, "longitudes")
            lon = np.where(lon > 180, lon - 360, lon)
            sel = np.where((lat > GRID["lat0"] - 0.3) & (lat < GRID["lat0"] + GRID["d"] * GRID["ny"] + 0.3) &
                           (lon > GRID["lon0"] - 0.3) & (lon < GRID["lon0"] + GRID["d"] * GRID["nx"] + 0.3))[0]
            la, lo, idx = lat[sel], lon[sel], []
            for j in range(GRID["ny"]):
                for i in range(GRID["nx"]):
                    py, px = GRID["lat0"] + j * GRID["d"], GRID["lon0"] + i * GRID["d"]
                    idx.append(sel[int(np.argmin((la - py) ** 2 + ((lo - px) * np.cos(np.radians(py))) ** 2))])
            NEAREST[(nx, ny, GRID["nx"])] = np.array(idx)
        v = eccodes.codes_get_values(g)
        missing = eccodes.codes_get(g, "missingValue")
        if eccodes.codes_get(g, "alternativeRowScanning"):
            v = v.reshape(ny, nx)
            v[1::2] = v[1::2, ::-1]
            v = v.reshape(-1)
        v = v[NEAREST[(nx, ny, GRID["nx"])]]
        return np.where((v == missing) | ~np.isfinite(v) | (v < 0), 0, v)
    finally:
        eccodes.codes_release(g)


def pack(v):
    v = [int(round(float(x))) for x in v]
    return v if any(v) else None


def fetch(tasks, grid=GRID):
    """tasks: {key: (url, range)} -> {key: decoded values}"""
    with cf.ThreadPoolExecutor(8) as ex:
        bufs = ex.map(lambda t: get(*t), tasks.values())
        return {k: decode(b, grid) for k, b in zip(tasks, bufs)}


def amounts(run):
    tasks = {}
    hours = sorted(set(range(1, HOURLY + 1)) | set(range(6, MAX_HOUR + 1, 6)))
    with cf.ThreadPoolExecutor(8) as ex:
        for fh, recs in zip(hours, ex.map(lambda h: index("core", run, h), hours)):
            for s, e, what, rng in recs:
                if e == fh and what == "" and (e - s == 6 or (e - s == 1 and e <= HOURLY)):
                    tasks[(s, e)] = (url("core", run, fh), rng)
    ends = range(6, MAX_HOUR + 1, 6)
    if any((e - 6, e) not in tasks for e in ends):
        raise RuntimeError("core run is missing precipitation periods")
    got, out = fetch(tasks, FINE), []
    for e in ends:
        hrs = [(h - 1, h) for h in range(e - 5, e + 1)]
        hourly = all(h in got for h in hrs)
        v = sum(got[h] for h in hrs) if hourly else got[(e - 6, e)]
        out.append({"s": e - 6, "e": e, "hourly": hourly, "v": pack(v / 25.4 * 100)})
    return out


def above(mm, lv, a):
    """percent chance of more than mm, read off percentile maps a (one row per level in lv)"""
    a = np.maximum.accumulate(a, 0) + np.arange(len(lv))[:, None] * 1e-6
    x, y = np.vstack([np.zeros(a.shape[1]), a]), np.r_[0, lv]
    return np.array([100 - np.interp(mm, x[:, i], y) if x[-1, i] >= mm else 0 for i in range(x.shape[1])])


def odds(run):
    tasks, levels = {}, {}
    for fh in range(24, MAX_ODDS + 1, 6):
        recs = [r for r in index("qmd", run, fh) if r[1] == fh and r[1] - r[0] in (24, 48, 72)]
        u = url("qmd", run, fh)
        for s, e, what, rng in recs:
            m = re.match(r"prob >([\d.]+):", what)
            if m:
                for name in DIRECT:
                    if abs(float(m[1]) - LIMITS[name]) < 0.01:
                        tasks[(s, e, name)] = (u, rng)
            m = re.match(r"(\d+)% level", what)
            if m and int(m[1]) in LEVELS:
                levels.setdefault((s, e), {})[int(m[1])] = (u, rng)
    got = fetch(tasks)
    wins = sorted({k[:2] for k in got}, key=lambda w: (w[1] - w[0], w[0]))
    wins = [w for w in wins if all((*w, n) in got for n in ("1", "2", "3", "5"))]
    # percentiles are only needed where NOAA has no odds of its own, and 4" and 6" only where 3" is possible
    big = {w for w in wins if got[(*w, "3")].max() >= 1}
    need = [w for w in wins if len(levels.get(w, {})) >= 15 and (w in big or (*w, "0.5") not in got)]
    pct = fetch({(*w, l): t for w in need for l, t in levels[w].items()})
    out = []
    for w in wins:
        p = {n: got[(*w, n)] for n in DIRECT if (*w, n) in got}
        if w in need:
            lv = sorted(levels[w])
            a = np.stack([pct[(*w, l)] for l in lv])
            for n in ("0.5", "4", "6"):
                if n not in p:
                    p[n] = above(LIMITS[n], lv, a)
        elif w in big or "0.5" not in p:
            continue
        else:
            p["4"] = p["6"] = np.zeros_like(p["5"])
        # a bigger amount can't be likelier than a smaller one; NOAA's own odds win over the ones read off percentiles
        p["6"] = np.minimum(p["6"], p["5"])
        p["4"] = np.minimum(p["4"], p["3"])
        names = list(LIMITS)
        for lo, hi in reversed(list(zip(names, names[1:]))):
            p[lo] = np.maximum(p[lo], p[hi])
        out.append({"s": w[0], "e": w[1], "p": {n: pack(np.clip(p[n], 0, 100)) for n in LIMITS}})
    if not {24, 48, 72} <= {w["e"] - w["s"] for w in out}:
        raise RuntimeError("qmd run is missing 24, 48 or 72 hour odds")
    return out


def main():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    iso = lambda r: r.strftime("%Y-%m-%dT%H:00Z")
    old = {}
    if os.path.exists(OUT) and "--force" not in sys.argv:
        try:
            old = json.load(open(OUT))
        except Exception:
            pass
    new = {"source": "NOAA National Blend of Models (NBM) CONUS 2.5 km, via AWS Open Data",
           "units": "amount: hundredths of an inch of total precipitation per 6 hours; odds: percent chance of more than 0.5, 1, 2, 3, 4, 5, 6 inches",
           "grid": GRID}
    form = {"amount": {"grid": FINE}, "odds": {"limits": list(LIMITS)}}
    for part, kind, hours, build in (("amount", "core", [6, MAX_HOUR], amounts), ("odds", "qmd", [24, MAX_ODDS, 264], odds)):
        run = latest(kind, now, hours)
        was = old.get(part, {})
        if was.get("run") == iso(run) and all(was.get(k) == v for k, v in form[part].items()):
            new[part] = old[part]
            print("already have", part, iso(run))
            continue
        print("fetching", part, iso(run), flush=True)
        new[part] = {"run": iso(run), **form[part], "periods" if part == "amount" else "windows": build(run)}
    if new["amount"] == old.get("amount") and new["odds"] == old.get("odds"):
        return
    new["made"] = now.strftime("%Y-%m-%dT%H:%MZ")
    with open(OUT, "w") as f:
        json.dump(new, f, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT), "bytes,", len(new["amount"]["periods"]), "periods,", len(new["odds"]["windows"]), "odds windows")


if __name__ == "__main__":
    main()
