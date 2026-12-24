#!/usr/bin/env python3
"""Assert on the BUILT SITE, not on the build's exit code.

Constitution Principle I: a green build is not evidence of correctness. Hugo answers a
missing resource with a silent fallback, so every defect this repository has actually
shipped was invisible to `hugo`'s exit code. These assertions read `public/` and fail
loudly on output that is wrong despite a successful build.

Companion to check-content.py, which validates inputs. This validates results.

Usage:  python3 scripts/check-output.py [built_dir] [--content content_dir]
Exit:   0 = clean (warnings allowed), 1 = errors found
"""

import json
import os
import re
import sys
import urllib.parse
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote

# Principle IV: the deployed site stays under 40MB. It is ~28MB today.
MAX_PAYLOAD_MB = 40
IMAGE_EXTS = (".jpg", ".jpeg", ".png")
# Hugo names every processed variant with an "_hu_<hash>" infix. Anything without it is
# an original copied verbatim.
DERIVED_MARKER = "_hu_"
NON_ARTWORK = {"about"}

errors = []
warnings = []
notes = []


def artworks_from_content(content_dir):
    """Map slug -> whether front matter promises a dimensions caption."""
    out = {}
    if not os.path.isdir(content_dir):
        return out
    for name in sorted(os.listdir(content_dir)):
        index = os.path.join(content_dir, name, "index.md")
        if not os.path.isfile(index) or name in NON_ARTWORK:
            continue
        fm = open(index, encoding="utf-8").read().split("\n---", 1)[0]
        m = re.search(r"^dimensions:[ \t]*(.*)$", fm, re.MULTILINE)
        out[name] = bool(m and m.group(1).strip())
    return out


JSONLD_RE = re.compile(
    r"""<script\b[^>]*\btype=(?:"application/ld\+json"|'application/ld\+json'|application/ld\+json)[^>]*>(.*?)</script>""",
    re.S | re.I,
)


def check_artwork_structured_data(built, artworks):
    """Every artwork page describes itself as a schema.org VisualArtwork (spec 023).

    Structured data fails silently in the worst way: a broken block is simply ignored by search
    engines, and nothing on the page looks different. So it is parsed here, not grepped for, and
    held to the decisions the template records -- including the facts it must NOT state.
    """
    problems, checked = [], 0
    for slug in sorted(artworks):
        page = os.path.join(built, slug, "index.html")
        if not os.path.isfile(page):
            continue  # check_artwork_pages reports a missing page
        blocks = JSONLD_RE.findall(open(page, encoding="utf-8", errors="replace").read())
        if len(blocks) != 1:
            problems.append(f"{slug}: {len(blocks)} JSON-LD block(s), expected exactly 1")
            continue
        try:
            data = json.loads(blocks[0])
        except ValueError as e:
            problems.append(f"{slug}: JSON-LD does not parse ({e})")
            continue
        checked += 1
        if data.get("@type") != "VisualArtwork":
            problems.append(f"{slug}: @type is {data.get('@type')!r}, not VisualArtwork")
        if not str(data.get("name", "")).strip():
            problems.append(f"{slug}: no name")
        if not str((data.get("creator") or {}).get("name", "")).strip():
            problems.append(f"{slug}: no creator name — params.author.name is the source")
        # CON-DATA-006: front-matter dates are post dates from the WordPress migration, not when
        # the painting was made. Stating one as dateCreated would publish an unknown as a fact.
        if "dateCreated" in data:
            problems.append(f"{slug}: dateCreated is present, but this site does not know it")
        image = str(data.get("image", ""))
        path = urllib.parse.urlparse(image).path.lstrip("/")
        if "_hu_" not in path:
            problems.append(f"{slug}: image {image!r} is not a derived variant")
        elif not os.path.isfile(os.path.join(built, path)):
            problems.append(f"{slug}: image {image!r} is not in the built site")

    if problems:
        for p in problems[:5]:
            errors.append(f"artwork structured data: {p}")
        if len(problems) > 5:
            errors.append(f"artwork structured data: …and {len(problems) - 5} more")
    else:
        notes.append(f"{checked} artwork page(s) carry valid VisualArtwork structured data")


