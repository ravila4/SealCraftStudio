# SealCraft local Studio

The project supports Python 3.13 or 3.14, as declared in
`pyproject.toml`. Use an environment with the locked runtime dependencies
from `uv.lock`. Pillow supports historical crop tracing, and fontTools
supports CFF font outlines. Node.js must be on PATH for validating and
saving account-owned designs. For a new checkout, `uv sync --locked`
provisions the runtime dependencies. The commands below assume that
this environment is active.

For the local editor and Library, run the following command.

```sh
python -B app/server.py --port 8765
```

Open `http://127.0.0.1:8765/`. Set `SEALCRAFT_FONTTOOLS_PYTHON` to an
existing Python interpreter with fontTools if it is in a separate
environment. The bundled font assets and Unicode mappings retain their
license notices.

## Local account and saved-seal preview

Use the Django-backed loopback launcher to preview the account and My seals
interfaces. The simple editor server above has no account endpoints.

```sh
mkdir -p -m 700 .scratch/account-preview
python -B app/login.py --local-dir .scratch/account-preview --port 8765
```

The launcher creates its SQLite account database, applies the schema, and
prints the loopback URL. With no acceptance flag, sign-in providers are
disabled. To sign in and use My seals, choose one of the following
flags and use a **separate** existing directory with mode 700 under
`.scratch/` for each mode.

| Flag | Required environment variables |
| --- | --- |
| `--google-acceptance` | `SEALCRAFT_GOOGLE_ID`, `SEALCRAFT_GOOGLE_SECRET` |
| `--email-acceptance` | `SEALCRAFT_SMTP_HOST`, `SEALCRAFT_SMTP_PORT`, `SEALCRAFT_SMTP_SECURITY`, `SEALCRAFT_SMTP_USER`, `SEALCRAFT_SMTP_PASSWORD`, `SEALCRAFT_SENDER` |
| `--combined-acceptance` | All Google and SMTP variables above |

Google and combined acceptance require a fixed loopback port from 1024
to 65535 and a registered callback such as
`http://127.0.0.1:8765/auth/google/callback`. SMTP security must be
`starttls` or `implicit-tls`. Supply credentials privately in the
environment for the selected mode, and keep the account database and
credentials outside Git. Use a disposable test account for acceptance.
Unset live provider credentials before running tests or the disabled preview.
The provider-enabled launcher is intended for local testing only.

## Provision historical Library data

Historical data is managed outside this repository. Set `SEALCRAFT_DATA_ROOT`
(or the existing `SEALLIB_DATA_ROOT` alias) to a trusted local directory
with this layout. The default data root is `datasets/runtime`.

```text
external-data/
  catalog/slice.sqlite
  corpus/seallib.sqlite
  source_catalog.sqlite
  compatibility.json
  web/source-forms-pilot.js        optional
  web/legacy-source-record.js      optional
  web/source-forms-pilot.json      optional pack for manual import
  <media directories>/
```

The databases must use the existing Library schema. Media directories must
contain the original files referenced by the catalog, including verified crops
and recorded vectors. The application opens SQLite databases read-only and
checks crop hashes and vector geometry during selection.

`compatibility.json` describes source-specific conventions in the external
catalog. Its fields are:

| Field | Meaning |
| --- | --- |
| `assetRoots` | Object mapping stored path prefixes to relative media directories under the data root. |
| `impressionKeyPrefix` | Prefix used with numeric impression IDs in the corpus index and impression-media endpoint. |
| `relatedEditionWork` | Work ID whose source link refers to a related edition. |
| `creditChinese` | Object mapping stored work credits to localized credits. |
| `origins` | Object keyed by record origin, with optional `database`, `dataset`, and `url` overrides. |

Use the matching configuration from the same catalog release. Both stored
prefixes and media directories must be nonempty relative paths without `..`
components. A mapped media directory may be an explicitly provisioned local
symlink to a trusted media directory outside the data root. An existing
mapped root must resolve to a directory, and each requested media file must
resolve inside that directory.
Treat the configuration and directories as trusted local provisioning.

The server loads compatibility configuration from a regular file at startup.
Missing, non-regular or invalid configuration leaves Studio available and
disables Library queries with HTTP 503 (`configuration_missing` or
`configuration_invalid`). A missing required database returns HTTP 503
(`data_missing`), and SQLite errors return HTTP 503 (`data_unavailable`).
Repair provisioning and restart the server to reload configuration. The
external browser scripts are trusted executable JavaScript and must be
provisioned only from a verified local source. The server exposes the two
explicitly named scripts at their existing URLs. The JSON pack can be
imported manually from the Studio. Keep these files and all historical
records outside Git.

When historical data is absent, the font-based Studio still opens. Library
queries require the databases and media. Designs with embedded source-form
snapshots can reopen without a catalog. Legacy checksum-only traces require
the exact matching optional script, otherwise opening the design reports the
existing unresolved-source error. Use the local HTTP server to load externally
managed historical scripts. Direct `file:` mode supports font-based designs
and embedded snapshots but does not load the external scripts.

## Tests

Use Python 3.13 or 3.14 with the runtime dependencies and the `test`
dependency group from `pyproject.toml` (pytest and pytest-django).
Node.js must also be on PATH for the saved-seal validation tests. To
provision a fresh test environment, use `uv sync --locked --group test`.
From the repository root, run the complete Python suite.

```sh
python -m pytest
```

