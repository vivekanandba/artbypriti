"""Unit tests for the spec 026 checks in check-output.py.

Every case here is a defect that was planted in the real build on 2026-12-24 while the gate
stayed green: the checks that should have noticed only looked at pages that were already right.
"""

import pytest
from conftest import load

HOST = "https://artbypriti.com"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
       "object-src 'none'; base-uri 'self'; form-action 'none'")
ARTWORKS = {"olive": True}


@pytest.fixture
def co():
    return load("check-output")


def page(path="/", *, csp=CSP, canonical=True, description="A painting", robots="index, follow",
         og="/olive/p_hu_1.jpg", card="summary_large_image", body=""):
    head = "<!doctype html><html><head>"
    if csp is not None:
        head += f'<meta http-equiv=Content-Security-Policy content="{csp}">'
    if canonical:
        head += f"<link rel=canonical href={HOST}{path}>"
    if description is not None:
        head += f'<meta name=description content="{description}">'
    head += f'<meta name=robots content="{robots}">'
    if og:
        head += f'<meta property="og:image" content="{HOST}{og}">'
    if card:
        head += f"<meta name=twitter:card content={card}>"
    return head + f"</head><body>{body}</body></html>"


class _Built:
    def __init__(self, root):
        self.root = root
        self.write("index.html", page())
        self.write("olive/index.html", page("/olive/"))
        self.write("olive/p_hu_1.jpg", "x")
        self.write("CNAME", "artbypriti.com\n")
        self.write("robots.txt", f"User-agent: *\nDisallow:\n\nSitemap: {HOST}/sitemap.xml\n")
        self.sitemap("/", "/olive/")

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def sitemap(self, *paths):
        self.write("sitemap.xml", "<urlset>" + "".join(
            f"<url><loc>{HOST}{p}</loc></url>" for p in paths) + "</urlset>")


@pytest.fixture
def built(tmp_path):
    return _Built(tmp_path / "public")


class TestEveryPageIsComplete:
    def test_a_complete_site_passes_and_is_counted(self, co, built):
        co.check_every_page_is_complete(str(built.root))
        assert co.errors == []
        assert any(n.startswith("2 page(s)") for n in co.notes)

    def test_no_policy_at_all_is_an_error(self, co, built):
        built.write("index.html", page(csp=None))
        co.check_every_page_is_complete(str(built.root))
        assert any("declares 0 Content-Security-Policy" in e for e in co.errors)

    @pytest.mark.parametrize("strict,loose", [
        ("script-src 'self'", "script-src 'self' 'unsafe-inline'"),
        ("style-src 'self'", "style-src 'self' 'unsafe-inline'"),
        ("script-src 'self'", "script-src 'self' https://cdn.example"),
        ("object-src 'none'", "object-src 'self'"),
        ("default-src 'self'", "default-src *"),
    ])
    def test_a_loosened_directive_is_an_error(self, co, built, strict, loose):
        built.write("index.html", page(csp=CSP.replace(strict, loose)))
        co.check_every_page_is_complete(str(built.root))
        assert len(co.errors) == 1 and strict.split()[0] in co.errors[0]

    def test_a_dropped_directive_is_an_error(self, co, built):
        built.write("index.html", page(csp=CSP.replace("base-uri 'self'; ", "")))
        co.check_every_page_is_complete(str(built.root))
        assert any("base-uri None" in e for e in co.errors)

    def test_an_empty_page_is_an_error(self, co, built):
        built.write("categories/index.html", "\n")
        co.check_every_page_is_complete(str(built.root))
        assert any("categories/index.html is empty" in e for e in co.errors)

    def test_no_canonical_is_an_error(self, co, built):
        built.write("olive/index.html", page(canonical=False))
        co.check_every_page_is_complete(str(built.root))
        assert any("no canonical" in e for e in co.errors)

    @pytest.mark.parametrize("description", [None, "", "  "])
    def test_no_description_is_an_error(self, co, built, description):
        built.write("olive/index.html", page("/olive/", description=description))
        co.check_every_page_is_complete(str(built.root))
        assert any("no description" in e for e in co.errors)

    def test_many_problems_are_summarised(self, co, built):
        for i in range(9):
            built.write(f"p{i}/index.html", "")
        co.check_every_page_is_complete(str(built.root))
        assert len(co.errors) == 6 and "4 more" in co.errors[-1]


class TestPaintingsAreNamed:
    @pytest.mark.parametrize("cls", ["lazyload abp-card__img", "gallery-single-img"])
    @pytest.mark.parametrize("alt", ["", 'alt=""', 'alt="  "'])
    def test_a_painting_without_alt_is_an_error(self, co, built, cls, alt):
        built.write("index.html", page(body=f'<img class="{cls}" {alt}>'))
        co.check_paintings_are_named(str(built.root))
        assert any("no alt text" in e for e in co.errors)

    def test_named_paintings_and_other_images_pass(self, co, built):
        built.write("index.html", page(body='<img class="abp-card__img" alt=Olive><img class=icon alt="">'))
        co.check_paintings_are_named(str(built.root))
        assert co.errors == []