def check_no_masters(built):
    """No full-resolution original may be published (Principle IV).

    Scoped to page-bundle output directories — those containing an index.html — because
    that is where Hugo copies bundle resources. Files under static/ (favicons, the touch
    icon) are legitimately copied verbatim and must not be flagged.
    """
    masters = [
        os.path.relpath(os.path.join(dp, fn), built)
        for dp, _, fns in os.walk(built)
        for fn in fns
        if fn.lower().endswith(IMAGE_EXTS)
        and DERIVED_MARKER not in fn
        and "index.html" in fns
    ]
    if masters:
        total = sum(os.path.getsize(os.path.join(built, m)) for m in masters) / 1048576
        errors.append(
            f"{len(masters)} full-resolution master(s) published ({total:.1f} MB) — "
            f"publishResources should prevent this. First: {masters[0]}"
        )
    else:
        notes.append("no full-resolution masters published")


def check_payload(built):
    total = sum(
        os.path.getsize(os.path.join(dp, fn))
        for dp, _, fns in os.walk(built)
        for fn in fns
    ) / 1048576
    if total > MAX_PAYLOAD_MB:
        errors.append(f"payload {total:.1f} MB exceeds the {MAX_PAYLOAD_MB} MB budget")
    else:
        notes.append(f"payload {total:.1f} MB (budget {MAX_PAYLOAD_MB} MB)")


def check_artwork_pages(built, artworks):
    """Every artwork must render a page, with an image, and with its caption."""
    missing_caption = []
    for slug, promises_dimensions in artworks.items():
        page = os.path.join(built, slug, "index.html")
        if not os.path.isfile(page):
            errors.append(f"artwork '{slug}' has no built page at {slug}/index.html")
            continue
        html = open(page, encoding="utf-8", errors="replace").read()

        if not re.search(r'<img[^>]+(?:data-src|src)=', html):
            errors.append(f"artwork page '{slug}' renders no image")

        has_caption = 'class=dimensions' in html or 'class="dimensions"' in html
        if promises_dimensions and not has_caption:
            errors.append(
                f"artwork page '{slug}' has dimensions in front matter but renders no caption"
            )
        elif not promises_dimensions:
            missing_caption.append(slug)

    if missing_caption:
        # Principle III: artist-authored content warns, never blocks.
        warnings.append(
            f"{len(missing_caption)} artwork(s) render no size caption because front matter "
            f"has no dimensions: {', '.join(sorted(missing_caption))}"
        )
    notes.append(f"{len(artworks)} artwork pages checked")


