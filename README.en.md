# NOTAM

[日本語](README.md) | English

Small command-line tools for fetching NOTAM / TFR information.

| Script | Source | Auth |
|---|---|---|
| `swim_dnotam.py` | Digital NOTAM from JCAB **SWIM** portal (Japan) | SWIM account required |
| `faa_tfr.py` | Temporary Flight Restrictions from **tfr.faa.gov** (US) | none |

Output messages and help text are in Japanese.

## Requirements

- Python 3.9 or later (developed on 3.14)
- [`requests`](https://pypi.org/project/requests/)

```sh
git clone https://github.com/ytsuboi/NOTAM.git
cd NOTAM
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The examples below assume the venv is active (so `python` is the venv's
Python). Run `source .venv/bin/activate` again in each new terminal, or use
`.venv/bin/python` instead of `python`.

## swim_dnotam.py — JCAB SWIM Digital NOTAM

Logs in to the JCAB (Japan Civil Aviation Bureau) SWIM portal
(`web.swim.mlit.go.jp`) and searches Digital NOTAMs.

### SWIM account

**You need your own SWIM account.** Register on the JCAB SWIM portal
(<https://top.swim.mlit.go.jp/>) before using this script. This tool only
automates the same search you can do in the portal's web UI; follow the SWIM
terms of use.

Credentials are read from environment variables:

```sh
cp .env.example .env     # .env is git-ignored
vi .env                  # set SWIM_USER / SWIM_PASS
source .env
```

| Variable | Meaning |
|---|---|
| `SWIM_USER` | SWIM login ID (e-mail address) |
| `SWIM_PASS` | SWIM password |

### Usage

```sh
python swim_dnotam.py PARA                 # keyword search
python swim_dnotam.py PARA GLIDER --or     # OR search (default: AND)
python swim_dnotam.py --fir RJJJ           # filter by FIR
python swim_dnotam.py --location RJTT      # filter by location (aerodrome)
python swim_dnotam.py --code RTCA          # filter by NOTAM code (4 letters after Q)
python swim_dnotam.py --location RJTT --full   # full ICAO-format NOTAM text
python swim_dnotam.py PARA --json          # raw JSON
python swim_dnotam.py --location RJTT --xml ./xml   # save AIXM XML, one file per NOTAM
```

| Option | Description |
|---|---|
| `keyword` | Keyword (positional, optional) |
| `--or` | Combine keywords with OR instead of AND |
| `--fir` | FIR, e.g. `RJJJ` |
| `--location` | Location indicator, e.g. `RJTT` |
| `--nof` | NOTAM office |
| `--code` | NOTAM code, e.g. `RTCA` |
| `--full` | Print the full ICAO-format NOTAM |
| `--json` | Print raw JSON |
| `--xml DIR` | Save each NOTAM's Digital NOTAM (AIXM XML) into `DIR` |

Default output is one NOTAM per entry: location, number, NOTAM code,
validity period, and the E) text. If F) / G) (lower / upper limits) are
present, they follow the text as e.g. `GND - 821FT AGL`.

Note: this uses the portal's internal web endpoints, not a documented public
API. It may break if the portal changes.

## faa_tfr.py — FAA TFR

Fetches the current and scheduled TFR list from the public endpoints of
<https://tfr.faa.gov/>. No account needed.

### Usage

```sh
python faa_tfr.py                          # all TFRs in the US
python faa_tfr.py --facility ZUA           # Guam CERAP
python faa_tfr.py --state GU --full        # with NOTAM text
python faa_tfr.py --type SECURITY          # filter by type (substring)
python faa_tfr.py --facility ZUA --kml ./tfr.kml   # save shapes as KML
python faa_tfr.py --json                   # raw JSON
```

| Option | Description |
|---|---|
| `--facility` | ARTCC / CERAP, e.g. `ZUA`, `ZBW` |
| `--state` | State code, e.g. `GU`, `MA` |
| `--type` | Filter by TFR type (case-insensitive substring) |
| `--full` | Print the NOTAM text of each TFR |
| `--json` | Print raw JSON |
| `--kml FILE` | Save TFR polygons as KML (e.g. for Google Earth) |

Note: since the FAA's USNS → NMS transition on 2026-04-18, some TFRs (such as
Special Security Instructions) may not appear on tfr.faa.gov, per the FAA's
notice. Always check official sources.

## Disclaimer

These tools are for convenience and situational awareness only. They are not
an official source of aeronautical information. Always verify NOTAMs and TFRs
through official briefing channels before flight.

## License

[MIT](LICENSE)
