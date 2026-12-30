"""Public source notices and attribution files from the Library release."""

from html import escape
import json
from pathlib import Path

from library import LibraryUnavailable
from library_release import ATTRIBUTION, REVIEW


DOWNLOADS = {f"/source-attribution/{Path(name).name}": name for name in ATTRIBUTION}
CONTENT_TYPES = {
    ".csv": "text/csv; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


def release_file(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Invalid source attribution file")
    return path


def download(root, route):
    path = release_file(root, DOWNLOADS[route])
    return path.read_bytes(), CONTENT_TYPES[Path(route).suffix]


def page(root):
    try:
        review = json.loads(release_file(root, REVIEW).read_bytes())
        notices = "\n".join(
            f"<dt>{escape(source)}</dt>"
            f"<dd><p>{escape(entry['rights'])}</p><p>{escape(entry['notice'])}</p></dd>"
            for source, entry in sorted(review.items())
        )
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
        raise LibraryUnavailable("source_credits_unavailable") from exc

    downloads = "\n".join(
        f'<li><a href="{route}">{Path(route).stem.upper()} ({Path(route).suffix[1:].upper()})</a></li>'
        for route in DOWNLOADS
        if (root / DOWNLOADS[route]).is_file()
    )
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Historical forms source credits | SealCraft Studio</title>
<style>
body {{ color: #29221c; background: #faf7f2; font: 1rem/1.55 system-ui, sans-serif;
       max-width: 52rem; margin: 2rem auto; padding: 0 1rem; overflow-wrap: anywhere; }}
a {{ color: #852e25; }} dt {{ font-weight: bold; }} dd {{ margin: 0 0 1.5rem; }}
dd p {{ margin: .25rem 0; }}
</style>
<main>
<p><a href="/">SealCraft Studio</a></p>
<h1>Historical forms source credits</h1>
<h2>CODH Tensho Typeface Dataset</h2>
<p><span lang="ja">篆書字体データセット</span>, collected from several institutions by
the National Institute of Japanese Literature and processed by CODH and DHII.
<a href="https://doi.org/10.20676/00000390">DOI 10.20676/00000390</a>.</p>
<p>SealCraft includes processed crops and vectors. The source notices identify
materials under <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>
and <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>.</p>
<ul>
<li><a href="/codh-provider-ja.txt">CODH original image providers and holders (Japanese text)</a></li>
<li><a href="https://codh.rois.ac.jp/tensho/">CODH dataset and attribution instructions</a></li>
{downloads}
</ul>
<h2>Source notices</h2>
<dl>{notices}</dl>
</main>
</html>
""".encode("utf-8")