class TestSharedImage:
    def test_published_images_pass(self, co, built):
        co.check_shared_image(str(built.root), ARTWORKS)
        assert co.errors == []

    def test_a_missing_tag_is_an_error(self, co, built):
        built.write("olive/index.html", page("/olive/", og=None))
        co.check_shared_image(str(built.root), ARTWORKS)
        assert any("names 0 og:image" in e for e in co.errors)

    def test_a_tag_naming_an_unpublished_file_is_an_error(self, co, built):
        built.write("index.html", page(og="/gone.jpg"))
        co.check_shared_image(str(built.root), ARTWORKS)
        assert any("not in the built site" in e for e in co.errors)

    @pytest.mark.parametrize("card", [None, "summary"])
    def test_a_small_or_missing_card_is_an_error(self, co, built, card):
        built.write("olive/index.html", page("/olive/", card=card))
        co.check_shared_image(str(built.root), ARTWORKS)
        assert any("large link preview" in e for e in co.errors)

    def test_an_unbuilt_page_is_left_to_the_check_that_reports_it(self, co, built):
        co.check_shared_image(str(built.root), {"ghost": True})
        assert co.errors == []


class TestFindable:
    def test_a_correct_site_passes(self, co, built):
        co.check_findable(str(built.root), ARTWORKS)
        assert co.errors == []

    def test_an_unlisted_artwork_is_an_error(self, co, built):
        built.sitemap("/")
        co.check_findable(str(built.root), ARTWORKS)
        assert any("does not list /olive/" in e for e in co.errors)

    def test_a_listed_page_that_was_not_built_is_an_error(self, co, built):
        built.sitemap("/", "/olive/", "/categories/")
        co.check_findable(str(built.root), ARTWORKS)
        assert any("lists /categories/" in e for e in co.errors)

    def test_noindex_on_a_listed_page_is_an_error(self, co, built):
        built.write("olive/index.html", page("/olive/", robots="noindex, nofollow"))
        co.check_findable(str(built.root), ARTWORKS)
        assert any("asks not to be indexed" in e for e in co.errors)

    def test_noindex_on_a_private_page_passes(self, co, built):
        """About is `private` in its front matter, so the theme leaves it out of the sitemap."""
        built.write("about/index.html", page("/about/", robots="noindex, nofollow"))
        co.check_findable(str(built.root), ARTWORKS)
        assert co.errors == []

    @pytest.mark.parametrize("text,says", [
        ("User-agent: *\n", "where the sitemap is"),
        ("User-agent: *\nSitemap: https://example.com/sitemap.xml\n", "where the sitemap is"),
        (f"User-agent: *\nDisallow: /\nSitemap: {HOST}/sitemap.xml\n", "stay away"),
    ])
    def test_a_robots_file_that_hides_the_site_is_an_error(self, co, built, text, says):
        built.write("robots.txt", text)
        co.check_findable(str(built.root), ARTWORKS)
        assert len(co.errors) == 1 and says in co.errors[0]

    def test_a_missing_robots_file_is_left_to_the_check_that_reports_it(self, co, built):
        (built.root / "robots.txt").unlink()
        co.check_findable(str(built.root), ARTWORKS)
        assert co.errors == []

    def test_a_missing_cname_is_an_error(self, co, built):
        (built.root / "CNAME").unlink()
        co.check_findable(str(built.root), ARTWORKS)
        assert any("lose its domain" in e for e in co.errors)

    def test_a_cname_for_another_domain_is_an_error(self, co, built):
        built.write("CNAME", "example.com")
        co.check_findable(str(built.root), ARTWORKS)
        assert any("'example.com'" in e for e in co.errors)

    def test_a_missing_sitemap_is_left_to_the_check_that_reports_it(self, co, built):
        (built.root / "sitemap.xml").unlink()
        co.check_findable(str(built.root), ARTWORKS)
        assert co.errors == []


class TestSrcsetTargets:
    @pytest.mark.parametrize("attr", ["srcset", "data-srcset"])
    def test_a_missing_candidate_is_an_error(self, co, built, attr):
        built.write("index.html", page(
            body=f'<img src=/olive/p_hu_1.jpg {attr}="/olive/p_hu_1.jpg 600w, /olive/gone_hu_2.jpg 900w">'))
        co.check_internal_links(str(built.root))
        assert len(co.errors) == 1 and "gone_hu_2.jpg" in co.errors[0]

    def test_an_unquoted_single_candidate_is_read(self, co, built):
        built.write("index.html", page(body="<img srcset=/olive/gone.jpg>"))
        co.check_internal_links(str(built.root))
        assert len(co.errors) == 1
