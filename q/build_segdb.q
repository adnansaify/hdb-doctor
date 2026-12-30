/ build_segdb.q
/ Builds a 3-segment klines database from the Binance CSV files, then loads it and checks it.
/ How to run: open a terminal IN the folder that contains data/csv/klines/BTCUSDT/ and run
/     q build_segdb.q
/ (if q is not on your PATH, use the full path to q.exe and keep the same working folder)
/ The database folders (segdb, seg1, seg2, seg3) are created in that same folder.
/ When it finishes, q stays open with the database loaded, so you can query it.

/ ---- 1. settings ----
/ base = the folder everything lives in. By default it is the folder you ran q from.
/ To use another folder, replace the next line with a literal path, e.g.  base:`:C:/my/folder
cwd:$[.z.o in `w32`w64; raze system "cd"; raze system "pwd"];
base:hsym `$ssr[cwd;"\\";"/"];

root:` sv base,`segdb
seg1:` sv base,`seg1
seg2:` sv base,`seg2
seg3:` sv base,`seg3
segs:(seg1;seg2;seg3)
dir:` sv base,`data`csv`klines`BTCUSDT
parFile:` sv root,`par.txt
-1 "base folder: ",1_string base;

/ ---- 2. functions ----
/ funct1: list the .csv files in a folder and read the date from each file name. Returns (names;dates).
funct1:{[input_dir]
  getDate:{[x] "." sv -3#"-" vs -4_x};
  names:string key input_dir;
  names:names where names like "*.csv";
  dates:"D"$getDate each names;
  (names;dates)}

/ funct2: read ONE csv file and write it as one date folder inside the given segment.
/ root = where the shared sym file lives, seg = segment folder, d = the date. Returns the path it wrote.
funct2:{[root;dir;seg;name;d]
  dir:string dir;
  fpath:`$dir,"/",name;
  klines:flip `openTime`open`high`low`close`volume`closetime`quoteVol`trades`takerBase`takerQuote!("JFFFFFJFJFF ";",") 0:fpath;
  klines:update sym:`BTCUSDT,time:1970.01.01D00:00:00+1000*openTime from klines;
  klines:delete openTime,closetime from klines;
  klines:`sym`time`open`high`low`close`volume`quoteVol`trades xcols klines;
  klines:`sym`time xasc klines;
  p:`$(string .Q.par[seg;d;`klines]),"/";
  e:.Q.en[root;klines];
  p set e;
  @[.Q.par[seg;d;`klines];`sym;`p#];
  p}

/ ---- 3. find the files ----
r:funct1[dir]
if[0=count r 0; '"no csv files found in ",string dir];
-1 "csv files found: ",string count r 0;

/ ---- 4. pick a segment for each file: 1st file seg1, 2nd seg2, 3rd seg3, 4th seg1, ... ----
segsfor:segs (til count r 1) mod count segs;

/ ---- 5. write every day into its segment ----
written:funct2[root;dir]'[segsfor;r 0;r 1];
-1 "day folders written: ",string count written;

/ ---- 6. write par.txt (one segment path per line, no leading colon) ----
parFile 0: 1_'string segs;

/ ---- 7. show the root folder and par.txt (before loading) ----
-1 "root folder contains:";
show key root;
-1 "par.txt contains:";
show read0 parFile;

/ ---- 8. load the database and check it ----
system "l ",1_string root;
-1 "rows per date:";
res:select n:count i by date from klines;
show res;
-1 "dates in the database: ",string count res;
