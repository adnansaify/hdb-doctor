# HDB Doctor: the whole map

Goal: a portfolio project in kdb+/q plus AI that shows kdb/q skills for a fintech developer job. Free tools and public Binance data only.

## The idea in one line

q finds the problems in an HDB, AI explains them and proposes a fix, q tests the fix on a copy, you approve, q applies it, and q checks again.

```
DETECT ---> EXPLAIN ---> PROPOSE ---> DRY RUN ---> APPROVE ---> APPLY ---> VERIFY
 (q)         (AI)         (AI)         (q)          (you)        (q)        (q)
```

AI never touches the database. It only writes text. q does every check and every change.

## The stages

| Stage | What we build | Main kdb/q skills | Status |
|---|---|---|---|
| 1 | The HDB: Binance klines in a partitioned DB and a 3-segment DB, `p#` on `sym`, one build script | `set`, `.Q.en`, `.Q.par`, `par.txt`, attributes, functions, each-both | done |
| 2 | **Data quality checks and a fault-injection scoreboard** | qSQL, `findings` table, joins, functions returning tables | **next** |
| 3 | Performance Doctor | `\ts`, attributes, sort order, partition sizes, compression | after 2 |
| 4 | AI incident notes and the approve-and-fix loop | JSON from q, whitelisted fix actions, dry run on a copy | after 3 |
| 5 | Optional: live data with kdb-tick | tickerplant, RDB, end-of-day write | optional |
| Finish | GitHub repo, README, LinkedIn post, short demo | writing, presenting | last |

## Stage 2 in detail: data quality checks

Every check is a function that returns a table of problems. An empty table means healthy. The Doctor joins all the results into one `findings` table with columns `check`, `date`, `detail` (and later `severity`).

| Group | Checks |
|---|---|
| Structure | every `par.txt` path exists; every date appears in only one segment; same columns in every segment; `sym` numbers inside the `sym` file; no date folders in the root; each date folder has the `klines` table |
| Row level | rows per date equals 1440; duplicate `time` rows; missing minutes (gaps); times outside their own date |
| Value level | `high` below `low`; `open` or `close` outside the `low` to `high` range; price or volume not positive; trades count negative |

Order of work in Stage 2:
1. Create the empty `findings` table.
2. Write the checks one at a time, starting with rows per date (`chkRows`).
3. Baseline run: on clean data every check must return nothing.
4. Fault injection on a copy of the DB.
5. The scoreboard: faults injected against faults caught.

## Fault injection list (for the scoreboard)

| Fault | How we inject it | Which check should catch it |
|---|---|---|
| Missing minutes | delete some rows in a day | row count and gap checks |
| Duplicate rows | append copies of rows | duplicate check, row count |
| Broken OHLC | make `high` lower than `low` | value checks |
| Zero or negative volume | overwrite values | value checks |
| Missing date folder | remove one date from a segment | date continuity and structure checks |
| Missing `.d` file or table | remove the `.d` file | structure checks, `.Q.chk` |
| Date in two segments | copy a date folder into another segment | segment overlap check |
| `par.txt` path wrong | edit one line | `par.txt` check |
| Unsorted data or lost `p#` | rewrite a column unsorted | performance checks |

Scoreboard target: injected N, detected N, and no false alarms on the clean data.

## Stage 3: Performance Doctor

- Time typical queries with `\ts` (one symbol, one date, a date range).
- Check that `p#` is on `sym` in every partition.
- Check that each partition is sorted by `sym` and `time`.
- Report partition sizes and file counts per segment (too many tiny files, uneven segments).
- Show compression state and the possible saving on old partitions.
- Fault test: remove `p#` or unsort one day, show the slow query, then fix it and show the faster one.

## Stage 4: AI incident notes and the approve-and-fix loop

1. q writes each finding as JSON (check, date, detail, the related file paths).
2. AI turns it into a plain-English incident note and proposes one fix from a **fixed list of allowed actions** (for example `rebuild_day`, `add_missing_table`, `set_parted_attribute`, `remove_duplicate_rows`).
3. q checks the proposal against the allowed list, then does a **dry run on a copy** of the DB and reports what would change.
4. You approve or reject.
5. q applies the fix to the real DB and runs the checks again. The incident is only closed when the checks pass.

The safety design is the selling point: AI proposes, q verifies, a human approves.

## Learning that runs alongside

| Module | Needed for |
|---|---|
| 5 Attributes | Stage 3 |
| 6 Schema design | Stage 2 and 3 |
| 7 Loading data (`.Q.fs`, `.Q.fsn`) | adding the trades table |
| 8 Querying (`aj`, `wj`, `xbar`, `fby`, `\ts`) | Stages 2 and 3 |
| 9 Compression | Stage 3 |
| 10 Maintenance and repair (`.Q.chk`, dbmaint) | Stages 2 and 4 |
| 11 to 12 Real system, operations | Stage 5 and interviews |

## Optional extras

- Add ETHUSDT and BNBUSDT, so `p#` and queries use several symbols.
- Add the trades table (about 13 GB for 30 days of BTCUSDT, so load a few days only) and check 1-minute bars rebuilt from trades against the klines. This test passed in Python on BNBUSDT.
- kdb+ Personal Edition is for non-commercial use. Consider KDB-X Community Edition if the project is shown in a commercial setting.

## What the finished project looks like on GitHub

```
hdb-doctor/
  build/    download_binance.py, build_segdb.q
  doctor/   checks_structure.q, checks_data.q, checks_perf.q, inject.q, repair.q, doctor.q
  ai/       prompts, example incident notes
  docs/     scoreboard results, screenshots
  README.md
```

## Done means

1. One script builds the DB from the downloaded files.
2. One command runs all the checks and prints the `findings` table.
3. The scoreboard shows every injected fault caught and no false alarms.
4. The approve-and-fix loop repairs at least 3 fault types with a dry run and a re-check.
5. The README explains it so a stranger can run it.
