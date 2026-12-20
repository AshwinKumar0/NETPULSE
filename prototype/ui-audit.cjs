const { chromium } = require("playwright-core"),
  fs = require("fs"),
  path = require("path"),
  assert = require("assert");
const folder = path.resolve("../design/shift-workflow");
const out = path.join(folder, process.argv[2] + (process.env.NP_SCALE || ""));
fs.mkdirSync(out, { recursive: true });
const fixture = require(
  path.join(process.env.NETPULSE_TEST_FOLDER || folder, "data.json"),
);
fixture.capabilities.adapters = [];
fixture.monitor.paused = true;
for (const site of fixture.monitor.fleet.sites) {
  site.trend =
    site === fixture.monitor.fleet.sites[0]
      ? Array(30).fill(null)
      : Array.from({ length: 30 }, (_, i) => 70 + i);
  site.median = 974.2349999999999;
}
for (const r of Object.values(fixture.runs)) {
  const answer = r.observation.find((o) => o.method === "dns");
  for (const resolver of ["Red", "Blue"])
    r.observation.push({
      ...answer,
      id: resolver,
      method: "dns_record",
      detail: {
        ...answer.detail,
        record_type: "A",
        resolver,
        values: ["192.0.2.1"],
      },
    });
  const o = r.observation.find((o) => o.method === "icmp");
  r.observation.push(
    ...[12000, 27000, 18000].map((duration_us, i) => ({
      ...o,
      id: "reply" + i,
      duration_us,
      outcome: "observed",
      detail: { attempt: i + 2 },
    })),
  );
  Object.assign(r.icmp_summary[0], {
    replies: 3,
    median_us: 18000,
    nonresponse_pct: 25,
  });
}
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const p = await b.newPage({
      viewport: { width: 1672, height: 941 },
      colorScheme: "dark",
      deviceScaleFactor: Number(process.env.NP_SCALE || 1),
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
    await p.route("**/*", (r) =>
      r.request().url().startsWith("http://localhost/")
        ? r.fallback()
        : r.abort(),
    );
    await p.goto("http://localhost/");
    await p.evaluate(() => window.netPulseStart("demo"));
    await p.waitForSelector(".ccService");
    await p.evaluate(() => document.fonts.ready);
    await p.keyboard.press("Control+k");
    await p.waitForSelector(".aDirectory");
    await p.keyboard.press("Escape");
    await p.waitForSelector(".ccService");
    await p.waitForFunction(() =>
      document.activeElement.classList.contains("allViews"),
    );

    for (const width of [1024, 720, 1672]) {
      await p.setViewportSize({
        width,
        height: width === 1672 ? 941 : width === 1024 ? 576 : 768,
      });
      for (const theme of ["dark", "light"]) {
        const layouts = new Map();
        for (let j = 1; j <= 50; j++) {
          if (j !== 1 || theme !== "dark" || width !== 1024) {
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
          const id = width + theme + j;
          const button = (name) => p.getByRole("button", { name, exact: true });
          if (j === 1) {
            assert.equal(await p.locator(".emptyLatency").count(), 1);
            await p.locator("button.ccService").nth(1).click();
            await p.waitForSelector(".ccPlot");
            await p
              .locator(".dashboardScroll")
              .evaluate((el) => (el.scrollTop = 0));
            assert(
              await p.locator(".ccPlot").evaluate((el) => {
                const ticks = Array.from(el.querySelectorAll(".ccTicks small"))
                  .map((t) => t.getBoundingClientRect())
                  .filter((t) => t.width);
                const axis = el
                  .querySelector(".ccAxis")
                  .getBoundingClientRect();
                return ticks.every(
                  (t, i) =>
                    t.top >= axis.bottom &&
                    (!i || ticks[i - 1].right <= t.left),
                );
              }),
              "axis overlap " + width + theme,
            );
            await p.screenshot({ path: path.join(out, id + "populated.png") });
            await p.locator("button.ccService").first().click();
            await p
              .locator(".dashboardScroll")
              .evaluate((el) => (el.scrollTop = 0));
          }
          if (j === 5) {
            assert(
              (await p.locator(".coverage").innerText()).includes("974.23 ms"),
            );
            assert.equal(await button("Diagnostics overview").count(), 5);
          }
          if (j === 16) {
            await p.locator(".pingPlot span").first().focus();
            await p.keyboard.press("Tab");
            assert(
              (await p.locator(".pingPlot output").innerText()).includes(
                "12 ms",
              ),
            );
          }
          if (j === 17) {
            await p.locator(".aMain tbody tr").first().click();
            await p.getByText(/HTTP 503 received/).waitFor();
            assert(
              (await p.locator(".aNotes").innerText()).includes("HTTP 503"),
            );
            await p.locator(".aMain tbody tr").nth(1).click();
            await p.getByText(/HTTP 200 received/).waitFor();
          }
          if (j === 18) {
            const rows = p.locator(".aMain tbody tr");
            const count = await rows.count();
            await rows.last().click();
            assert.equal(await p.locator(".aNotes details").count(), 2);
            await button("Group matching answers").click();
            assert.equal(await rows.count(), count + 1);
            await button("Group matching answers").click();
          }
          if (j === 22 || j === 25) {
            const names = await p.locator(".aRaw summary").allTextContents();
            assert.deepEqual(names, [
              "Address and geolocation fields",
              "Route and ASN fields",
            ]);
            for (const el of await p.locator(".aRaw pre").all())
              assert(JSON.parse(await el.textContent()));
          }
          if (j === 43) assert.equal(await button("Alert history").count(), 1);
          if (j === 45) {
            assert.equal(await button("Refresh capabilities").count(), 1);
            assert(
              (await p.locator(".aTable").innerText()).includes(
                "Database build date",
              ),
            );
          }
          const inventory = await p.evaluate(() =>
            Array.from(
              document.querySelectorAll(
                ".aPanel,.ccPane,.aHead,h2,button,input,select,summary,dialog,[tabindex],a",
              ),
            ).map((e) => [
              e.tagName,
              e.className,
              e.getAttribute("aria-label") ||
                e.innerText?.slice(0, 65) ||
                e.placeholder,
              e.disabled,
              e.tabIndex,
              e.clientWidth,
              e.scrollWidth,
            ]),
          );
          fs.writeFileSync(
            path.join(out, id + ".json"),
            JSON.stringify(inventory, null, 1),
          );
          await p.screenshot({ path: path.join(out, id + ".png") });
        }
        await p.locator(".allViews").click();
        await p.getByLabel("Search views").fill("dns");
        assert.equal(await p.locator(".aDirectory .aPanel").count(), 1);
        assert.equal(await p.locator(".aDirectory button").count(), 2);
        console.log(
          width,
          theme,
          "50 views; search groups",
          await p.locator(".aDirectory .aPanel").count(),
        );
        await p.screenshot({
          path: path.join(out, width + theme + "find.png"),
        });
        await p.keyboard.press("Escape");
        const openView = async (n) => {
          await p.locator(".allViews").click();
          await p
            .locator(".aDirectory button")
            .filter({
              has: p.locator("small", {
                hasText: new RegExp("^" + String(n).padStart(2, "0") + "$"),
              }),
            })
            .click();
        };
        const act = (name) =>
          p.getByRole("button", { name, exact: true }).first().click();
        await openView(43);
        await act("Alert history");
        await p
          .locator('.sectionNav [aria-current="page"]')
          .filter({ hasText: "Alert history" })
          .waitFor();
        await openView(22);
        await act("View route map");
        await act("View hops");
        await openView(5);
        await act("All saved checks");
        await p.getByLabel("Filter records").waitFor();
        await openView(5);
        await act("Diagnostics overview");
        await p.waitForSelector(".aOverview");
        await openView(45);
        await Promise.all([
          p.waitForResponse((r) => r.url().endsWith("/capabilities")),
          act("Refresh capabilities"),
        ]);
        await p.locator('[aria-label="Switch theme"]').click();
      }
    }
    for (const r of Object.values(fixture.runs)) {
      r.observation = r.observation.filter((o) => o.family !== 6);
    }
    await p.reload();
    await p.evaluate(() => window.netPulseStart("demo"));
    await p.waitForSelector(".ccService");
    await p.locator(".allViews").click();
    await p
      .locator(".aDirectory button")
      .filter({ hasText: "IP families" })
      .click();
    await p.getByText(/No IPv6 address returned/).waitFor();
    assert.equal(errors.length, 0);
  } finally {
    await b.close();
  }
})();
