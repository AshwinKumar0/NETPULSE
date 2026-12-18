const fs = require("node:fs"),
  esbuild = require("esbuild");
const js = esbuild.buildSync({
  entryPoints: ["live.tsx"],
  bundle: true,
  minify: true,
  write: false,
  jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
}).outputFiles[0].text;
const font = fs
  .readFileSync(
    "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
  )
  .toString("base64");
const flags = "node_modules/flag-icons/flags/4x3/";
const flagCss = fs
  .readdirSync(flags)
  .filter((f) => /^[a-z]{2}\.svg$/.test(f))
  .map(
    (f) =>
      ".flag-" +
      f.slice(0, 2) +
      "{background-image:url(data:image/svg+xml;base64," +
      fs.readFileSync(flags + f).toString("base64") +
      ")}",
  )
  .join("");
const tiles = ["Dark", "Light"]
  .map(
    (n) =>
      ".tile" +
      n +
      "{background-image:url(data:image/png;base64," +
      fs
        .readFileSync("../design/ColorReview/" + n + ".png")
        .toString("base64") +
      ")}",
  )
  .join("");
const css =
  tiles +
  ".tileSystem{background:linear-gradient(110deg,#141929 50%,#edf0fa 50%)}" +
  flagCss +
  fs.readFileSync("identity.css", "utf8") +
  fs.readFileSync("local.css", "utf8") +
  fs.readFileSync("geography.css", "utf8") +
  fs.readFileSync("styles.css", "utf8") +
  fs.readFileSync("live.css", "utf8") +
  fs.readFileSync("command.css", "utf8") +
  fs.readFileSync("atlas.css", "utf8");
fs.writeFileSync(
  "../netpulse/ui.html",
  `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>NetPulse · Network diagnostics</title><style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,${font});font-weight:100 900}${css}</style></head><body><div id="root"></div><script>${js.replace(/<\/script/gi, "<\\/script")}</script></body></html>`,
);
