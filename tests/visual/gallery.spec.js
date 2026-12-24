// Visual regression over the pages that carry this site's appearance (spec US2).
//
// The site's look comes from a 119-line custom.css that overrides a vendored theme with
// `!important` rules. Nothing else detects when one of those cascades somewhere unintended.
// These baselines record how the site looks today; they do not endorse the design.
const { test, expect } = require("@playwright/test");
const { settle } = require("./helpers");

// One page per distinct layout. Adding more artwork pages would multiply baselines without
// covering new rendering paths — every artwork page uses the same template.
//
// With one exception, and it is an orientation rather than a layout: the artwork image is
// sized by WIDTH to a 1000px column (spec 011), so a portrait painting and a landscape one
// take different branches of that cap. `/olive/` is landscape and fills the column already;
// every portrait page is the half that spec 011 changed, and when it shipped, not one of them
// had a baseline. `/ganesha-with-lines/` covers that half.
//
// `fullPage` is deliberate per page, not a default. A full-page capture of the 46-image home
// grid is a 6.7 MB PNG, and these baselines are committed: at that size a few redesigns would
// undo the repository slimming this project just did (Principle IV). The listing pages are
// captured at viewport size, which still covers the grid's layout, spacing, and palette,
// while the short pages are captured whole.
const PAGES = [
  { name: "home", path: "/", fullPage: false, why: "album-card grid, the only page using home.html" },
  { name: "artwork", path: "/olive/", fullPage: true, why: "single.html: image, dimensions caption, category link" },
  { name: "artwork-portrait", path: "/ganesha-with-lines/", fullPage: true, why: "single.html with a portrait master: the half the 1000px width cap actually moves" },
  { name: "about", path: "/about/", fullPage: true, why: "prose layout with a portrait resource" },
  { name: "request", path: "/request/", fullPage: true, why: "prose layout, no images" },
  { name: "category", path: "/categories/acrylic-on-canvas/", fullPage: false, why: "taxonomy term listing" },
];

for (const { name, path, fullPage, why } of PAGES) {
  test(`${name} renders unchanged (${why})`, async ({ page }) => {
    const response = await page.goto(path, { waitUntil: "domcontentloaded" });
    expect(response?.status(), `${path} should be served`).toBe(200);

    await settle(page);

    await expect(page).toHaveScreenshot(`${name}.png`, { fullPage });
  });
}

// Guards the invariant that the backend work of 2026-08 established: masters are not
// published, so the lightbox must serve a derived variant. A regression here would quietly
// start shipping 8MB images again — visible in no screenshot.
test("artwork lightbox points at a derived variant, never a master", async ({ page }) => {
  await page.goto("/olive/", { waitUntil: "domcontentloaded" });
  const src = await page.getAttribute("a.gallery-item", "data-pswp-src");
  expect(src, "lightbox source must be a Hugo-processed variant").toContain("_hu_");
});

// settle() bypasses lazysizes to keep screenshots deterministic, so assert the mechanism is
// still wired up — otherwise a regression that broke lazy loading for real visitors would
// pass every visual test.
// Spec 028. Measured with the image withheld, because that is when the page is first read.
for (const path of ["/olive/", "/ganesha-with-lines/", "/about/"]) {
  test(`${path} reserves the painting's space before it arrives`, async ({ page }) => {
    let release;
    const held = new Promise((resolve) => { release = resolve; });
    await page.route(/\.jpe?g$/i, async (route) => {
      await held;
      await route.continue();
    });
    await page.goto(path, { waitUntil: "domcontentloaded" });
    const img = page.locator("img.gallery-single-img");
    const measure = () => img.evaluate((i) => {
      const box = i.getBoundingClientRect();
      return { arrived: i.naturalWidth > 0, width: Math.round(box.width), height: Math.round(box.height) };
    });

    const before = await measure();
    expect(before.arrived, "the image must still be withheld").toBe(false);
    release();
    await expect.poll(async () => (await measure()).arrived).toBe(true);
    const after = await measure();
    expect([before.width, before.height]).toEqual([after.width, after.height]);
  });
}

// Spec 028. The painting is named in the HTML, so it needs no script and its space is reserved.
test.describe("without JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("an artwork page shows its painting", async ({ page }) => {
    await page.goto("/olive/");
    await expect.poll(() => page.locator("img.gallery-single-img").evaluate((i) => i.naturalWidth))
      .toBeGreaterThan(0);
  });

  test("the home page shows one painting per card", async ({ page }) => {
    await page.goto("/");
    const cards = page.locator("section.galleries a.abp-card");
    const shown = cards.locator("img:visible");
    expect(await cards.count()).toBeGreaterThan(0);
    await expect(shown, "the image that cannot load must take no space").toHaveCount(await cards.count());
    await expect.poll(() => shown.first().evaluate((i) => i.naturalWidth)).toBeGreaterThan(0);
  });
});

test("gallery images are lazy-loading, not eagerly inlined", async ({ page }) => {
  await page.goto("/", { waitUntil: "domcontentloaded" });
  // Every gallery image must ship deferred (data-src). Note we cannot assert the absence of
  // `src`: lazysizes legitimately populates it on above-fold images as soon as it runs, so
  // that check would race the loader rather than test the markup.
  const total = await page.locator("section.galleries img").count();
  const deferred = await page.locator("section.galleries img[data-src]").count();
  expect(total, "home page should render gallery images").toBeGreaterThan(0);
  expect(deferred, "every gallery image should defer loading via data-src").toBe(total);
});