def image_size(path):
    """Intrinsic pixel size of a JPEG/PNG, using the stdlib only.

    check-output.py must run on a bare CI runner (NFR-004: no new dependency), so this reads
    the header rather than importing Pillow. Returns (width, height) or None.
    """
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
            if len(head) < 24:
                return None
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return (int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big"))
            if head[:2] != b"\xff\xd8":
                return None
            fh.seek(2)
            while True:
                b = fh.read(1)
                while b and b != b"\xff":
                    b = fh.read(1)
                while b == b"\xff":
                    b = fh.read(1)
                if not b:
                    return None
                marker = b[0]
                if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                    continue
                seg = fh.read(2)
                if len(seg) < 2:
                    return None
                length = int.from_bytes(seg, "big")
                # SOF0-SOF15, excluding the non-frame markers DHT/JPG/DAC
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    data = fh.read(5)
                    if len(data) < 5:
                        return None
                    return (int.from_bytes(data[3:5], "big"), int.from_bytes(data[1:3], "big"))
                fh.seek(length - 2, 1)
    except OSError:
        return None


# The CSS width each surface displays an image at. An image narrower than its slot is stretched
# by the browser: 47 paintings shipped that way for months because every gate compared a page
# against its own equally-soft baseline (specs/006-image-resolution).
# Only the grid has a FIXED slot: its figure sets width:100% inside a 600px card, so a
# narrow image really is stretched. The artwork page's figure shrink-wraps (flex column,
# align-items:center), so its image renders at natural width and can never be upscaled --
# measured, after an earlier version of this check wrongly assumed a 1000px slot there.
DISPLAY_SLOTS = (("abp-card__img", 600, "grid card"),)
# Matched by CLASS TOKEN, never by raw text. Until 2026-12-20 this was the literal string
# `class=lazyload`, which only matched while the card image had exactly one class: spec 020 gave
# it a second, Hugo's minifier then kept the quotes (`class="lazyload abp-card__img"`), and the
# gate checked ZERO images for five weeks while printing ok. check_no_upscaling now also fails
# when cards exist but nothing matched, so a future rename is loud, not silent (CON-VER-009).
CLASS_ATTR_RE = re.compile(r"""\bclass=(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)


def class_tokens(tag):
    m = CLASS_ATTR_RE.search(tag)
    if not m:
        return set()
    return set(next(g for g in m.groups() if g is not None).split())


def master_widths(content_dir):
    """Widest master per artwork slug, used to decide what a page could have shown.

    Reads the stored width. Hugo applies AutoOrient before sizing, so for an EXIF-rotated
    master the stored width is not the displayed one -- no master carries a rotation today,
    and the callers below report "cannot determine" rather than guessing if one ever does
    (CON-VER-005: a check that misdiagnoses is worse than no check).
    """
    masters = {}
    for dp, _, fns in os.walk(content_dir):
        for fn in fns:
            if fn.lower().endswith(IMAGE_EXTS):
                size = image_size(os.path.join(dp, fn))
                if size:
                    masters[os.path.basename(dp)] = max(masters.get(os.path.basename(dp), 0), size[0])
    return masters


# The artwork page's column, from .gallery-single-img { width: 100%; max-width: 1000px }.
ARTWORK_COLUMN = 1000


def check_artwork_fills_its_column(built, content_dir="content"):
    """Fail when an artwork page shows a painting smaller than the page affords.

    This is the INVERSE of check_no_upscaling, and deliberately a separate check. The artwork
    figure shrink-wraps (flex column, align-items:center), so its image renders at
    min(natural, 1000) and the browser can never stretch it -- pointing the upscaling check
    here would be the wrong assertion wearing the right name. The failure mode on this page is
    under-filling: `images.Process "fit 1000x1000"` constrains the LONGEST edge, so a portrait
    painting came out 577-792px wide in a 1000px column (24 of 47 images, spec 011).

    Nothing caught that for months. Visual regression compares each page against its own
    equally-under-filled baseline, and the other output assertions check that an image exists,
    not that it is as large as the page affords. The same blindness shipped the grid soft for
    15 months (spec 006), which is why this is a gate and not a note.
    """
    masters = master_widths(content_dir)
    short, too_small, unknown, late, checked, matched = [], [], [], [], 0, 0

    for dp, _, fns in os.walk(built):
        for fn in fns:
            if not fn.endswith(".html"):
                continue
            page = os.path.join(dp, fn)
            html = open(page, encoding="utf-8", errors="replace").read()
            for tag in re.findall(r"<img\b[^>]*>", html):
                if "gallery-single-img" not in class_tokens(tag):
                    continue
                matched += 1
                if not re.search(r'\ssrc=', tag) or not re.search(r'\sfetchpriority=["\']?high\b', tag):
                    late.append(os.path.relpath(page, built))
                m = re.search(r'\s(?:data-)?src=["\']?([^"\'> ]+)', tag)
                if not m:
                    continue
                served = image_size(os.path.join(built, m.group(1).lstrip("/")))
                if not served:
                    continue
                checked += 1
                if served[0] >= ARTWORK_COLUMN:
                    continue
                slug = m.group(1).lstrip("/").split("/")[0]
                master = masters.get(slug, 0)
                where = (
                    f"{os.path.relpath(page, built)} -> {served[0]}px served into a "
                    f"{ARTWORK_COLUMN}px column (master {master}px)"
                )
                if served[0] > master:
                    # The variant is wider than the master we measured, so the measurement is
                    # wrong -- most likely an EXIF-rotated master. Say so; do not pick a side.
                    unknown.append(where)
                elif master < ARTWORK_COLUMN:
                    # Constitution III: only the artist can supply resolution never photographed.
                    too_small.append(where)
                else:
                    short.append(where)

    if late:
        errors.append(
            f"{len(late)} artwork page(s) make the painting wait for a script (spec 028): the image "
            f"needs a plain src and fetchpriority=high: " + ", ".join(late[:3])
        )
    for s in short:
        errors.append(
            f"artwork under-fills its column: {s} — size it by width, not longest edge"
        )
    if too_small:
        warnings.append(
            f"{len(too_small)} artwork(s) below the {ARTWORK_COLUMN}px column because the master "
            f"is smaller, which is the artist's call, not a defect: " + "; ".join(too_small[:3])
        )
    if unknown:
        warnings.append(
            f"{len(unknown)} artwork(s) could not be checked: the served variant is wider than "
            f"the master as measured, so the master's orientation is not what was assumed: "
            + "; ".join(unknown[:3])
        )
    # The grid gate went blind for five weeks when its selector stopped matching (see
    # DISPLAY_SLOTS). Pre-empted here: masters exist, so artwork pages exist, so zero matched
    # images means the `gallery-single-img` selector broke -- not that every page is fine.
    built_artworks = [s for s in masters if os.path.isfile(os.path.join(built, s, "index.html"))]
    if built_artworks and not matched:
        errors.append(
            f"the artwork column check matched no artwork image although {len(built_artworks)} "
            f"artwork page(s) were built -- its selector (class 'gallery-single-img') no longer "
            f"matches the markup. A check that answers with nothing is not a pass."
        )
    notes.append(f"{checked} artwork image(s) checked against the {ARTWORK_COLUMN}px column")


def check_no_upscaling(built, content_dir="content"):
    """Fail when an image is displayed wider than it is served, and the master could have covered it."""
    masters = master_widths(content_dir)

    stretched, too_small, checked, cards, matched = [], [], 0, 0, 0
    for dp, _, fns in os.walk(built):
        for fn in fns:
            if not fn.endswith(".html"):
                continue
            page = os.path.join(dp, fn)
            html = open(page, encoding="utf-8", errors="replace").read()
            # An independent count of cards, so "matched nothing" can be told from "no grid".
            cards += sum(1 for a in re.findall(r"<a\b[^>]*>", html) if "card" in class_tokens(a))
            for tag in re.findall(r"<img\b[^>]*>", html):
                m = re.search(r'\s(?:data-)?src=["\']?([^"\'> ]+)', tag)
                if not m:
                    continue
                classes = class_tokens(tag)
                if "gallery-single-img" in classes:
                    continue  # no fixed slot; see DISPLAY_SLOTS
                slot = next((w for token, w, _ in DISPLAY_SLOTS if token in classes), None)
                if slot is None:
                    continue
                matched += 1
                served = image_size(os.path.join(built, m.group(1).lstrip("/")))
                if not served:
                    continue
                checked += 1
                if served[0] >= slot:
                    continue
                slug = m.group(1).lstrip("/").split("/")[0]
                where = f"{os.path.relpath(page, built)} -> {served[0]}px served into a {slot}px slot"
                # Constitution III: if the master itself is too small, only the artist can fix that.
                (too_small if masters.get(slug, 0) < slot else stretched).append(where)

    for s in stretched:
        errors.append(f"image is upscaled by the browser: {s} — size it by width, not longest edge")
    if too_small:
        warnings.append(
            f"{len(too_small)} image(s) served below their display size because the master is smaller: "
            + "; ".join(too_small[:3])
        )
    if cards and not matched:
        errors.append(
            f"the grid upscaling check matched no card image although {cards} card(s) exist -- "
            f"its selector no longer matches the markup (expected class "
            f"{DISPLAY_SLOTS[0][0]!r}). A check that answers with nothing is not a pass."
        )
    notes.append(f"{checked} displayed images checked against their slot width")


# Per the HTML standard, a <script> runs as code when its type is absent or empty, a JavaScript
# MIME type, or "module". Any other type makes it a DATA BLOCK, which the browser never executes
# and so CSP's script-src never blocks. Listed exactly, rather than "anything with a type
# attribute is fine": `type=text/javascript` is still inline code and must still fail.
JS_SCRIPT_TYPES = {
    "", "module", "text/javascript", "application/javascript", "application/ecmascript",
    "text/ecmascript", "application/x-javascript", "application/x-ecmascript",
    "text/x-javascript", "text/x-ecmascript", "text/jscript", "text/livescript",
    "text/javascript1.0", "text/javascript1.1", "text/javascript1.2", "text/javascript1.3",
    "text/javascript1.4", "text/javascript1.5",
}


def is_executable_script(tag):
    m = re.search(r"""\btype=(?:"([^"]*)"|'([^']*)'|([^\s>]*))""", tag, re.I)
    if not m:
        return True
    value = next(g for g in m.groups() if g is not None)
    return value.split(";")[0].strip().lower() in JS_SCRIPT_TYPES


