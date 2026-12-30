import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[2] / 'scripts/rebuild_sources.py'
spec = importlib.util.spec_from_file_location('rebuild_sources', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_page_shards_cover_all_pages_once():
    pages = list(range(23, 40))
    shards = module.page_shards(pages, 4)
    assert sorted(page for shard in shards for page in shard) == pages
    assert max(map(len, shards)) - min(map(len, shards)) <= 1


def test_accepts_only_expected_extraction_failures():
    assert module.check_guxi_coverage({'pages_remaining': [71, 73]}, [71, 73])
    assert not module.check_guxi_coverage({'pages_remaining': [71, 73, 99]}, [71, 73])
    assert not module.check_guxi_coverage({'pages_remaining': [71]}, [71, 73])
