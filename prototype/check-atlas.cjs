const { chromium } = require("playwright-core"),
  fs = require("fs"),
  path = require("path"),
  assert = require("assert");
const folder =
  process.env.NETPULSE_TEST_FOLDER ||
  path.join(require("os").tmpdir(), "netpulse-atlas-check");
const fixture = require(path.join(folder, "data.json"));
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const p = await b.newPage({
      viewport: { width: 1672, height: 941 },
      colorScheme: "dark",
    });
    const errors = [];
    p.on("pageerror", (e) => {
      console.log(e.message, e.stack.slice(0, 240));
      errors.push(e);
    });
    p.setDefaultTimeout(3000);
    await p.route("http://localhost/**", (route) => {
      const url = new URL(route.request().url()),
        key = url.pathname.split("/").pop();
      if (!key)
        return route.fulfill({
          path: "../netpulse/ui.html",
          contentType: "text/html",
        });
      return route.fulfill({
        json:
          key === "appearance"
            ? {}
            : key === "monitor"
              ? fixture.monitor
              : key === "capabilities"
                ? fixture.capabilities
                : key === "runs"
                  ? fixture.history
                  : fixture.runs[key],
      });
    });
    await p.goto("http://localhost/");
    await p.evaluate(() => window.netPulseStart("demo"));
    await p.waitForSelector(".ccService");
    await p.evaluate(() => document.fonts.ready);
    for (const width of [1672, 1100, 720]) {
      await p.setViewportSize({ width, height: width === 1672 ? 941 : 768 });
      for (const theme of ["dark", "light"]) {
        const layouts = new Map();
        for (let j = 1; j <= 50; j++) {
          if (j !== 1 || theme !== "dark" || width !== 1672) {
            await p.locator('[aria-label="All views"]').click();
            await p
              .locator(".aDirectory button")
              .filter({
                has: p.locator("small", {
                  hasText: new RegExp("^" + String(j).padStart(2, "0") + "$"),
                }),
              })
              .click();
          }
          await p.waitForTimeout(35);
          const top = await p
            .locator(".ccNav button, .ccNav time")
            .evaluateAll((nodes) =>
              nodes.map((el) => {
                const { x, y, width, height } = el.getBoundingClientRect();
                return [x, y, width, height];
              }),
            );
          if (j === 1) layouts.set("header", top);
          else
            assert.deepStrictEqual(
              top,
              layouts.get("header"),
              JSON.stringify({ width, theme, j }),
            );
          let issues = await p.evaluate(() =>
            [
              ...document.querySelectorAll(
                ".aBody,.aPanel,.ccNav,.aStage,.aOverview,body",
              ),
            ]
              .filter((e) => e.scrollWidth > e.clientWidth + 2)
              .map((e) => [e.className, e.scrollWidth - e.clientWidth]),
          );
          assert.deepEqual(
            issues,
            [],
            JSON.stringify({ width, theme, j, issues }),
          );
          if (
            [
              2, 3, 11, 18, 20, 22, 25, 31, 5, 36, 37, 38, 39, 40, 4, 33, 34,
              35, 50,
            ].includes(j)
          ) {
            const { group, buttons } = await p
              .locator(".sectionNav")
              .evaluate((nav) => ({
                group: nav.getAttribute("aria-label"),
                buttons: Array.from(
                  nav.querySelectorAll("button"),
                  (button) => {
                    const { x, y, width, height } =
                      button.getBoundingClientRect();
                    return [
                      button.textContent,
                      x + nav.scrollLeft,
                      y,
                      width,
                      height,
                    ];
                  },
                ),
              }));
            assert.equal(
              new Set(buttons.map((b) => b[0])).size,
              buttons.length,
            );
            if (layouts.has(group))
              assert.deepStrictEqual(
                buttons,
                layouts.get(group),
                JSON.stringify({ width, theme, j, group }),
              );
            else layouts.set(group, buttons);
          }
          if (errors.length) throw errors[0];
          if (width === 1672 || [2, 6, 11, 16, 18, 25, 33, 37].includes(j))
            await p.screenshot({
              path: path.join(folder, width + theme + j + ".png"),
            });
        }
        console.log(width, theme, "50 views");
        await p.locator('[aria-label="Switch theme"]').click();
      }
    }
    await p.setViewportSize({ width: 1672, height: 941 });
    for (let j = 0; j < fixture.history.items.length; j++) {
      await p.locator(".allViews").click();
      await p
        .locator(".aDirectory button")
        .filter({ hasText: "Saved checks" })
        .click();
      await p.locator(".aTable tbody button").nth(j).click();
      await p.getByRole("button", { name: "Full evidence" }).click();
      await p.waitForSelector("dialog .targetName");
      assert(
        (await p.locator("dialog .targetName").innerText()).includes(
          fixture.history.items[j].hostname,
        ),
      );
      await p.keyboard.press("Escape");
      await p.waitForSelector("dialog", { state: "detached" });
    }
    console.log("Reports opened", fixture.history.items.length);
    if (fixture.history.items.length) {
      await p.keyboard.press("Control+k");
      await p.getByLabel("Search views").fill("Saved checks");
      await p.keyboard.press("Enter");
      const query = fixture.history.items[0].hostname;
      await p.getByLabel("Filter records").fill(query);
      await p.locator(".aTable tbody button").first().click();
      await p.waitForSelector(".aOverview");
      await p.keyboard.press("Alt+ArrowLeft");
      assert.equal(await p.getByLabel("Filter records").inputValue(), query);
      console.log("Search, saved report and back passed");
    }
    assert.equal(errors.length, 0);
  } finally {
    await b.close();
  }
})();