def check_csp_matches_the_markup(built):
    """A strict script-src and an inline <script> cannot both be right.

    The site declares `script-src 'self'`, which blocks inline execution. When the PWA work
    added an inline service-worker registration, the two met and the worker silently stopped
    registering -- silently, because registration swallows its own errors by design. Nothing
    failed; the feature was simply gone.

    So the two are checked against each other here rather than trusted to stay compatible.
    """
    offenders, pages, policed = [], 0, 0
    for dp, _, fns in os.walk(built):
        for fn in fns:
            if not fn.endswith(".html"):
                continue
            html = open(os.path.join(dp, fn), encoding="utf-8", errors="replace").read()
            if not html.strip():
                continue
            pages += 1
            # Hugo minifies attribute quotes away, so match both spellings.
            strict = ("script-src 'self'" in html) or ("script-src &#39;self&#39;" in html)
            if not strict:
                continue
            policed += 1
            # An inline block is an EXECUTABLE <script> with no src= before the closing bracket.
            # A data block (application/ld+json, spec 023) is never run, so script-src does not
            # govern it; is_executable_script draws that line exactly where HTML does.
            for tag in re.findall(r"<script\b[^>]*>", html):
                if "src=" not in tag and is_executable_script(tag):
                    offenders.append(os.path.relpath(os.path.join(dp, fn), built))
                    break

    if offenders:
        errors.append(
            f"{len(offenders)} page(s) carry an inline <script> while declaring "
            f"script-src 'self' -- the browser will refuse to run it, and a registration that "
            f"catches its own errors fails silently. Move it to assets/js/ and load it with a "
            f"src. First: {offenders[0]}"
        )
    elif policed:
        notes.append(f"{policed} page(s) declare script-src 'self' and carry no inline <script>")


