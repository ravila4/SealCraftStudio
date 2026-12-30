# SealCraft local Studio

Run the Studio with `python3 -B app/server.py --port 8765`, then open
`http://127.0.0.1:8765/`. Python 3.10 or newer is required. Pillow supports
historical crop tracing, and fontTools supports CFF font outlines. Set
`SEALCRAFT_FONTTOOLS_PYTHON` to an existing Python interpreter with fontTools
when it is installed in a separate environment. The bundled font assets and
Unicode mappings are retained with their license notices.

## Provision historical Library data

Historical data is managed outside this repository. Set `SEALCRAFT_DATA_ROOT`
(or the existing `SEALLIB_DATA_ROOT` alias) to a trusted local directory with
this layout.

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
explicitly named scripts at their existing URLs. The JSON pack can be imported manually from the
Studio. Keep these files and all historical records outside Git.

When historical data is absent, the font-based Studio still opens. Library
queries require the databases and media. Designs with embedded source-form
snapshots can reopen without a catalog. Legacy checksum-only traces require
the exact matching optional script, otherwise opening the design reports the
existing unresolved-source error. Use the local HTTP server to load externally
managed historical scripts. Direct `file:` mode supports font-based designs
and embedded snapshots but does not load the external scripts.

## Tests

Run `python -m pytest app/tests` in an environment containing pytest and
Pillow. Set the fontTools interpreter for the CFF test. Run each
`app/tests/test_*.js` file using Node. The tracked Library tests use synthetic
records and geometry, so they require no historical source data. Browser tests
that exercise historical selection require the external Library provisioned
as described above.

Dataset acquisition, OCR, and corpus preparation remain with the separately
managed source-data workspace. They produce the runtime files consumed here.

## License

The project code is licensed under the MIT license (see [LICENSE](LICENSE)).
Bundled fonts, extracted font outlines and Unicode data retain their original
licenses and notices under `app/web/`. The MIT license does not grant rights
to third-party assets or historical source material.
