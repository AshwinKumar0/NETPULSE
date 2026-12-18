const { chromium } = require("playwright-core"),
  fs = require("fs"),
  path = require("path"),
  assert = require("assert");
const folder = path.resolve("../design/shift");
const out = path.join(folder, process.argv[2] + (process.env.NP_SCALE || ""));
fs.mkdirSync(out, { recursive: true });
const fixture = require(
  path.join(process.env.NETPULSE_TEST_FOLDER || folder, "data.json"),
);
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

    for (const width of process.env.NP_SCALE
      ? [Number(process.env.NP_WIDTH)]
      : [1672, 720]) {
      await p.setViewportSize({
        width,
        height: width === 1672 ? 941 : width === 1237 ? 660 : 768,
      });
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
          const id = width + theme + j;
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
      if (!j) await p.screenshot({ path: path.join(out, "dialog.png") });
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
    const view = async (n) => {
      await p.locator(".allViews").click();
      await p
        .locator(".aDirectory button")
        .filter({
          has: p.locator("small", { hasText: new RegExp("^" + n + "$") }),
        })
        .click();
    };
    const shot = (name) =>
      p.screenshot({ path: path.join(out, name + ".png") });
    await view(11);
    await p.locator('input[placeholder="Enter a hostname"]').fill("");
    await p.locator("form button[type=submit]").first().click();
    await p.waitForTimeout(200);
    await shot("empty");
    assert(
      (await p.locator("body").innerText()).includes(
        "Enter a hostname in the target field",
      ),
    );
    await p.keyboard.press("Tab");
    console.log("tab", await p.evaluate(() => document.activeElement.tagName));
    const fleet = fixture.monitor.fleet;
    fixture.monitor.paused = false;
    fleet.sites.forEach((x) => {
      x.active = null;
      x.reading.issue = null;
      x.state = "Healthy";
      x.status = 200;
    });
    fleet.open = 0;
    await p.reload();
    await p.evaluate(() => window.netPulseStart("demo"));
    await p.waitForSelector(".ccService");
    assert.equal(await p.locator(".ccService.alert").count(), 0);
    await shot("healthy");
    const site = fixture.monitor.fleet.sites[1];
    fixture.monitor.paused = false;
    site.active = "Slow HTTPS";
    site.reading.issue = site.active;
    fixture.monitor.fleet.open = 1;
    const item = fixture.history.items[0],
      r = fixture.runs[item.id];
    item.state = r.state = "incomplete";
    r.observation.unshift(
      ...["timeout", "skipped"].map((outcome, i) => ({
        ...r.observation[0],
        method: "icmp",
        id: 90000 + i,
        outcome,
        duration_us: null,
        detail: { reason: i ? "Budget exhausted" : "No reply" },
      })),
    );
    fleet.timeline = [
      {
        host: site.host,
        start: Date.now(),
        state: "Open",
        issue: "Slow HTTPS",
        evidence: "Response 2400 ms against 400 ms baseline",
      },
    ];
    site.reading.web = 2400;
    await p.reload();
    await p.evaluate(() => window.netPulseStart("demo"));
    await p.waitForSelector(".ccService");
    await shot("degraded");
    if (await p.locator(".triage").count()) await p.locator(".triage").click();
    else await view(33);
    await p
      .getByText(/2400 ms against/)
      .first()
      .waitFor();
    await shot("investigate");
    await p.keyboard.press("Alt+ArrowLeft");
    await p.waitForSelector(".ccService");
    assert((await p.locator(".inspector h2").innerText()).includes(site.host));
    await view(47);
    await shot("incomplete");
    assert(
      (await p.locator(".evidenceCounts").innerText()).includes("Skipped 1"),
    );
    await view("03");
    await p.waitForSelector(".aCompare");
    assert.equal(await p.locator(".aCompare .meter em").count(), 0);
    assert(
      (await p.locator(".aCompare").innerText()).includes("Not comparable"),
    );
    await view(47);

    const body = await p.locator(".aTable").first().innerText();
    assert(/timeout/i.test(body) && /skipped/i.test(body));
    await p
      .locator(".sectionNav button")
      .filter({ hasText: "Overview" })
      .click();
    await p.waitForSelector(".aOverview");
    await view(37);
    await p.getByLabel("Filter records").fill("no-match.invalid-test");
    assert.equal(await p.locator(".aTable tbody tr").count(), 0);
    await p.keyboard.press("Escape");
    assert(await p.locator(".aTable").count());
    await p.getByLabel("Filter records").fill("");
    await p.locator(".aTable tbody tr").first().focus();
    await p.keyboard.press("Space");
    await p.waitForSelector(".aOverview");
    await p.keyboard.press("Alt+ArrowLeft");
    await p.waitForSelector('[aria-label="Filter records"]');
    assert.equal(errors.length, 0);
    console.log("scenarios complete");
  } finally {
    await b.close();
  }
})();