The configuration collects both `app/tests/` and `tests/`, including
the data rebuild and account tests. Set `SEALCRAFT_FONTTOOLS_PYTHON` to
an existing interpreter with fontTools to include the CFF test.
The Library and corpus tests use synthetic data, and authentication tests
use synthetic Google and SMTP responses.

The JavaScript tests require Node.js. For the browser tests, use Node.js
22 or newer with the locked `playwright-core` dependency in
`package-lock.json` (`npm ci` provisions it in a fresh checkout). Set `SEALCRAFT_FIREFOX` and `SEALCRAFT_CHROMIUM`
to existing browser executables before running pytest to enable its
sign-in, Google and header-order browser cases. Without those browser
paths, the corresponding cases are skipped.

```sh
for test in app/tests/test_*.js; do node "$test" || exit; done
```

The separate saved-seal browser suite uses the Python Playwright package
and a compatible Chromium already available in its browser cache
(`PLAYWRIGHT_BROWSERS_PATH` can point to an existing cache). Run it from
the repository root with
`PYTHONPATH=app python app/tests/browser_saved_seals.py`. The physical
seal and other standalone browser scripts under `app/tests/` use an
existing browser and, where required, a disposable local preview port.
Historical selection in a live preview requires a provisioned Library.
For the standalone browser scripts, `SEALCRAFT_BROWSER_EXECUTABLE`
selects Chromium for the physical seal test, and `SEALCRAFT_CHROME`
selects Chrome for the custom outline, translation and layout tests.

## Rebuild historical Library data

The reproducible segmentation, catalog and corpus tools are in `scripts/`,
`corpus/` and the source-specific Python files under `datasets/`.
Publisher files, curated source annotations, generated catalogs and media
are kept outside Git. Keep each publisher's license and attribution with
the source files and derived data.

With the required source files and curated inputs provisioned, run the
following command.

```sh
python scripts/rebuild_library.py \
  --raster-python /path/to/raster/python \
  --image-python /path/to/image/python \
  --workers 10
```

The full rebuild uses Poppler, Tesseract, Pillow, NumPy, OpenCV, SciPy and
the native Cairo/librsvg libraries. To reproduce the reference PNG
checksums, use Pillow 13.0.0 built with zlib 1.2.12 for the raster stages.
Different PNG encoders can produce different hashes for identical pixels.
The image interpreter uses OpenCV 4.13.0, NumPy 2.4.2, Pillow 12.1.1 and
SciPy 1.17.1. Run `python scripts/rebuild_library.py --help` for options.

A private source bundle contains publisher files and curated inputs,
including the annotation files listed in `scripts/pack_source_bundle.py`.
Create it with `python scripts/pack_source_bundle.py datasets/source.zip`
in a provisioned workspace. In a fresh checkout, add
`--source-bundle /path/to/source.zip` to the rebuild command to unpack
it into `datasets/` first. The unpacker refuses to replace existing
source files. Keep the archive in an ignored directory or outside the
checkout.

The full rebuild refuses to run if `datasets/library` already exists.
Use the individual stage commands to continue an incomplete rebuild.
Completed Guxi page checkpoints can be reused by the Guxi stage. For
other stages, preserve prior results and move incomplete stage output
aside before regenerating it.

```sh
python scripts/rebuild_sources.py --stage luo --python /path/to/raster/python
python scripts/rebuild_sources.py --stage shizhong --python /path/to/raster/python
python scripts/rebuild_sources.py --stage guxi --python /path/to/image/python --workers 10
python scripts/rebuild_catalog.py --python /path/to/image/python --workers 10
```

Run only the needed stages, in order, after unpacking and indexing the
CODH archives. If CODH output is missing, run the following stages first.
Preserve incomplete destination directories before unpacking again.

```sh
python scripts/unpack_sources.py \
  datasets/codh/raw/codh-tensho-cc-by-sa.zip \
  datasets/codh/raw/codh-tensho-cc-by-nc-sa.zip
/path/to/raster/python scripts/build_codh_catalog.py \
  --annotations datasets/library-inputs/codh-source-annotations.json
```

The catalog stage consumes all completed source stages.
If it failed partway through, preserve the partial corpus, catalog and
vector outputs and any generated source-work database before rebuilding
them. The individual commands accept `--help`.

The completed rebuild produces `datasets/library`, including the
compatibility configuration. Set `SEALCRAFT_DATA_ROOT=datasets/library`
when running either local launcher. The optional legacy browser payloads
are separate from the rebuild. Provision the exact matching files in
`datasets/library/web/` only if needed, as described above.

Compare generated segmentation, catalogs and media against an existing
reference release with these commands.

```sh
python scripts/verify_library.py \
  --reference /path/to/reference-media --data datasets/library
python scripts/verify_catalog.py \
  --reference /path/to/reference-media \
  --data datasets/library \
  --backup /path/to/reference-database-backup \
  --reference-config /path/to/reference-compatibility.json
```

The backup directory must contain `catalog/slice.sqlite`,
`corpus/seallib.sqlite` and `source_catalog.sqlite` from the same
reference release. The reference compatibility file maps the stored asset
prefixes to its original media directories. The verifiers write reports
under the rebuilt data directory and return a nonzero exit status if they
find missing records, missing media or unexpected differences. The catalog
verifier accepts SVG files with matching view boxes and path geometry even
if their bytes differ.

## License

The project code is licensed under the MIT license (see [LICENSE](LICENSE)).
Bundled fonts, extracted font outlines and Unicode data retain their original
licenses and notices under `app/web/`. The MIT license does not grant rights
to third-party assets or historical source material.
