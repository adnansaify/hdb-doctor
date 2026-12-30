# HDB Doctor

A learning-in-public project in **kdb+/q** with a small Python helper.

**The idea:** q finds problems in a kdb+ historical database (HDB), AI explains each problem and proposes a fix from a fixed list of allowed actions, q tests the fix on a copy (dry run), a human approves, q applies it, and q checks again.

```
DETECT -> EXPLAIN -> PROPOSE -> DRY RUN -> APPROVE -> APPLY -> VERIFY
  q         AI        AI         q         human      q        q
```

AI never touches the database. It only writes text. q does every check and every change.

## Status

| Part | What | State |
|---|---|---|
| 1 | Download Binance public data and build a segmented HDB in q | **done** |
| 2 | Data-quality checks and a fault-injection scoreboard | next |
| 3 | Performance checks (attributes, sort order, partition sizes, compression) | planned |
| 4 | AI incident notes and the approve-and-fix loop | planned |
| 5 | Live data through kdb-tick | optional |

The full plan is in [docs/roadmap.md](docs/roadmap.md).

## Part 1: what it builds

- 30 days (2026-11-13 to 2026-12-12) of BTCUSDT 1-minute klines from Binance public data
- 1440 rows per day, 43,200 rows in total
- A **segmented** HDB: 3 segment folders, 10 dates in each, one shared `sym` file in the root, a `par.txt` that lists the segments, and the `p#` (parted) attribute on `sym` in every date folder

![Output of build_segdb.q](docs/screenshots/build_output.png)

## Run it

You need Python 3.8+ (standard library only) and [kdb+ Personal Edition](https://kx.com/kdb-personal-edition-download/) (non-commercial use).

**1. Download the data** (klines, 1-minute bars). Each file is checked against Binance's `.CHECKSUM` file and recorded in `data/manifest.csv`:

```
python python/download_binance.py --symbol BTCUSDT --start 2026-11-13 --end 2026-12-12 --types klines --interval 1m --out ./data
```

This writes the CSV files to `data/csv/klines/BTCUSDT/`. They have no header row.

**2. Build the database.** Run q from the repo folder. The script uses the folder you run it from as its base folder:

```
q q/build_segdb.q
```

The script creates `segdb/` (the root, with `par.txt` and `sym`) and `seg1/`, `seg2/`, `seg3/` next to `data/`. When it finishes, q stays open with the database loaded:

```q
select count i by date from klines
```

If q cannot find your licence file when started from another folder, set `QLIC` to the folder that holds it (cmd: `set QLIC=C:\path\to\q\folder`).

**Rebuilding:** delete `segdb`, `seg1`, `seg2` and `seg3` first. Files are assigned to segments by position, so a changed file list can otherwise leave stale date folders behind.

## How the segmented database is built

- Files are dealt out to the segments in turn: 1st file to `seg1`, 2nd to `seg2`, 3rd to `seg3`, 4th to `seg1`, and so on.
- For each day the script sorts by `sym` and `time`, enumerates the symbols with `.Q.en`, and writes the table with `set`. The path comes from `.Q.par[segment; date; `klines]`, with a trailing `/` so q writes a splayed table.
- `.Q.en` gets the **root** folder, while `.Q.par` and `set` get the **segment** folder. This keeps one shared `sym` file in the root. Giving `.Q.en` a segment folder creates a second `sym` file.
- After each write, `p#` is applied to `sym`. This works only because the data was sorted first.
- `par.txt` has one segment path per line, with no leading `:` and no trailing slash. Loading the root folder (`\l segdb`) loads all segments as one database.
- Binance timestamps in the spot files are in microseconds (from 2025), converted with `1970.01.01D00:00:00+1000*openTime`.

## Repo layout

```
python/download_binance.py   downloader with checksum verification and a manifest
q/build_segdb.q              builds and checks the segmented HDB
docs/roadmap.md              the whole plan
docs/screenshots/            run output
```

## Notes

- Built with kdb+ 4.1 Personal Edition, which is for non-commercial use. No licence file, binary or data is stored in this repo.
- Market data comes from [Binance public data](https://data.binance.vision) and is not redistributed here. Use the downloader to fetch it yourself. This project is not affiliated with Binance or KX.
- Built step by step as a learning project. Corrections and suggestions are welcome.
