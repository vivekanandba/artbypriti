"""Unit tests for scripts/check-live.py — the deployed HTTP contract.

Every test mocks the network. A health check that hits the real site from a unit suite
would be slow, flaky, and would fail for reasons that have nothing to do with the code.
"""

import sys
import urllib.error
from pathlib import Path

import pytest
from conftest import load


@pytest.fixture
def cl():
    return load("check-live")


class FakeResponse:
    def __init__(self, status, body=b""):
        self.status, self._body = status, body
    def read(self):
        return self._body
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


# A healthy page now carries a CSP too (CON-SEC-004), so the default body includes one.
# Tests that care about its absence override `body` explicitly.
CSP = "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'"


def home(policy=CSP, extra="<img src=/x_hu_1.jpg>"):
    return f'<meta http-equiv=Content-Security-Policy content="{policy}">{extra}'.encode()


HEALTHY_BODY = home()


def routes(mapping, default=200, body=HEALTHY_BODY):
    """Build a urlopen stand-in that answers from a {url-substring: status} map."""
    def fake(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        for key, status in mapping.items():
            if key in url:
                if status >= 400:
                    raise urllib.error.HTTPError(url, status, "err", {}, None)
                return FakeResponse(status, body)
        if default >= 400:
            raise urllib.error.HTTPError(url, default, "err", {}, None)
        return FakeResponse(default, body)
    return fake


class TestFetch:
    def test_returns_status_and_body(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen", routes({}, 200, b"hello"))
        assert cl.fetch("https://x/") == (200, b"hello")

    def test_http_error_is_returned_as_its_code_not_raised(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen", routes({}, 404))
        assert cl.fetch("https://x/")[0] == 404

    def test_network_failure_retries_then_reports_none(self, cl, monkeypatch):
        calls = []
        def boom(req, timeout=None):
            calls.append(1); raise OSError("no route to host")
        monkeypatch.setattr(cl.urllib.request, "urlopen", boom)
        monkeypatch.setattr(cl.time, "sleep", lambda s: None)   # don't actually wait
        status, _ = cl.fetch("https://x/", tries=3)
        assert status is None
        assert len(calls) == 3, "must retry before crying wolf (NFR-002)"

    @pytest.mark.parametrize("url", [
        "file:///etc/passwd",
        "ftp://example.com/x",
        "gopher://example.com/",
        "data:text/plain,hello",
    ])
    def test_non_http_schemes_are_refused_without_fetching(self, cl, monkeypatch, url):
        """This takes a URL from argv and urlopen will happily serve file:// -- so a tool
        whose job is "fetch this and show me" would read local files on request
        (bandit B310, CWE-22, spec 014 FR-008).

        The assertion is that urlopen was NEVER CALLED, recorded in a list. An earlier
        version of this test raised from a sentinel urlopen instead -- which could not
        fail, because fetch() catches broad Exception for network errors and the sentinel's
        own message contained the word the assertion grepped for. Mutating the guard to
        `if False:` is what exposed it (CON-PROC-005).
        """
        opened = []
        monkeypatch.setattr(
            cl.urllib.request, "urlopen", lambda req, timeout=None: opened.append(req)
        )
        monkeypatch.setattr(cl.time, "sleep", lambda s: None)
        status, body = cl.fetch(url)
        assert opened == [], f"fetch() opened {url} rather than declining it"
        assert status is None
        assert b"non-HTTP" in body

    def test_http_and_https_are_still_allowed(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen", routes({}, 200, b"ok"))
        assert cl.fetch("http://x/")[0] == 200
        assert cl.fetch("https://x/")[0] == 200


class TestMain:
    def _run(self, cl, base="https://example.test"):
        argv = sys.argv
        sys.argv = ["check-live.py", base]
        try:
            return cl.main()
        finally:
            sys.argv = argv

    def test_healthy_site_returns_zero(self, cl, monkeypatch, capsys):
        monkeypatch.setattr(cl.urllib.request, "urlopen",
                            routes({cl.MUST_404: 404}, 200))
        assert self._run(cl) == 0
        out = capsys.readouterr().out
        assert "key pages return 200" in out
        assert "masters are not published" in out

    def test_a_dead_page_fails(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen",
                            routes({"/about/": 500, cl.MUST_404: 404}, 200))
        assert self._run(cl) == 1
        assert any("/about/" in e for e in cl.errors)

    def test_a_reachable_master_fails(self, cl, monkeypatch):
        """If publishResources regresses, an 8MB original becomes downloadable again."""
        monkeypatch.setattr(cl.urllib.request, "urlopen", routes({}, 200))
        assert self._run(cl) == 1
        assert any("master is being published" in e for e in cl.errors)

    def test_a_broken_archive_reference_fails(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen",
                            routes({"github.com": 404, cl.MUST_404: 404}, 200))
        assert self._run(cl) == 1
        assert any("archive" in e for e in cl.errors)

    def test_home_without_processed_variants_warns(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen",
                            routes({cl.MUST_404: 404}, 200, body=home(extra="no images")))
        assert self._run(cl) == 0
        assert any("no processed image variants" in w for w in cl.warnings)


class TestCspContract:
    """CON-SEC-004: the policy must be asserted against the RUNNING site, not a template."""

    def _run(self, cl, base="https://example.test"):
        import sys
        argv = sys.argv
        sys.argv = ["check-live.py", base]
        try:
            return cl.main()
        finally:
            sys.argv = argv

    def test_missing_csp_on_the_live_site_fails(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen",
                            routes({cl.MUST_404: 404}, 200, body=b"<html>no policy _hu_</html>"))
        assert self._run(cl) == 1
        assert any("no Content-Security-Policy" in e for e in cl.errors)

    def _live(self, cl, monkeypatch, policy):
        monkeypatch.setattr(cl.urllib.request, "urlopen",
                            routes({cl.MUST_404: 404}, 200, body=home(policy)))
        return self._run(cl)

    def test_the_shipped_policy_passes(self, cl, monkeypatch):
        assert self._live(cl, monkeypatch, CSP) == 0
        assert any("strict policy" in n for n in cl.notes)

    def test_an_escaped_policy_is_read(self, cl, monkeypatch):
        assert self._live(cl, monkeypatch, CSP.replace("'", "&#39;")) == 0

    @pytest.mark.parametrize("strict,loose", [
        ("script-src 'self'", "script-src *"),
        # Contains the strict value, so a substring check passes it.
        ("script-src 'self'", "script-src 'self' 'unsafe-inline'"),
        ("style-src 'self'", "style-src 'self' 'unsafe-inline'"),
        ("style-src 'self'; ", ""),
        ("object-src 'none'; ", ""),
    ])
    def test_a_loosened_policy_fails(self, cl, monkeypatch, strict, loose):
        """These were warnings, and a warning on a schedule is read by nobody."""
        assert strict in CSP
        assert self._live(cl, monkeypatch, CSP.replace(strict, loose)) == 1
        assert any(strict.split()[0] in e for e in cl.errors)

    def test_it_expects_what_the_build_gate_expects(self, cl):
        assert cl.REQUIRED_CSP == load("check-output").REQUIRED_CSP


# The real file: its comments also mention an old cache name, which a loose pattern read as live.
WORKER = (Path(__file__).resolve().parents[2] / "assets" / "sw.js").read_text(encoding="utf-8")


class TestAfterADeploy:
    """The deploy job runs this with --build: accepted by the host is not served to visitors."""

    BASE = "https://example.test"

    def _site(self, cl, monkeypatch, rounds):
        """Serve sw.js naming each build in turn (the last one for good); record the pauses."""
        monkeypatch.setattr(cl, "PAGES", ["/"])
        clock, sleeps, builds = [0], [], list(rounds)

        def fake(req, timeout=None):
            if req.full_url.endswith("/sw.js"):
                build = builds.pop(0) if len(builds) > 1 else builds[0]
                return FakeResponse(200, WORKER.replace("{{ .id }}", build).encode())
            return routes({cl.MUST_404: 404}, 200)(req)

        def sleep(seconds):
            sleeps.append(seconds)
            clock[0] += seconds

        monkeypatch.setattr(cl.urllib.request, "urlopen", fake)
        monkeypatch.setattr(cl.time, "sleep", sleep)
        monkeypatch.setattr(cl.time, "monotonic", lambda: clock[0])
        return sleeps

    def test_the_expected_build_passes_at_once(self, cl, monkeypatch):
        sleeps = self._site(cl, monkeypatch, ["new"])
        assert cl.main([self.BASE, "--build", "new", "--wait", "60"]) == 0
        assert sleeps == []

    def test_it_waits_for_the_new_build(self, cl, monkeypatch):
        sleeps = self._site(cl, monkeypatch, ["old", "old", "new"])
        assert cl.main([self.BASE, "--build", "new", "--wait", "60"]) == 0
        assert len(sleeps) == 2
        assert cl.errors == [], "errors from an earlier round must not survive"

    def test_a_build_that_never_arrives_fails_and_names_both(self, cl, monkeypatch):
        self._site(cl, monkeypatch, ["old"])
        assert cl.main([self.BASE, "--build", "new", "--wait", "60"]) == 1
        assert "is build old" in cl.errors[0] and "expected new" in cl.errors[0]

    def test_a_worker_without_a_stamp_fails(self, cl, monkeypatch):
        monkeypatch.setattr(cl.urllib.request, "urlopen", routes({cl.MUST_404: 404}, 200))
        assert cl.main([self.BASE, "--build", "new"]) == 1
        assert "is build None" in cl.errors[0]

    def test_an_unanswered_master_is_not_called_absent(self, cl, monkeypatch):
        """CON-VER-005: a 503 says nothing about whether the file is published."""
        monkeypatch.setattr(cl.urllib.request, "urlopen", routes({cl.MUST_404: 503}, 200))
        assert cl.main([self.BASE]) == 1
        assert any("could not tell" in e for e in cl.errors)
