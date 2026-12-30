# SealCraft Studio

SealCraft Studio is a local web app for designing Chinese seal-script seals.
You can start right away with the bundled fonts, optionally connect an external
historical seal Library to browse and trace real impressions, or preview
accounts and saved seals locally.

## Quick start

Requires Python 3.13 or 3.14 (managed with `uv`) and Node.js on `PATH`.

```sh
uv sync --locked
python -B app/server.py --port 8765
```

Open `http://127.0.0.1:8765/`.

If `fontTools` lives in a different Python environment, point
`SEALCRAFT_FONTTOOLS_PYTHON` to that interpreter.

## Local accounts and saved seals

`app/server.py` runs only the editor and Library. To preview sign-in and
**My seals**, start the account launcher instead:

```sh
mkdir -p -m 700 .scratch/account-preview
python -B app/login.py --local-dir .scratch/account-preview --port 8765
```

Sign-in is disabled by default. To test live providers locally, pass a flag
with its required environment variables:

| Flag | Required environment variables |
| --- | --- |
| `--google-acceptance` | `SEALCRAFT_GOOGLE_ID`, `SEALCRAFT_GOOGLE_SECRET` |
| `--email-acceptance` | `SEALCRAFT_SMTP_HOST`, `SEALCRAFT_SMTP_PORT`, `SEALCRAFT_SMTP_SECURITY`, `SEALCRAFT_SMTP_USER`, `SEALCRAFT_SMTP_PASSWORD`, `SEALCRAFT_SENDER` |
| `--combined-acceptance` | All Google and SMTP variables above |

- Use a separate mode-`700` directory under `.scratch/` for each mode.
- Google and combined modes need a fixed port (`1024`-`65535`) and a registered
  callback such as `http://127.0.0.1:8765/auth/google/callback`.
- Set `SEALCRAFT_SMTP_SECURITY` to `starttls` or `implicit-tls`, use a
  disposable test account, keep credentials out of Git, and unset them before
  running tests.

## Historical Library data

Without historical data, the font-based Studio works and designs with embedded
source-form snapshots reopen normally; only Library queries need the external
dataset.

| Source | Contents | Use |
| --- | --- | --- |
| CODH Seal Script Dataset (v2.0, DOI `10.20676/00000390`; CC BY-SA and CC BY-NC-SA) | ~181k cropped seal-script characters from 12 historical seal books | Character search and vector tracing |
| *Guxi Huibian* (古璽匯編, 1994 printing of 1981 ed.; local copy) | ~5,700 ancient seal impressions with catalog readings and transcriptions | Whole-seal impression browsing, inscription lookup, and tracing |
| *Guxi Wenzizheng* / *Hanyin Wenzizheng* (古璽文字徵 / 漢印文字徵, Luo Fuyi, 1930 NTUL ed.) | Seal-script dictionary glyph crops (vols. 1-2 in the rebuild) | Historical character variants and tracing |
| *Shizhong Shanfang Yinju* (十鐘山房印舉, Chen Jieqi, 1883 NLC ed.) | Sampled seal impressions and character crops (vols. 1 and 50 pilot) | Pilot whole-seal impressions and character forms |

Historical records and media are not included in this repo and need to be
downloaded from their sources. Point `SEALCRAFT_DATA_ROOT` (default:
`datasets/runtime`) to a directory containing `catalog/slice.sqlite`,
`corpus/seallib.sqlite`, `source_catalog.sqlite`, and its media folders.
Restart the server after updating data files.

## Rebuilding historical data

The rebuild tools live in `scripts/`, `corpus/`, and `datasets/`, and require
Poppler, Tesseract, Cairo, librsvg, Pillow, NumPy, OpenCV, and SciPy.

```sh
python scripts/rebuild_library.py \
  --raster-python /path/to/raster/python \
  --image-python /path/to/image/python \
  --workers 10
```

This writes `datasets/library`; pass `SEALCRAFT_DATA_ROOT=datasets/library` to
use it.

- To copy source PDFs, archives, and curated inputs to a fresh checkout, pack
  them with `python scripts/pack_source_bundle.py datasets/source.zip` and pass
  `--source-bundle` to `rebuild_library.py`.
- To resume an incomplete build stage by stage, use `scripts/unpack_sources.py`,
  `scripts/build_codh_catalog.py`, `scripts/rebuild_sources.py`, and
  `scripts/rebuild_catalog.py` (all accept `--help`).
- To compare a rebuild against a reference release, run
  `scripts/verify_library.py` and `scripts/verify_catalog.py`.

## Tests

```sh
uv sync --locked --group test
python -m pytest
for test in app/tests/test_*.js; do node "$test" || exit; done
```

Pytest runs `app/tests/` and `tests/` using synthetic Library and auth data.

For browser tests, install `playwright-core` with `npm ci` (Node.js 22+). Set
`SEALCRAFT_FIREFOX` and `SEALCRAFT_CHROMIUM` to enable pytest's browser cases,
or run `PYTHONPATH=app python app/tests/browser_saved_seals.py` for the
saved-seal suite. Standalone scripts under `app/tests/` use
`SEALCRAFT_BROWSER_EXECUTABLE` or `SEALCRAFT_CHROME`; set
`SEALCRAFT_FONTTOOLS_PYTHON` to include the CFF test.

## License

Project code is licensed under the MIT License; see [LICENSE](LICENSE). Bundled
fonts, extracted outlines, and Unicode data keep their original notices under
`app/web/` ([app/web/FONT-SOURCES.md](app/web/FONT-SOURCES.md)). Historical
source material remains subject to each publisher's license.
