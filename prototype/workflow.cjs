const { chromium } = require("playwright-core"),
  fs = require("fs"),
  assert = require("assert");
const dir = "../design/shift-workflow/",
  fixture = JSON.parse(fs.readFileSync(dir + "data.json"));
const before = process.argv[2] === "before",
  posts = [];
(async () => {
  const b = await chromium.launch({
    channel: "chrome",
    ignoreDefaultArgs: ["--hide-scrollbars"],
  });
  try {
    const p = await b.newPage({
      viewport: { width: 1280, height: 840 },
      colorScheme: "dark",
    });
    p.setDefaultTimeout(4000);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e));
    const btn = (name) => p.getByRole("button", { name, exact: true }).first(),
      shot = (name) =>
        p.screenshot({
          path: dir + (before ? "before-" : "after-") + name + ".png",
        });
    await p.route("**/*", (r) => {
      const u = new URL(r.request().url()),
        k = u.pathname.split("/").pop();
      if (u.origin !== "http://localhost") return r.abort();
      if (!k)
        return r.fulfill({
          path: "../netpulse/ui.html",
          contentType: "text/html",
        });
      if (k === "runs" && r.request().method() === "POST") {
        const body = r.request().postDataJSON();
        posts.push(body);
        const x = structuredClone(fixture.runs[fixture.history.items[0].id]);
        x.hostname = body.hostname;
        x.id = "new";
        x.mode = body.mode;
        if (body.mode === "deep") {
          const req = x.observation.find((o) => o.method === "https");
          x.observation.push(
            ...Array.from({ length: 18 }, (_, i) => ({
              ...req,
              id: "test" + i,
            })),
          );
        }
        fixture.runs.new = x;
        return r.fulfill({ json: { id: x.id } });
      }
      return r.fulfill({
        json:
          k === "monitor"
            ? fixture.monitor
            : k === "runs"
              ? fixture.history
              : k === "capabilities"
                ? fixture.capabilities
                : fixture.runs[k] || {},
      });
    });
    await p.addInitScript(() => {
      window.pywebview = {
        api: {
          save_report: async (...args) => {
            window.saved = args;
            return true;
          },
        },
      };
    });
    await p.goto("http://localhost/");
    await p.evaluate(() => window.netPulseStart("demo"));
    await p.waitForSelector(".ccService");
    await p.evaluate(() => document.fonts.ready);
    await shot("home");
    const openExample = async () => {
      await btn("Reports").click();
      await p
        .locator(".sectionNav button")
        .filter({ hasText: "Saved checks" })
        .click();
      await p.getByLabel("Filter records").fill("portal.example.test");
      await p.locator(".aTable tbody button").first().click();
      await p.waitForSelector(".aOverview");
      await shot("overview");
      console.log(
        "Ping heading",
        await p.getByText("Ping / ICMP", { exact: true }).count(),
      );
    };
    await openExample();
    if (before) return;
    assert.equal(await p.getByText("Ping / ICMP", { exact: true }).count(), 1);
    assert.equal(await p.locator(".firstByte i").count(), 2);
    await btn("Export JSON").click();
    await p.waitForFunction(() => window.saved);
    assert.equal(
      await p.evaluate(() => window.saved[0]),
      fixture.history.items.find((r) => r.hostname === "portal.example.test")
        .id,
    );
    await btn("View attempts").click();
    const pan = p.locator(".aMain");
    await pan.evaluate((e) => (e.scrollTop = e.scrollHeight));
    await shot("attempts");
    await btn("Command center").click();
    const map = p.locator(".ccScroll");
    const box = await map.boundingBox();
    await p.mouse.move(box.x + 150, box.y + 100);
    await btn("Zoom in").click();
    await btn("Zoom in").click();
    await p.mouse.move(box.x + 150, box.y + 100);
    const readMap = () =>
      map.evaluate((e) => [
        e.scrollTop,
        e.querySelector(".ccCanvas").style.zoom,
      ]);
    await map.evaluate((e) => (e.scrollTop = 0));
    const initial = await readMap();
    await p.mouse.wheel(0, 80);
    await p.waitForFunction(
      () => document.querySelector(".ccScroll").scrollTop > 0,
    );
    assert.equal((await readMap())[1], initial[1]);
    await map.evaluate((e) => {
      e.scrollTop = 0;
      e.scrollLeft = 0;
    });
    await p.waitForFunction(
      () => parseFloat(document.querySelector(".ccCanvas").style.zoom) > 1,
    );
    await p.mouse.down();
    await p.mouse.move(box.x + 70, box.y + 40, { steps: 6 });
    await p.mouse.up();
    assert(await map.evaluate((e) => e.scrollLeft > 45 && e.scrollTop > 30));
    await btn("Full screen").click();
    await p.waitForSelector(".expandedMap");
    await shot("map");
    await btn("Exit full screen").click();
    await p.waitForSelector(".expandedMap", { state: "detached" });
    await btn("Fit").click();
    await p.waitForTimeout(120);
    console.log(
      "fit",
      await map.evaluate((e) => [
        e.scrollHeight,
        e.clientHeight,
        e.scrollWidth,
        e.clientWidth,
      ]),
    );
    const selected = await p.locator(".inspector h2").innerText();
    await p.locator(".ccRun").click();
    await p.waitForSelector(".aOverview");
    assert.equal(posts.at(-1).hostname, selected);
    for (const mode of ["quick", "standard", "deep"]) {
      await btn("Command center").click();
      await p.locator(".newCheck").click();
      await p.locator(".checkDialog select").selectOption(mode);
      const field = p.locator(".checkDialog .hostField input");
      await field.fill("https://shift.test/report?q=1");
      if (mode === "deep") await shot("form");
      await field.press("Enter");
      await p.waitForSelector(".aOverview");
      assert.equal(await p.locator(".aBar h2").innerText(), "shift.test");
      assert(posts.at(-1).keep_targets && posts.at(-1).mode === mode);
    }
    const sticky = await p
      .locator(".aOverview .aPanel")
      .first()
      .evaluate((el) => {
        el.scrollTop = 160;
        let a = el.querySelector(".aHead").getBoundingClientRect(),
          b = el.querySelector("th").getBoundingClientRect();
        return [
          el.scrollTop,
          a.top - el.getBoundingClientRect().top,
          b.top - a.bottom,
        ];
      });
    console.log("timing", sticky);
    assert(
      sticky[0] > 100 && Math.abs(sticky[1]) < 2 && Math.abs(sticky[2]) < 2,
    );
    await btn("Reports").click();
    await p
      .locator(".sectionNav button")
      .filter({ hasText: "Saved checks" })
      .click();
    await p.getByLabel("Filter records").fill("");
    await shot("rails");
    const pos = await pan.evaluate((e) => {
      e.scrollTop = 260;
      return [
        e.scrollTop,
        e.getBoundingClientRect().top,
        e.querySelector("th").getBoundingClientRect().top,
      ];
    });
    console.log("sticky", pos);
    assert(pos[0] > 20 && pos[2] >= pos[1] - 1);
    await p.setViewportSize({ width: 720, height: 768 });
    await btn("Command center").click();
    await btn("Switch theme").click();
    await p.waitForSelector(".light .cc");
    await shot("narrow");
    await p.locator(".newCheck").click();
    await p
      .locator(".checkDialog .hostField input")
      .fill("https://name:secret@bad.test");
    await p.locator(".checkDialog .hostField input").press("Enter");
    await p.waitForSelector(".checkDialog [role=alert]");
    assert.equal(posts.length, 4);
    await p.keyboard.press("Escape");
    await p.waitForSelector(".checkDialog", { state: "detached" });
    await btn("Targets").click();
    await p.locator("input[name=capacity]").waitFor();
    await btn("Make primary").waitFor();
    assert.equal(
      await p.getByRole("button", { name: "Remove", exact: true }).count(),
      fixture.monitor.fleet.sites.length,
    );
    await shot("targets");
    assert(!errors.length, errors.join(";"));
    console.log("flow passed");
  } finally {
    await b.close();
  }
})();
