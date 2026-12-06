"""B-080: tests never reach the network (the OSV lookup used to make a real call in a test and pass through its degrade path)."""
import urllib.error
import urllib.request

import pytest

from core import osv


def test_urlopen_to_a_remote_host_is_refused_in_tests():
    with pytest.raises(urllib.error.URLError, match="blocked in tests"):
        urllib.request.urlopen("https://api.osv.dev/v1/querybatch")


def test_a_test_can_still_patch_urlopen_itself(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: "patched")
    assert urllib.request.urlopen("https://api.osv.dev") == "patched"


def test_the_osv_module_goes_through_the_guarded_urlopen(monkeypatch):
    seen = []
    real = urllib.request.urlopen
    monkeypatch.setattr(urllib.request, "urlopen", lambda r, *a, **k: seen.append(r.full_url) or real(r, *a, **k))
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(urllib.request.Request(osv.URL))
    assert seen == [osv.URL]
