#!/usr/bin/env python3
"""Bulk downloader for Binance public data (daily files) with checksum verification.

Standard library only. Run it on YOUR machine (the Claude sandbox cannot reach the site).

Examples:
  python3 download_binance.py --symbol BNBUSDT --start 2024-06-01 --end 2024-06-30 \
      --types trades klines --interval 1m --out ./data
  python3 download_binance.py --symbol ETHUSDT --start 2025-01-01 --end 2025-01-07 \
      --types trades --out ./data

Layout written:
  <out>/zips/<type>/<SYMBOL>/<file>.zip (+ .CHECKSUM)
  <out>/csv/<type>/<SYMBOL>/<file>.csv         (files have NO header row)
  <out>/manifest.csv                           (one line per file: status, sha256, rows not counted here)

Statuses: ok, skipped (already there), missing (404: file does not exist for that date),
          checksum_failed, error.  A 'missing' date is itself useful data-quality information.
"""
import argparse
import csv
import datetime as dt
import hashlib
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile

DEFAULT_BASE = "https://data.binance.vision"


def daterange(start, end):
    d = start
    while d <= end:
        yield d
        d += dt.timedelta(days=1)


def build_name_and_path(dtype, symbol, day, interval):
    ds = day.isoformat()
    if dtype == "trades":
        name = f"{symbol}-trades-{ds}"
        path = f"data/spot/daily/trades/{symbol}/{name}"
    elif dtype == "klines":
        name = f"{symbol}-{interval}-{ds}"
        path = f"data/spot/daily/klines/{symbol}/{interval}/{name}"
    else:
        raise ValueError(f"unsupported type: {dtype}")
    return name, path


def fetch(url, dest, timeout=60, retries=3):
    """Download url to dest. Returns 'ok', 'missing' or raises after retries."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "hdb-doctor-downloader/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r, open(dest + ".part", "wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            os.replace(dest + ".part", dest)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "missing"
            last = e
        except urllib.error.URLError as e:
            if isinstance(e.reason, FileNotFoundError):   # file:// mirror used in tests
                return "missing"
            last = e
        except (TimeoutError, ConnectionError, OSError) as e:
            last = e
        time.sleep(2 * attempt)
    raise RuntimeError(f"failed after {retries} tries: {url}: {last}")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_expected_hash(checksum_path):
    # sha256sum format: "<hash>  <filename>"
    with open(checksum_path, "r", encoding="utf-8") as f:
        return f.read().split()[0].strip().lower()


def safe_extract(zip_path, out_dir):
    """Extract only plain file names (no folders, no '..')."""
    names = []
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if os.path.basename(info.filename) != info.filename or info.filename.startswith("."):
                raise ValueError(f"unsafe name in zip: {info.filename!r}")
            z.extract(info, out_dir)
            names.append(info.filename)
    return names


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--symbol", required=True)
    ap.add_argument("--start", required=True, type=dt.date.fromisoformat)
    ap.add_argument("--end", required=True, type=dt.date.fromisoformat)
    ap.add_argument("--types", nargs="+", default=["trades", "klines"], choices=["trades", "klines"])
    ap.add_argument("--interval", default="1m")
    ap.add_argument("--out", required=True)
    ap.add_argument("--base", default=DEFAULT_BASE, help="base URL (a file:// mirror can be used for tests)")
    ap.add_argument("--pause", type=float, default=0.5, help="seconds to wait between files (be polite)")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    manifest_path = os.path.join(a.out, "manifest.csv")
    new_manifest = not os.path.exists(manifest_path)
    counts = {}
    with open(manifest_path, "a", newline="") as mf:
        mw = csv.writer(mf)
        if new_manifest:
            mw.writerow(["utc_time", "type", "symbol", "date", "status", "sha256", "file"])
        for day in daterange(a.start, a.end):
            for dtype in a.types:
                name, rel = build_name_and_path(dtype, a.symbol, day, a.interval)
                zdir = os.path.join(a.out, "zips", dtype, a.symbol)
                cdir = os.path.join(a.out, "csv", dtype, a.symbol)
                os.makedirs(zdir, exist_ok=True)
                os.makedirs(cdir, exist_ok=True)
                zpath = os.path.join(zdir, name + ".zip")
                cpath = os.path.join(cdir, name + ".csv")
                status, digest = "ok", ""
                try:
                    if os.path.exists(cpath):
                        status = "skipped"
                    else:
                        s1 = fetch(f"{a.base}/{rel}.zip", zpath)
                        s2 = fetch(f"{a.base}/{rel}.zip.CHECKSUM", zpath + ".CHECKSUM") if s1 == "ok" else "missing"
                        if s1 == "missing":
                            status = "missing"
                        elif s2 == "missing":
                            status = "error"          # zip without checksum: do not trust it
                        else:
                            digest = sha256_of(zpath)
                            if digest != read_expected_hash(zpath + ".CHECKSUM"):
                                status = "checksum_failed"
                                os.replace(zpath, zpath + ".BAD")
                            else:
                                safe_extract(zpath, cdir)
                except Exception as e:  # keep going; record the problem
                    status = "error"
                    print(f"  ! {name}: {e}", file=sys.stderr)
                counts[status] = counts.get(status, 0) + 1
                mw.writerow([dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                             dtype, a.symbol, day.isoformat(), status, digest, name])
                mf.flush()
                print(f"{day} {dtype:7s} {status}")
                if status == "ok":
                    time.sleep(a.pause)
    print("summary:", counts)
    sys.exit(1 if counts.get("checksum_failed") or counts.get("error") else 0)


if __name__ == "__main__":
    main()