STYLE_SRC_RE = re.compile(r"style-src([^;\"]*)")
INLINE_STYLE_ATTR_RE = re.compile(r"<[a-zA-Z][^>]*\sstyle=")


def check_style_csp_matches_the_markup(built):
    """A strict style-src and an inline style cannot both be right.

    Spec 020 removed 'unsafe-inline' from style-src after moving 368 `style=` attributes into
    custom.css. A browser ignores a blocked inline style silently -- the element just renders
    unstyled -- so a later template edit that adds one back would ship a quietly broken layout
    with every gate green. Checked against the markup here, the same way script-src is above.
    """
    offenders, policed = [], 0
    for dp, _, fns in os.walk(built):
        for fn in fns:
            if not fn.endswith(".html"):
                continue
            html = open(os.path.join(dp, fn), encoding="utf-8", errors="replace").read()
            m = STYLE_SRC_RE.search(html)
            if not m or "unsafe-inline" in m.group(1):
                continue
            policed += 1
            rel = os.path.relpath(os.path.join(dp, fn), built)
            if INLINE_STYLE_ATTR_RE.search(html):
                offenders.append(f"{rel} (style= attribute)")
            elif re.search(r"<style\b", html):
                offenders.append(f"{rel} (<style> block)")

    if offenders:
        errors.append(
            f"{len(offenders)} page(s) carry an inline style while style-src forbids it -- the "
            f"browser drops it silently and the element renders unstyled. Use a class in "
            f"assets/css/custom.css. First: {offenders[0]}"
        )
    elif policed:
        notes.append(f"{policed} page(s) declare a strict style-src and carry no inline style")


class _Tags(HTMLParser):
    """Every start tag on a page, as (name, attributes).

    A real parser rather than a pattern: Hugo's minifier drops attribute quotes when it can and
    keeps them when it cannot, and incident #20 was a pattern that knew only one spelling.
    """

    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {k: v or "" for k, v in attrs}))


def built_pages(built):
    """(path relative to the site root, start tags) for every built HTML page."""
    for dp, _, fns in sorted(os.walk(built)):
        for fn in sorted(fns):
            if fn.endswith(".html"):
                path = os.path.join(dp, fn)
                with open(path, encoding="utf-8", errors="replace") as fh:
                    yield os.path.relpath(path, built), _Tags(fh.read()).tags


def attr_values(tags, element, attr, **where):
    return [a.get(attr, "") for t, a in tags
            if t == element and all(a.get(k.replace("_", "-"), "").lower() == v for k, v in where.items())]


def report(label, problems, ok):
    for p in problems[:5]:
        errors.append(f"{label}: {p}")
    if len(problems) > 5:
        errors.append(f"{label}: …and {len(problems) - 5} more")
    if not problems:
        notes.append(ok)


# The policy every page must declare (specs 010 and 020). Exact values, because both markup
# checks below only look at pages that already declare a strict policy: until spec 026, deleting
# the policy from all 60 pages left them with nothing to check and the build stayed green.
REQUIRED_CSP = {
    "default-src": "'self'",
    "script-src": "'self'",
    "style-src": "'self'",
    "object-src": "'none'",
    "base-uri": "'self'",
}


