#!/usr/bin/env python3
"""Watch the live site when nobody is changing it.

Every other gate here is triggered by a commit. Nothing notices decay: a certificate
expiring, DNS moving, an external link rotting, a deploy that quietly stopped happening.
This runs on a schedule and checks the deployed site rather than the repository.

It also runs at the end of every deploy, with --build naming what was just published: a green
"deploy" step means the host accepted the files, not that visitors are being served them.

Usage:  python3 scripts/check-live.py [base_url] [--build ID] [--wait SECONDS]
Exit:   0 = healthy (warnings allowed), 1 = something is wrong
"""
import argparse
import html
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE = "https://artbypriti.com"
PAGES = ["/", "/about/", "/request/", "/olive/", "/categories/acrylic-on-canvas/", "/robots.txt", "/sitemap.xml"]
ARCHIVE = "https://github.com/vivekanandba/artbypriti/tree/legacy-archive/legacy"
# The masters were removed from the payload; if one is reachable again, publishResources regressed.
MUST_404 = "/olive/Olive.jpg"

# The same values check-output.py holds the build to (test_check_live.py asserts they agree).
REQUIRED_CSP = {
    "default-src": "'self'",
    "script-src": "'self'",
    "style-src": "'self'",
    "object-src": "'none'",
    "base-uri": "'self'",
}

errors, warnings, notes = [], [], []


def fetch(url, tries=3):
    """Retry before reporting: one flaky response must not cry wolf (NFR-002).

    The scheme is checked rather than trusted. This takes a URL from argv, and urlopen is
    happy to serve `file:///etc/passwd` -- so a tool whose whole job is "fetch this and tell
    me what came back" would read local files on request (bandit B310, CWE-22). Low stakes
    for a developer healthcheck, but the check is three lines and the alternative is
    suppressing the finding, which records nothing.
    """
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        return None, b"refusing a non-HTTP(S) URL"
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "artbypriti-healthcheck"})
            # B310 is suppressed on the next line only: the scheme is validated in the
            # guard above, and bandit blacklists the CALL, so it cannot see a runtime
            # check. Narrow and deliberate -- the finding was suppressed only after the
            # hole it named was actually closed.
            with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""
        except Exception as e:  # network-level failure
            last = e
            time.sleep(2 * (attempt + 1))
    return None, str(last).encode()


def check_policy(body):
    """Hold the running site to the policy, value by value (CON-SEC-004, spec 020).

    A substring is not enough: "script-src 'self' 'unsafe-inline'" contains "script-src 'self'".
    GitHub Pages cannot send real headers, so what is assertable is the meta tag -- and the gap
    is recorded in docs/security.md rather than left implicit.
    """
    text = html.unescape(body.decode("utf-8", "replace"))
    m = re.search(r'Content-Security-Policy["\']?\s+content="([^"]*)"', text)
    if not m:
        errors.append("the live home page sends no Content-Security-Policy")
        return
    declared = {d.split()[0]: " ".join(d.split()[1:]) for d in m.group(1).split(";") if d.strip()}
    loose = [f"{name} is {declared.get(name)!r}, expected {want}"
             for name, want in REQUIRED_CSP.items() if declared.get(name) != want]
    if loose:
        errors.append("the live CSP is not the one we ship: " + "; ".join(loose))
    else:
        notes.append("live CSP is the strict policy")


def check_site(base, build=None):
    if build:
        # The worker's cache is named after the build (assets/sw.js), so it says which one is live.
        code, body = fetch(f"{base}/sw.js")
        m = re.search(rb'const CACHE = "artbypriti-([^"]+)"', body or b"")
        live = m.group(1).decode() if m else None
        if live != build:
            errors.append(f"the live site is build {live} (sw.js returned {code}), expected {build}")
        else:
            notes.append(f"the live site is build {build}")

    codes = {path: fetch(base + path)[0] for path in PAGES}
    dead = [f"{base}{path} returned {code}" for path, code in codes.items() if code != 200]
    errors.extend(dead)
    if not dead:
        notes.append(f"{len(PAGES)} key pages return 200")

    code, _ = fetch(base + MUST_404)
    if code == 200:
        errors.append(
            f"{base}{MUST_404} is reachable — a full-resolution master is being published again"
        )
    elif code != 404:
        # A timeout or a 503 is not evidence that the master is absent (CON-VER-005).
        errors.append(f"could not tell whether {base}{MUST_404} is published (returned {code})")
    else:
        notes.append("full-resolution masters are not published")

    code, _ = fetch(ARCHIVE)
    if code != 200:
        errors.append(f"the legacy archive reference no longer resolves ({code}) — {ARCHIVE}")
    else:
        notes.append("legacy archive still resolves")

    code, body = fetch(base + "/")
    if code == 200:
        check_policy(body)
        if b"_hu_" not in body:
            warnings.append("home page served no processed image variants — check the gallery rendered")


def main(argv=None):
    # Read argv here, not at import. Parsing it at module level meant importing this file
    # from a test runner picked up the runner's own arguments as the site URL, every request
    # then failed URL construction, and the retry backoff slept for real -- minutes per test.
    ap = argparse.ArgumentParser(description="Check the deployed site.")
    ap.add_argument("base", nargs="?", default=DEFAULT_BASE)
    ap.add_argument("--build", help="the build that must be live: the commit in CI")
    ap.add_argument("--wait", type=int, default=0,
                    help="keep retrying for this many seconds while a new version takes over")
    args = ap.parse_args(argv)
    base = args.base.rstrip("/")

    # During a switchover the host answers with a mix of old and new, and with the odd error.
    # Only the final round is reported, so a site that settles is not called broken.
    deadline = time.monotonic() + args.wait
    while True:
        for found in (errors, warnings, notes):
            found.clear()
        check_site(base, args.build)
        if not errors or time.monotonic() >= deadline:
            break
        print(f"waiting: {errors[0]}", flush=True)
        time.sleep(15)

    for n in notes:
        print(f"ok:      {n}")
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"ERROR:   {e}")
    print(f"\nlive check of {base}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