def check_every_page_is_complete(built):
    """Every page has content, the strict policy, and the head tags search and sharing rely on.

    None of these is visible when it goes missing, so nothing else on this list would notice.
    """
    problems, pages = [], 0
    for rel, tags in built_pages(built):
        pages += 1
        if not tags:
            problems.append(f"{rel} is empty")
            continue
        policies = attr_values(tags, "meta", "content", http_equiv="content-security-policy")
        if len(policies) != 1:
            problems.append(f"{rel} declares {len(policies)} Content-Security-Policy tags, expected 1")
        else:
            declared = dict((d.split(None, 1) + [""])[:2] for d in policies[0].split(";") if d.strip())
            for name, want in REQUIRED_CSP.items():
                got = declared.get(name)
                if got is None or got.strip() != want:
                    problems.append(f"{rel} declares {name} {got!r}, expected {want}")
        if not any(attr_values(tags, "link", "href", rel="canonical")):
            problems.append(f"{rel} has no canonical link")
        if not any(v.strip() for v in attr_values(tags, "meta", "content", name="description")):
            problems.append(f"{rel} has no description")
    report("page", problems, f"{pages} page(s) carry the strict policy, a canonical link and a description")


PAINTING_CLASSES = {"abp-card__img", "gallery-single-img"}


def check_paintings_are_named(built):
    """Every painting has a non-empty alt.

    axe-core passes `alt=""` because that marks an image decorative, which is right in general and
    wrong where the image is the page (CON-VER-013). The browser suite asserts this on three
    pages; this covers all of them.
    """
    problems, paintings = [], 0
    for rel, tags in built_pages(built):
        for t, a in tags:
            if t == "img" and PAINTING_CLASSES & set(a.get("class", "").split()):
                paintings += 1
                if not a.get("alt", "").strip():
                    problems.append(f"{rel} shows a painting with no alt text")
    report("painting", problems, f"{paintings} painting(s) have alt text")


def check_shared_image(built, artworks):
    """The home page and every artwork page name a published image for link previews, shown large."""
    problems = []
    for slug in ["", *sorted(artworks)]:
        rel = os.path.join(slug, "index.html")
        path = os.path.join(built, rel)
        if not os.path.isfile(path):
            continue  # reported by check_artwork_pages / check_expected_files
        with open(path, encoding="utf-8", errors="replace") as fh:
            tags = _Tags(fh.read()).tags
        images = attr_values(tags, "meta", "content", property="og:image")
        if attr_values(tags, "meta", "content", name="twitter:card") != ["summary_large_image"]:
            problems.append(f"{rel} does not ask for a large link preview (twitter:card)")
        if len(images) != 1:
            problems.append(f"{rel} names {len(images)} og:image, expected 1")
        elif not os.path.isfile(os.path.join(built, unquote(urlparse(images[0]).path).lstrip("/"))):
            problems.append(f"{rel} names {images[0]}, which is not in the built site")
    report("link preview", problems, f"{len(artworks) + 1} link preview image(s) resolve")


def check_findable(built, artworks):
    """Search engines can find every painting, at the address the site is served from."""
    problems = []
    sitemap = os.path.join(built, "sitemap.xml")
    listed = set()
    if os.path.isfile(sitemap):  # its absence is reported by check_expected_files
        with open(sitemap, encoding="utf-8") as fh:
            listed = {urlparse(u).path for u in re.findall(r"<loc>([^<]+)</loc>", fh.read())}
        for path in ["/", *(f"/{slug}/" for slug in sorted(artworks))]:
            if path not in listed:
                problems.append(f"sitemap.xml does not list {path}")
        for path in sorted(listed):
            if not os.path.isfile(os.path.join(built, path.lstrip("/"), "index.html")):
                problems.append(f"sitemap.xml lists {path}, which is not in the built site")

    home_host = None
    for rel, tags in built_pages(built):
        if rel == "index.html":
            home_host = urlparse(next(iter(attr_values(tags, "link", "href", rel="canonical")), "")).netloc
        robots = " ".join(attr_values(tags, "meta", "content", name="robots")).lower()
        path = "/" + rel[: -len("index.html")] if rel.endswith("index.html") else "/" + rel
        # A private page is left out of the sitemap by the theme, so noindex AND listed is a
        # contradiction rather than a choice.
        if "noindex" in robots and path in listed:
            problems.append(f"{rel} asks not to be indexed while sitemap.xml lists it")

    robots_txt = os.path.join(built, "robots.txt")
    if os.path.isfile(robots_txt):  # its absence is reported by check_expected_files
        with open(robots_txt, encoding="utf-8") as fh:
            lines = [line.strip() for line in fh]
        if f"Sitemap: https://{home_host}/sitemap.xml" not in lines:
            problems.append("robots.txt does not say where the sitemap is")
        if "Disallow: /" in lines:
            problems.append("robots.txt asks search engines to stay away from the whole site")

    # GitHub Pages drops the custom domain when a deploy arrives without this file.
    cname = os.path.join(built, "CNAME")
    if not os.path.isfile(cname):
        problems.append("CNAME is missing, so the site would lose its domain")
    else:
        with open(cname, encoding="utf-8") as fh:
            domain = fh.read().strip()
        if domain != home_host:
            problems.append(f"CNAME says {domain!r} but the home page's canonical host is {home_host!r}")
    report("findability", problems, f"{len(listed)} sitemap entries resolve; CNAME matches the canonical host")


def check_expected_files(built):
    for rel in ("index.html", "about/index.html", "request/index.html", "sitemap.xml", "robots.txt", "favicon.ico"):
        if not os.path.exists(os.path.join(built, rel)):
            errors.append(f"expected output missing: {rel}")


# FLEET.md PWA standard (2026-11-07). A cache name someone must remember to bump is never
# bumped: `activate` then deletes nothing and every old bundle stays on visitors' phones
# (folio until #70; this site shipped "artbypriti-v1"). The build stamps the name from the
# commit or the build time (layouts/partials/head-custom.html), so a built worker must carry
# that stamp: 7-40 hex digits (a commit) or 14 digits (a UTC build timestamp).
WORKER_CACHE = re.compile(r"""\bCACHE\s*=\s*["']([^"']+)["']""")
WORKER_STAMP = re.compile(r"-(?:[0-9a-f]{7,40}|[0-9]{14})$")


def check_worker_is_stamped(path):
    if not os.path.exists(path):
        return  # reported by the caller
    with open(path, encoding="utf-8") as fh:
        m = WORKER_CACHE.search(fh.read())
    if not m:
        errors.append("sw.js names no cache (no `CACHE = \"...\"`), so its activate step "
                      "cannot tell an old cache from the current one")
    elif not WORKER_STAMP.search(m.group(1)):
        errors.append(f"sw.js cache name {m.group(1)!r} is not stamped by the build; a hand-"
                      f"bumped or unrendered name leaves old caches on every visitor's phone")


def check_installable(built):
    """The site is installable and its icons are what they claim to be (spec 009).

    The manifest, the worker and both icons must exist in the built output, every
    icon the manifest names must be present, and a PNG icon must really be a PNG:
    the repo's apple-touch-icon.png and favicon.png are JPEG data with a .png
    name, which browsers sniff past but a manifest declaring image/png does not.
    """
    import json

    manifest_rel = "manifest.webmanifest"
    manifest_path = os.path.join(built, manifest_rel)
    if not os.path.exists(manifest_path):
        errors.append(f"expected output missing: {manifest_rel}")
        return
    if not os.path.exists(os.path.join(built, "sw.js")):
        errors.append("expected output missing: sw.js")

    check_worker_is_stamped(os.path.join(built, "sw.js"))

    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    icons = manifest.get("icons", [])

    def purposes(icon):
        return set((icon.get("purpose") or "any").split())

    # A maskable-only icon is cropped into the launcher shape and is never used as the plain
    # icon, so it cannot stand in for the 192/512 a browser needs to offer installation.
    plain = {icon.get("sizes") for icon in icons if "any" in purposes(icon)}
    for required in ("192x192", "512x512"):
        if required not in plain:
            errors.append(f"manifest declares no {required} icon; a phone will not install it")
    if not any("maskable" in purposes(i) and i.get("sizes") == "512x512" for i in icons):
        errors.append("manifest declares no maskable 512x512 icon; Android will crop the "
                      "square icon into its launcher shape (FLEET.md, PWA standard)")
    for icon in icons:
        rel = icon["src"].lstrip("/")
        path = os.path.join(built, rel)
        if not os.path.exists(path):
            errors.append(f"manifest names {icon['src']}, which is not in the built site")
            continue
        if icon.get("type") == "image/png":
            with open(path, "rb") as fh:
                if fh.read(8) != b"\x89PNG\r\n\x1a\n":
                    errors.append(f"{icon['src']} is declared image/png but is not a PNG")
                    continue
            # The bytes must be the size the manifest claims: a phone picks icons by the
            # declared size and scales whatever it gets.
            actual = image_size(path)
            declared = icon.get("sizes", "")
            if actual and declared and "x".join(map(str, actual)) != declared:
                errors.append(f"{icon['src']} is {actual[0]}x{actual[1]} but the manifest "
                              f"declares {declared}")

    index = os.path.join(built, "index.html")
    if os.path.exists(index):
        with open(index, encoding="utf-8") as fh:
            html = fh.read()
        if "rel=manifest" not in html.replace('rel="manifest"', "rel=manifest"):
            errors.append("index.html does not link the manifest")
        # Follow the registration rather than grepping for a word. This assertion first
        # looked for "serviceWorker" in the HTML, which held only while the registration was
        # inline; moving it to an external file for the CSP (spec 010) would have failed it
        # even though the worker registers correctly. Checking the chain -- tag, script,
        # worker file -- is both accurate and stronger than the string it replaces.
        m = re.search(r'<script[^>]*\bsrc=["\']?([^"\'> ]+)[^>]*\bdata-sw-url=["\']?([^"\'> ]+)', html)
        if m:
            script_rel, sw_rel = m.group(1).lstrip("/"), m.group(2).lstrip("/")
            script_path = os.path.join(built, script_rel)
            if not os.path.exists(script_path):
                errors.append(f"index.html loads {m.group(1)} to register the worker, but it is not in the build")
            elif "serviceWorker.register" not in open(script_path, encoding="utf-8", errors="replace").read():
                errors.append(f"{m.group(1)} is wired up as the registration but never calls serviceWorker.register")
            if not os.path.exists(os.path.join(built, sw_rel)):
                errors.append(f"the registration points at {m.group(2)}, which is not in the built site")
        elif "serviceWorker" not in html:
            errors.append("index.html does not register the service worker")


def check_internal_links(built):
    """Every internal href/src must resolve to something in the built site."""
    checked = 0
    broken = {}
    for dp, _, fns in os.walk(built):
        for fn in fns:
            if not fn.endswith(".html"):
                continue
            page = os.path.join(dp, fn)
            html = open(page, encoding="utf-8", errors="replace").read()
            urls = re.findall(r'(?:href|src|data-src)=["\']?([^"\'> ]+)', html)
            # Every candidate in a srcset, not only the fallback: a phone picks one of these, so a
            # missing 900px variant is a blank painting on some screens and fine on this one.
            for candidates in re.findall(r'srcset=(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', html):
                urls += [c.split()[0] for c in "".join(candidates).split(",") if c.strip()]
            for url in urls:
                if url.startswith(("http://", "https://", "mailto:", "#", "data:", "//")):
                    continue
                checked += 1
                target = os.path.join(built, unquote(urlparse(url).path).lstrip("/"))
                if not (os.path.exists(target) or os.path.exists(os.path.join(target, "index.html"))):
                    broken.setdefault(url, os.path.relpath(page, built))
    for url, src in list(broken.items())[:10]:
        errors.append(f"broken internal link: {src} -> {url}")
    if len(broken) > 10:
        errors.append(f"...and {len(broken) - 10} more broken link(s)")
    notes.append(f"{checked} internal references resolved")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    built = args[0] if args else "public"
    content = "content"
    if "--content" in sys.argv:
        content = sys.argv[sys.argv.index("--content") + 1]

    if not os.path.isdir(built):
        print(f"error: no built site at {built!r} — run a build first", file=sys.stderr)
        return 1

    artworks = artworks_from_content(content)
    if not artworks:
        print(f"error: no artwork bundles found under {content!r}", file=sys.stderr)
        return 1

    check_no_masters(built)
    check_payload(built)
    check_artwork_pages(built, artworks)
    check_artwork_structured_data(built, artworks)
    check_no_upscaling(built, content)
    check_artwork_fills_its_column(built, content)
    check_csp_matches_the_markup(built)
    check_style_csp_matches_the_markup(built)
    check_every_page_is_complete(built)
    check_paintings_are_named(built)
    check_shared_image(built, artworks)
    check_findable(built, artworks)
    check_expected_files(built)
    check_installable(built)
    check_internal_links(built)

    for n in notes:
        print(f"ok:      {n}")
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"ERROR:   {e}")

    print(f"\nchecked built site {built!r}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
