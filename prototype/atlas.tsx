import { Chart as Trend, useScrollHeaders } from "./command";
import { useLayoutEffect, useEffect, useState, useRef, ReactNode } from "react";
import {
  Activity,
  ArrowUpRight,
  Settings,
  FileChartColumn,
  Bell,
  ScanLine,
  Network,
  Route,
  X,
  Info,
  Layers,
  ChevronRight,
} from "lucide-react";
import raw from "./views.json";
import { Graph } from "./watch";
import { Reference } from "./reference";
import { SpeedPanel } from "./speed";
import { RouteMap, Verification } from "./geography";
import { PathHealth } from "./pathHealth";
import { Identity } from "./identity";
import { LocalPanel } from "./local";

export const views = raw as [string, number, string][];
const names = [
  "Command center",
  "Diagnostics",
  "Incidents",
  "Reports",
  "Settings",
];
const icons = [Activity, ScanLine, Bell, FileChartColumn, Settings];
const fmt = (x: any, unit = "") =>
  x == null || x === "" ? "—" : String(x) + unit;
const date = (t: number) => (t ? new Date(t).toLocaleString() : "—");
const ms = (n: number) =>
  fmt(Number.isFinite(n) ? Number(n.toFixed(2)) : n, " ms");
const us = (n: number) => (n == null ? "—" : ms(Math.round(n / 10) / 100));
const ip = (n: number) => (n ? "IPv" + n : "—");
const title = (x: string) => x.replaceAll("_", " ");
const score = (v: number) => (v == null ? "Learning" : v + "%");
const note = (t: string, s: ReactNode, k = 0) => {
  const I = [Info, Activity, Layers, ChevronRight][k % 4];
  return (
    <div className="aNote" key={t + k}>
      <I />
      <div>
        <b>{t}</b>
        <div>{s}</div>
      </div>
    </div>
  );
};
const stats = (...pairs: any[]) => (
  <div className="aStats">
    {pairs.map(([l, v]) => (
      <div key={l}>
        <small>{l}</small>
        <b>{v ?? "—"}</b>
      </div>
    ))}
  </div>
);
function Grid({
  head,
  rows,
  select,
  index,
}: {
  head: string;
  rows: any[][];
  select?: (j: number) => void;
  index?: number;
}) {
  const labels = head.split("|");
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = box.current,
      panel = el?.closest<HTMLElement>(".aPanel");
    if (!panel || !el) return;
    const bar = panel.querySelector<HTMLElement>(
      ":scope > .aHead,:scope > .aTabs",
    );
    const row = el.querySelector("thead");
    const sync = () => {
      const title = bar?.offsetHeight || 0;
      el.style.setProperty("--pinned", title + "px");
      if (panel.querySelector(".aTable") === el)
        panel.style.setProperty("--rail-row", (row?.offsetHeight || 0) + "px");
    };
    sync();
    const observer = new ResizeObserver(sync);
    if (bar) observer.observe(bar);
    if (row) observer.observe(row);
    return () => {
      observer.disconnect();
      panel.style.removeProperty("--rail-row");
    };
  });
  return (
    <div className="aTable" ref={box}>
      <table aria-label={labels.join(", ")}>
        <thead>
          <tr>
            {labels.map((l) => (
              <th key={l}>{l}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, j) => (
            <tr
              key={j}
              tabIndex={select ? 0 : undefined}
              aria-selected={select ? j === index : undefined}
              onClick={() => select?.(j)}
              onKeyDown={(e) => {
                if (
                  e.target === e.currentTarget &&
                  (e.key === "Enter" || e.key === " ")
                ) {
                  e.preventDefault();
                  select?.(j);
                }
              }}
            >
              {r.map((v, k) => (
                <td key={k}>{v ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p className="aEmpty">No matching records.</p>}
    </div>
  );
}
function Directory({ go, query }: { go: (i: number) => void; query: string }) {
  const aliases: Record<number, string> = {
    1: "home dashboard",
    7: "pin remove monitor",
    11: "start run hostname",
    16: "jitter loss icmp",
    18: "dns lookup",
    19: "doh dot dnssec",
    20: "http redirect 301 302 405",
    21: "tls expiry issuer",
    22: "traceroute",
    25: "location ip",
    27: "asn bgp prefix rpki",
    28: "upload download",
    37: "history previous runs",
    38: "export json save text html",
    43: "alerts",
    44: "ripestat",
  };
  const match = (i: number) =>
    [...views[i], names[views[i][1]], aliases[i + 1]]
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase());
  if (!views.some((_, i) => match(i)))
    return (
      <p className="aEmpty">
        No matching views. Try a hostname task, DNS, ping or history.
      </p>
    );
  return (
    <div className={query.trim() ? "aDirectory filteredViews" : "aDirectory"}>
      {names.map((n, j) => {
        if (!views.some(([, group], i) => group === j && match(i))) return null;
        const I = icons[j];
        return (
          <div className="aPanel" key={n}>
            <div className="aHead">
              <I />
              {n}
            </div>
            {views.map(
              ([t, g], i) =>
                g === j &&
                match(i) && (
                  <button key={i} onClick={() => go(i + 1)}>
                    <small>{String(i + 1).padStart(2, "0")}</small>
                    {t}
                  </button>
                ),
            )}
          </div>
        );
      })}
    </div>
  );
}
function Options({
  items,
  value,
  set,
}: {
  items: any[];
  value: any;
  set: (v: any) => void;
}) {
  return (
    <select
      value={value}
      aria-label={String(items[0] ?? "Select")}
      onChange={(e) => set(e.target.value)}
    >
      {items.map((v) => (
        <option key={v}>{v}</option>
      ))}
    </select>
  );
}
function PingPlot({ attempts, address }: { attempts: any[]; address: string }) {
  const [active, setActive] = useState(0);
  const max = Math.max(
    1,
    ...attempts.map((o) =>
      o.outcome === "observed" ? (o.duration_us ?? 0) : 0,
    ),
  );
  const describe = (o: any, i: number) =>
    "Attempt " +
    (o.detail.attempt ?? i + 1) +
    " · " +
    (o.outcome === "observed" && o.duration_us != null
      ? us(o.duration_us)
      : title(o.detail.reason || o.outcome));
  return (
    <figure className="pingPlot">
      <figcaption>
        Ping round trip · {address}{" "}
        <small>0–{us(max)} · Bar = reply · Dash = no timing</small>
      </figcaption>
      <div className="aStrip">
        {attempts.map((o, i) => (
          <span
            key={o.id}
            role="img"
            tabIndex={0}
            aria-label={describe(o, i)}
            title={describe(o, i)}
            onFocus={() => setActive(i)}
            onMouseEnter={() => setActive(i)}
          >
            <i
              style={
                o.outcome === "observed" && o.duration_us != null
                  ? { height: Math.max(2, (o.duration_us * 100) / max) + "%" }
                  : undefined
              }
            />
          </span>
        ))}
      </div>
      <output>
        {describe(
          attempts[active] ?? attempts[0],
          attempts[active] ? active : 0,
        )}
      </output>
    </figure>
  );
}

function Inspect({
  value,
  label = "Recorded fields",
}: {
  value: any;
  label?: string;
}) {
  return (
    <details className="aRaw">
      <summary>{label}</summary>
      <pre>{JSON.stringify(value, null, 2)}</pre>
    </details>
  );
}
export function Atlas(m: any) {
  const workspace = useRef<HTMLDivElement>(null);
  useScrollHeaders(workspace, ".aPanel > :is(.aHead,.aTabs), dialog > .aHead");
  const {
    view: v,
    go,
    report: r,
    active,
    busy,
    site,
    choose,
    api,
    directory,
  } = m;
  const [name, g, c] = views[v - 1],
    Icon = icons[g];
  const [feed, update] = useState<any>(m.snapshot),
    [hours, range] = useState(1),
    [metric, measure] = useState("web");
  const [index, pick] = useState(0),
    [pathIndex, route] = useState(0),
    [chosen, locate] = useState("");
  const [term, search] = useState(""),
    [filter, limit] = useState("All"),
    [family, familySet] = useState("All families");
  const [groupAnswers, setGroupAnswers] = useState(true);
  const [query, setQuery] = useState("");
  const [pin, type] = useState(""),
    [error, fail] = useState(""),
    [rev, refresh] = useState(0),
    [working, wait] = useState(false);
  const [detail, expand] = useState(false),
    [episode, focus] = useState<number>(),
    [incidentHost, identify] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const revision = () => refresh((x) => x + 1);
  const subgroup = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = subgroup.current?.querySelector<HTMLElement>(
      '[aria-current="page"]',
    );
    if (
      el &&
      subgroup.current &&
      subgroup.current.scrollWidth > subgroup.current.clientWidth
    )
      el.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [v, directory]);
  // Preserve each view's filters, selection and reading position on return.
  const stateKey = v;
  const memory = m.memory as Map<number, any>;
  const savedState = useRef<any>(null);
  useLayoutEffect(() => {
    if (directory) return;
    const prior = memory.get(stateKey);
    const same = prior && (g !== 1 || prior.run === r?.id);
    pick(same ? prior.index : 0);
    search(same ? prior.term : "");
    limit(same ? prior.filter : "All");
    familySet(same ? prior.family : "All families");
    expand(false);
    return () => {
      if (savedState.current) memory.set(stateKey, savedState.current);
    };
  }, [stateKey, directory, r?.id]);
  useLayoutEffect(() => {
    if (directory) return;
    savedState.current = { index, term, filter, family, run: r?.id };
    const body = document.querySelector<HTMLElement>(".aBody");
    if (!body) return;
    const boxes = [
      body,
      ...body.querySelectorAll<HTMLElement>(".aPanel,.aTable"),
    ];
    const prev = memory.get(stateKey);
    if (!prev?.run || g !== 1 || prev.run === r?.id)
      boxes.forEach((node, j) => {
        const reset =
          prev?.term !== term ||
          prev?.filter !== filter ||
          prev?.family !== family;
        node.scrollTop = reset && node !== body ? 0 : prev?.scroll?.[j] || 0;
        node.scrollLeft = reset ? 0 : prev?.horizontal?.[j] || 0;
      });
    memory.set(stateKey, savedState.current);
    const record = () => {
      savedState.current.horizontal = boxes.map((el) => el.scrollLeft);
      savedState.current.scroll = boxes.map((el) => el.scrollTop);
    };
    record();
    body.addEventListener("scroll", record, true);
    return () => body.removeEventListener("scroll", record, true);
  }, [v, directory, r?.id, index, filter, term, family]);
  useEffect(() => {
    route(0);
    locate("");
  }, [r?.id]);
  useEffect(() => {
    if (detail) dialog.current?.showModal();
  }, [detail]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !detail) {
        if (directory) {
          m.showDirectory(false);
          requestAnimationFrame(() =>
            document.querySelector<HTMLButtonElement>(".allViews")?.focus(),
          );
        } else if (
          !(
            e.target instanceof HTMLInputElement ||
            e.target instanceof HTMLSelectElement ||
            e.target instanceof HTMLTextAreaElement
          )
        )
          m.back();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  useEffect(() => {
    let closed = false,
      t = 0;
    async function poll() {
      try {
        const d = await api(
          "monitor?hours=" + hours + "&target=" + encodeURIComponent(site),
        );
        if (!closed) update(d);
      } catch {
        if (!closed) update({ error: true });
      }
      if (!closed) t = window.setTimeout(poll, 7000);
    }
    poll();
    return () => {
      closed = true;
      clearTimeout(t);
    };
  }, [hours, site, rev, api]);
  async function change(action: string, value = "") {
    wait(true);
    fail("");
    try {
      await api(
        action === "pause"
          ? "monitor?paused=" + !feed.paused
          : "targets?action=" + action + "&value=" + encodeURIComponent(value),
        {},
      );
      if (action === "remove" && value === site) choose("");
      if (action === "add") type("");
      if (action === "promote") choose(value);
      revision();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const d = feed || m.snapshot || {},
    f = d.fleet || {},
    sites = f.sites || [],
    last = d.last || {},
    points = d.points || [],
    events = d.events || [],
    timeline = f.timeline || [];
  const obs: any[] = r?.observation || [],
    local = r?.local,
    net = r?.network,
    paths = net?.paths || [],
    path = paths[pathIndex] || paths[0];
  const web = obs.filter((o) => o.method.includes("https")),
    dns = obs.filter((o) => o.method.includes("dns"));
  const siteName = d.host || site || "Waiting for probe";
  const a = (
    text: string,
    fn: () => void,
    disabled = false,
    primary = false,
  ) => (
    <button
      className={primary ? "aPrimary" : ""}
      disabled={disabled}
      onClick={fn}
    >
      {text}
    </button>
  );
  const link = (id: number, t = views[id - 1][0]) => a(t, () => go(id));
  const tab = (id: number, t = views[id - 1][0]) => (
    <button
      key={id}
      aria-pressed={v === id || (v === 47 && id === 32)}
      onClick={() => go(id)}
    >
      {t}
    </button>
  );
  const area = (...content: ReactNode[]) => (
    <div className="aFlex">{content}</div>
  );
  const list = (
    head: string,
    rows: any[][],
    select?: (i: number) => void,
    idx = index,
  ) => <Grid head={head} rows={rows} select={select} index={idx} />;
  const more = () => a("Full evidence", () => expand(true), !r);
  const save = (support = false) =>
    a(
      support ? "Save ISP text" : "Export JSON",
      () => m.download(r.id, support),
      !r || busy || active || (support && !net),
      true,
    );
  const management = a(
    "Save HTML",
    () => m.download("management"),
    busy || !d.fleet,
    true,
  );
  const setHost = (h: string) => {
    if (!active && !busy) {
      m.input(h);
      go(11);
    }
  };
  const toggle = (
    label: string,
    val: boolean,
    fn: (b: boolean) => void,
    off = false,
  ) => (
    <label className="aToggle">
      <input
        type="checkbox"
        checked={val}
        disabled={off}
        onChange={(e) => fn(e.target.checked)}
      />
      {label}
    </label>
  );
  const rangeBar = area(
    <Options
      items={sites.map((s: any) => s.host)}
      value={d.host || ""}
      set={choose}
    />,
    ...[1, 24, 168].map((n, j) => (
      <button key={n} aria-pressed={n === hours} onClick={() => range(n)}>
        {["1 hour", "24 hours", "7 days"][j]}
      </button>
    )),
  );
  const pause = a(
    d.paused ? "Resume" : "Pause",
    () => change("pause"),
    working || !feed || d.error,
  );
  const matching = views
    .map((x, i) => i + 1)
    .filter((i) => views[i - 1][1] === g);

  let label = name,
    action: ReactNode = null,
    summary: ReactNode,
    content: ReactNode,
    inspector: ReactNode,
    heading = "Details",
    controls: ReactNode,
    custom: ReactNode;
  const reportStats = stats(
    ["Target", r?.hostname],
    ["Mode", r?.mode?.toUpperCase()],
    ["Started", date(r?.started_ms)],
    ["State", r?.state],
  );
  const fleetStats = stats(
    ["Health", score(f.score)],
    ["Scored", fmt(f.scored) + " / " + sites.length],
    ["Open incidents", f.open],
    ["Updated", date(f.generated)],
  );
  const selected = (arr: any[]) => arr[index] ?? arr[0];
  const selectedInfo = (arr: any[]) =>
    selected(arr) && <Inspect value={selected(arr)} />;
  const familyPick = (
    <Options
      items={["All families", "IPv4", "IPv6"]}
      value={family}
      set={(x) => {
        familySet(x);
        pick(0);
      }}
    />
  );
  const include = (x: any) =>
    family === "All families" || ip(x.family) === family;
  const q = (
    <input
      placeholder="Filter records…"
      aria-label="Filter records"
      value={term}
      onChange={(e) => {
        search(e.target.value);
        pick(0);
      }}
    />
  );
  const matches = (x: any) =>
    JSON.stringify(x).toLowerCase().includes(term.toLowerCase());
  const graph = (k: string) => (
    <Graph key={k} data={d} hours={hours} k={k as any} />
  );
  const message = (
    <>
      {m.err && <div role="alert">{m.err}</div>}
      {error && <div role="alert">{error}</div>}
      {m.saved && <div role="status">{m.saved}</div>}
    </>
  );
  useLayoutEffect(() => {
    if (!directory) setQuery("");
  }, [directory]);
  if (directory)
    return (
      <div className="aBody">
        <div className="aBar">
          <h2>Find a view</h2>
          <input
            autoFocus
            type="search"
            aria-label="Search views"
            placeholder="Search by task or category"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter")
                document
                  .querySelector<HTMLButtonElement>(".aDirectory button")
                  ?.click();
            }}
          />
          <small>Ctrl K</small>
          <span />
          {a("Close", () => m.showDirectory(false))}
        </div>
        <Directory go={go} query={query} />
      </div>
    );
  if (g === 1) {
    summary = reportStats;
    heading = "Check details";
    action = r
      ? area(more(), !active && a("New check", () => go(11), busy, true))
      : null;
    inspector = (
      <>
        {note(
          "Data source",
          r
            ? "Recorded on this device. Open Full evidence to inspect individual observations."
            : "Enter a hostname to start.",
        )}
        {r?.end_reason && note("End reason", r.end_reason, 1)}
        {r?.context.reference && note("Reference", r.context.reference, 2)}
        {r && save()}
      </>
    );
    if (v === 11) {
      label = "Configure a diagnostic check";
      action = a("Refresh adapters", m.init, active || busy);
      summary = stats(
        ["Mode", m.mode.toUpperCase()],
        ["Target", m.host],
        ["Reference", m.mode === "quick" ? "—" : m.reference || "None"],
        ["Address families", "IPv4 + IPv6"],
      );
      content = (
        <>
          {m.launcher}
          {list(
            "Mode|Pings per IP|DNS scope|Budget",
            [
              ["Quick", 3, "Windows", "20 s"],
              ["Standard", 8, "A · AAAA", "35 s"],
              ["Deep", 20, "Six record types", "75 s"],
            ],
            (i) => {
              if (!active && !busy) m.setMode(["quick", "standard", "deep"][i]);
            },
            ["quick", "standard", "deep"].indexOf(m.mode),
          )}
        </>
      );
      heading = "Before starting";
      inspector = (
        <>
          {note(
            "Target hostname",
            "Enter a hostname without protocol, path or port. Press Enter to start.",
          )}
          {note(
            "Monitoring",
            "Submitting replaces the monitored pair. Pinned sites remain active.",
            1,
          )}
          {note(
            "Windows tools",
            [
              m.caps?.icmp ? "Ping available" : "Ping unavailable",
              m.caps?.https ? "HTTPS available" : "HTTPS unavailable",
            ].join(" · "),
            2,
          )}
          {m.caps?.adapters?.map((x: any, j: number) =>
            note(x.name, "MTU " + x.mtu + " · " + x.ips.join(", "), j),
          )}
        </>
      );
    } else if (!r) {
      content = (
        <div className="aEmpty">
          <h2>{busy ? "Loading…" : "Ready for your first check"}</h2>
          {m.launcher}
        </div>
      );
    } else if ([2, 12, 13, 46, 47, 32].includes(v)) {
      const exception = (o: any) =>
        o.outcome !== "observed" && o.outcome !== "success";
      const rows = obs.filter(
        (o) =>
          include(o) &&
          matches(o) &&
          (filter === "All" || filter === o.method) &&
          (v !== 47 || exception(o)),
      );
      label =
        v === 12
          ? active
            ? "Collecting evidence"
            : "Check " + r.state
          : v === 13 && r.state === "complete"
            ? "Saved result · complete"
            : v === 46 && r.context.reference
              ? "Target measurements"
              : name;
      controls = area(
        q,
        familyPick,
        <Options
          items={["All", ...new Set(obs.map((o) => o.method))]}
          value={filter}
          set={(x) => {
            limit(x);
            pick(0);
          }}
        />,
      );
      const selectedObs = selected(rows);
      if (v === 12 && !active)
        action = area(
          link(2, "View overview"),
          r.context.reference && link(3, "Compare"),
          more(),
        );
      if (v === 46)
        summary = stats(
          ["System DNS", us(dns.find((o) => o.method === "dns")?.duration_us)],
          [
            "ICMP replies",
            obs.filter((o) => o.method === "icmp" && o.outcome === "observed")
              .length +
              " / " +
              obs.filter((o) => o.method === "icmp").length,
          ],
          ["Original HTTP", web[0]?.detail.status],
          ["First byte", us(web[0]?.detail.ttfb_us)],
        );
      content = (
        <>
          {active && (
            <>
              <progress />
              {r.verifying
                ? "Checking public destinations with RIPEstat…"
                : "Collecting observations…"}
            </>
          )}
          {(v === 32 || v === 47) && (
            <div className="scopeToggle">
              <button aria-pressed={v === 32} onClick={() => go(32)}>
                All measurements
              </button>
              <button aria-pressed={v === 47} onClick={() => go(47)}>
                Exceptions only
              </button>
            </div>
          )}
          {v === 47 && (
            <div className="evidenceCounts" aria-live="polite">
              {[
                ["Errors", "error"],
                ["Timeouts", "timeout"],
                ["Skipped", "skipped"],
                ["Unavailable", "unavailable"],
                ["Cancelled", "cancelled"],
              ].map(([label, key]) => (
                <span key={key}>
                  {label} <b>{rows.filter((o) => o.outcome === key).length}</b>
                </span>
              ))}
            </div>
          )}
          {list(
            "Method|Address|Outcome|Duration|Details",
            rows.map((o) => [
              [title(o.method), o.detail.record_type, o.detail.attempt]
                .filter((x) => x != null)
                .join(" "),
              o.remote_ip || o.detail.resolver || "System",
              o.detail.status && o.outcome !== "observed"
                ? "HTTP " + o.detail.status + " · " + o.outcome
                : o.detail.status
                  ? o.detail.status +
                    (o.detail.follow_up
                      ? " → " +
                        (o.detail.follow_up.final_status ||
                          o.detail.follow_up.stop_reason)
                      : "")
                  : o.outcome === "timeout"
                    ? "Timeout · attempted"
                    : o.outcome === "skipped"
                      ? "Skipped · not run"
                      : o.outcome,
              o.detail.below_ms
                ? "< " + ms(o.detail.below_ms)
                : us(o.duration_us),
              o.detail.reason ||
                o.adapter ||
                o.detail.record_type ||
                ip(o.family),
            ]),
            pick,
          )}
        </>
      );
      if (v !== 2)
        inspector = (
          <>
            {r.end_reason && note("Collection ended", r.end_reason)}
            {selectedObs &&
              note(
                title(selectedObs.method),
                selectedObs.detail.reason || selectedObs.outcome,
                1,
              )}
            {selectedInfo(rows)}
            {note(
              "Evidence limits",
              "A timeout means no reply arrived in time. A skipped test made no attempt. A dash means no value was recorded. A completed run can contain timeouts.",
              2,
            )}
            {save()}
          </>
        );
      if (v === 2) {
        const findingsByText = new Map<string, any>();
        for (const entry of r.finding) {
          const key = JSON.stringify([
            entry.scope,
            entry.explanation,
            entry.next_step,
            entry.confidence,
          ]);
          const item = findingsByText.get(key) || {
            ...entry,
            families: new Set<string>(),
          };
          for (const ref of r.finding_evidence || []) {
            if (ref.finding_id !== entry.id) continue;
            const family = obs.find((o) => o.id === ref.observation_id)?.family;
            if (family) item.families.add(ip(family));
          }
          findingsByText.set(key, item);
        }
        const requests = web.filter((o) =>
          ["https", "https_retry"].includes(o.method),
        );
        const maximum = Math.max(
          1,
          ...requests.map((o) => o.detail.ttfb_us || 0),
        );
        heading = "Diagnostic findings";
        const findings = (
          <>
            {Array.from(findingsByText.values()).map((x: any, j: number) =>
              note(
                [x.scope, Array.from(x.families).join(" + "), x.confidence]
                  .filter(Boolean)
                  .join(" · "),
                x.explanation + " " + x.next_step,
                j,
              ),
            )}
            {!r.finding.length &&
              note(
                "Assessment",
                active
                  ? "Collecting observations…"
                  : "No HTTPS assessment available.",
              )}
          </>
        );
        const dns = [...obs]
          .reverse()
          .find((o) => ["dns", "dns_retry"].includes(o.method));
        const showBars =
          new Set(
            requests
              .filter((o) => o.detail.ttfb_us != null && o.family)
              .map((o) => o.family),
          ).size > 1;
        const pingRows = r.icmp_summary || [];
        action = area(
          link(37, "History"),
          more(),
          save(),
          !active && a("New check", () => go(11), busy, true),
        );
        custom = (
          <div className="aOverview">
            <div className="aPanel">
              <div className="aHead">
                Request timing
                <small>
                  {dns?.method === "dns_retry" ? "DNS retry" : "DNS lookup"} ·{" "}
                  {dns?.outcome === "observed"
                    ? us(dns.duration_us)
                    : dns?.outcome || "Unavailable"}
                </small>
              </div>
              {requests.length ? (
                list(
                  "Protocol|HTTP|TCP|TLS|Time to first byte",
                  requests.map((o) => [
                    ip(o.family) + (o.method.endsWith("retry") ? " retry" : ""),
                    o.detail.status || o.detail.reason || o.outcome,
                    us(o.detail.tcp_ready_us),
                    us(o.detail.tls_us),
                    <div className="firstByte">
                      {showBars && o.detail.ttfb_us != null && (
                        <span aria-hidden="true">
                          <i
                            style={{
                              width: (100 * o.detail.ttfb_us) / maximum + "%",
                            }}
                          />
                        </span>
                      )}
                      <b>{us(o.detail.ttfb_us)}</b>
                    </div>,
                  ]),
                )
              ) : (
                <p className="aEmpty">
                  {active
                    ? "Waiting for HTTPS…"
                    : "No HTTPS measurements saved."}
                </p>
              )}
            </div>
            <div className="aPanel pingSummary">
              <div className="aHead">
                <span>Ping / ICMP</span>
                {link(16, "View attempts")}
              </div>
              {pingRows.length ? (
                list(
                  "Address|Replies|Missed|Excluded|Median|Jitter",
                  pingRows.map((x: any) => [
                    x.ip,
                    x.replies,
                    x.missed,
                    x.excluded,
                    us(x.median_us),
                    us(x.variation_us),
                  ]),
                )
              ) : (
                <p className="aEmpty">
                  {active
                    ? "Waiting for ping results…"
                    : "No ping measurements recorded."}
                </p>
              )}
            </div>
            <div className="aPanel">
              <div className="aHead">Diagnostic findings</div>
              <div className="aPad">{findings}</div>
            </div>
          </div>
        );
      }
    } else if (v === 3 || v === 29) {
      label = "Reference comparison";
      action = area(
        more(),
        a(
          "Run comparison again",
          () => m.start(r),
          busy || active || !r.context.reference,
          true,
        ),
      );
      content =
        r.context.reference && r.reference_comparison?.length ? (
          <Reference report={r} />
        ) : (
          <div className="aEmpty">
            No reference recorded. Use Standard or Deep and enter a second
            hostname using New check.
          </div>
        );
      inspector = (
        <>
          {note(
            "Eligibility",
            "Verified 2xx on a matching adapter and family at a different address. The sites may still share infrastructure.",
          )}

          {note(
            "Timing scope",
            "Timings describe the original requests. First byte already includes connection setup.",
            2,
          )}
          {area(link(20, "HTTP exchange"), link(18, "DNS answers"))}
        </>
      );
      if (v === 3 && r.reference_comparison?.length) {
        const pairs = r.reference_comparison,
          p = pairs.find((x: any) => ip(x.family) === family) || pairs[0];
        const target = web.find((o) => o.id === p.target_id),
          ref = web.find((o) => o.id === p.reference_id);
        const direct = p.label === "Direct replies" && r.state === "complete";
        const lookupTime = (method: string) => {
          const entry = [...dns].reverse().find((o) => o.method === method);
          return entry?.outcome === "observed" ? entry.duration_us : null;
        };
        const timingRows = [
          [
            "DNS lookup",
            lookupTime(
              dns.some((o) => o.method === "dns_retry") ? "dns_retry" : "dns",
            ),
            lookupTime("reference_dns"),
          ],
          ...["tcp_ready_us", "tls_us", "ttfb_us"].map((k, j) => [
            ["TCP readiness", "TLS handshake", "Time to first byte"][j],
            target?.detail[k],
            ref?.detail[k],
          ]),
        ];
        const card = (o: any, side: string, host: string) => {
          const final = p[side + "_final"],
            x = o?.detail;
          return (
            <div className="aPanel">
              <div className="aHead">
                {host}
                <small className="tag">
                  {side === "target" ? "Target" : "Reference"}
                </small>
              </div>
              {list("HTTP exchange|Response", [
                [
                  "Original request · HEAD",
                  p[side + "_original"] ?? p[side + "_response"] ?? "No result",
                ],
                [
                  final?.method
                    ? "Final request · " + final.method
                    : "Final result",
                  [final?.status, final?.text].filter(Boolean).join(" ") ||
                    "Unavailable",
                ],
                ["Address", fmt(o?.remote_ip) + " · " + fmt(o?.adapter)],
                [
                  "Certificate",
                  x?.tls_verified === true
                    ? "Verified"
                    : x?.tls_verified === false
                      ? "Rejected"
                      : "Unavailable",
                ],
              ])}
            </div>
          );
        };
        custom = (
          <div className="aCompare">
            {card(target, "target", r.hostname)}
            {card(ref, "reference", r.context.reference)}
            <div className="aPanel">
              <div className="aHead">
                Request timing
                <small>
                  {direct ? "Target minus reference" : "Raw measurements only"}
                </small>
                {pairs.map((x: any) => (
                  <button
                    key={x.family}
                    aria-pressed={p === x}
                    onClick={() => familySet(ip(x.family))}
                  >
                    {ip(x.family)}
                  </button>
                ))}
              </div>
              <div aria-live="polite" className="aPad">
                <b>{p.title}</b> {p.advice}
              </div>
              {list(
                "Measurement|Target|Reference|Difference",
                timingRows.map(([t, x, y]) => [
                  t,
                  ...[x, y].map((val, j) => (
                    <div className="meter">
                      {direct && x != null && y != null && (
                        <i>
                          <em
                            className={j ? "ref" : ""}
                            style={{
                              width:
                                (100 * (val || 0)) /
                                  Math.max(1, x || 0, y || 0) +
                                "%",
                            }}
                          />
                        </i>
                      )}
                      {us(val)}
                    </div>
                  )),
                  !direct
                    ? "Not comparable"
                    : x == null || y == null
                      ? "—"
                      : (x > y ? "+" : "") + us(x - y),
                ]),
              )}
            </div>
          </div>
        );
      }
    } else if ([14, 15, 49].includes(v)) {
      if (local) {
        const arr =
          v === 14 ? local.devices : v === 15 ? local.gateways : local.paths;
        const x = selected(arr);
        summary = stats(
          ["CPU", fmt(local.cpu, "%")],
          ["Memory", fmt(local.memory, "%")],
          ["Elapsed", fmt(local.elapsed, " s")],
          ["Route", local.changed ? "Changed" : "Stable"],
        );
        content =
          v === 14 ? (
            list(
              "Adapter|Type|Addresses|Link|MTU|Active",
              arr.map((y: any) => [
                y.name,
                y.kind,
                y.ips.join(", "),
                y.speed_mbps ? fmt(y.speed_mbps, " Mbps") : "—",
                y.mtu,
                y.active ? "Yes" : "No",
              ]),
              pick,
            )
          ) : v === 15 ? (
            <>
              {list(
                "Gateway|Interface|Replies|Missed|Excluded|Median",
                arr.map((y: any) => [
                  y.ip,
                  y.adapter,
                  y.replies + " / " + y.planned,
                  y.missed,
                  y.excluded,
                  us(y.median_us),
                ]),
                pick,
              )}
              {list(
                "Family|Source|Gateway|Metric",
                (local.defaults || []).map((y: any) => [
                  ip(y.family),
                  y.source,
                  y.gateway,
                  y.metric,
                ]),
              )}
            </>
          ) : (
            list(
              "Role|Destination|Before|After|HTTPS",
              arr.map((y: any) => [
                y.side,
                y.ip,
                y.before?.adapter,
                y.after?.adapter,
                y.actual,
              ]),
              pick,
            )
          );
        inspector = (
          <>
            {note(local.title, local.notes.join(" "))}
            {v === 14 && x && (
              <>
                {note("DNS servers", x.dns?.join(", ") || "Unavailable", 1)}
                {x.load &&
                  note(
                    "Traffic",
                    x.load.in_mbps +
                      " Mbps down · " +
                      x.load.out_mbps +
                      " Mbps up · " +
                      x.load.errors +
                      " errors · " +
                      x.load.drops +
                      " drops",
                    2,
                  )}
                {note(
                  "Proxy indicators",
                  local.proxy
                    ? "Detected. HTTPS uses direct connections."
                    : "None recorded",
                  3,
                )}
              </>
            )}
            {v === 15 &&
              x?.samples.map((o: any, i: number) =>
                note(
                  "Attempt " + (i + 1),
                  o.reason || (o.below ? "< " + ms(o.below) : us(o.us)),
                  i,
                ),
              )}
            {selectedInfo(arr)}
          </>
        );
      }
    } else if (v === 16 || v === 17) {
      const arr = r.icmp_summary || [];
      const attempts = obs.filter(
        (o) => o.method === "icmp" && o.remote_ip === selected(arr)?.ip,
      );

      if (v === 16) summary = null;
      content =
        v === 16 ? (
          <>
            {attempts.some(
              (o) => o.duration_us != null && o.outcome === "observed",
            ) ? (
              <PingPlot
                attempts={attempts}
                address={selected(arr).ip}
                key={selected(arr).ip}
              />
            ) : (
              <p className="aEmpty">
                {attempts.length
                  ? "No timed replies for this address. See the attempts below."
                  : "No target ping attempts recorded."}
              </p>
            )}
            {list(
              "IP|Replies|Missed|Excluded|Median|Jitter",
              arr.map((x: any) => [
                x.ip,
                x.replies,
                x.missed,
                x.excluded,
                us(x.median_us),
                us(x.variation_us),
              ]),
              pick,
            )}
            {list(
              "Attempt|Address|Round trip|Outcome",
              obs
                .filter(
                  (o) =>
                    o.method.includes("icmp") &&
                    !o.method.includes("gateway") &&
                    (!selected(arr) || o.remote_ip === selected(arr).ip),
                )
                .map((o) => [
                  o.detail.attempt,
                  o.remote_ip,
                  o.detail.below_ms
                    ? "< " + ms(o.detail.below_ms)
                    : us(o.duration_us),
                  title(o.detail.reason || o.outcome),
                ]),
            )}
          </>
        ) : (
          list(
            "Family|Request|Destination|Adapter|Status|TLS|First byte",
            web.map((o) => [
              ip(o.family),
              title(o.method),
              o.remote_ip,
              o.adapter,
              o.detail.status,
              us(o.detail.tls_us),
              us(o.detail.ttfb_us),
            ]),
            pick,
          )
        );
      const x = selected(arr);
      const request = selected(web);
      const side = request?.method.startsWith("reference")
        ? "Reference"
        : "Target";
      const lookup = [...dns]
        .reverse()
        .find((o) =>
          side === "Reference"
            ? o.method === "reference_dns"
            : ["dns", "dns_retry"].includes(o.method),
        );
      const absence = (fam: number) => {
        const answers = lookup?.detail.answers;
        if (
          lookup?.outcome === "observed" &&
          Array.isArray(answers) &&
          !answers.some((addr: string) => addr.includes(":") === (fam === 6))
        )
          return (
            "No " +
            ip(fam) +
            " address returned by the system lookup for this " +
            side.toLowerCase() +
            ". HTTPS was not tested for this family."
          );
        return (
          "No HTTPS result recorded for this " +
          side.toLowerCase() +
          ". Availability is unknown. Check DNS answers and adapter evidence."
        );
      };
      const familyRequests = web.filter(
        (o) => o.method.startsWith("reference") === (side === "Reference"),
      );
      inspector = (
        <>
          {x &&
            v === 16 &&
            note(
              x.ip,
              fmt(x.nonresponse_pct, "%") +
                " nonresponse · " +
                x.pairs +
                " timed pairs · longest missed burst " +
                x.longest_burst,
            )}
          {v === 16 ? (
            note(
              "Interpretation",
              "An unanswered ping alone cannot establish an outage. Errors are excluded from the missed count.",
              1,
            )
          ) : (
            <>
              {request
                ? note(
                    side + " · " + ip(request.family) + " HTTPS",
                    request.detail.status
                      ? "HTTP " +
                          request.detail.status +
                          " received. " +
                          (request.detail.status >= 400
                            ? "The responder returned an error. Check the service and any intermediary."
                            : "This response applies only to the selected request.")
                      : title(request.outcome) +
                          " · " +
                          title(
                            request.detail.reason || "No HTTP status recorded",
                          ),
                  )
                : note("HTTPS", "No HTTPS observations recorded.")}
              {[4, 6]
                .filter((fam) => !familyRequests.some((o) => o.family === fam))
                .map((fam) => note(ip(fam), absence(fam), fam))}
              {link(18, "DNS answers")}
              {link(14, "Adapters")}
            </>
          )}
          {selectedInfo(v === 16 ? arr : web)}
          {link(23, "Compare paths")}
        </>
      );
    } else if ([18, 19, 20, 21].includes(v)) {
      const records = dns.filter(
        (o) =>
          include(o) &&
          matches(o) &&
          (filter === "All" || o.detail.record_type === filter),
      );
      const req = web
        .flatMap((o) => [
          {
            ...o.detail,
            ip: o.remote_ip,
            adapter: o.adapter,
            method: "HEAD",
            role: title(o.method),
            family: o.family,
            step: "Original",
          },
          ...(o.detail.follow_up?.steps || []).map((x: any, j: number) => ({
            ...x,
            step: "Step " + (j + 1),
            family: o.family,
            role: title(o.method),
          })),
        ])
        .filter(include);
      if (v <= 19) {
        // Group positive answer sets only. Failed requests and different host roles stay distinct.
        const groups = new Map<string, any[]>();
        records.forEach((o, i) => {
          const d = o.detail;
          const answers = d.values || d.answers || [];
          const key =
            v === 18 &&
            groupAnswers &&
            o.outcome === "observed" &&
            answers.length &&
            (!d.rcode || d.rcode === "NOERROR")
              ? JSON.stringify([
                  o.method,
                  d.hostname,
                  d.record_type,
                  d.rcode,
                  d.aliases,
                  [...answers].sort(),
                ])
              : String(i);
          const group = groups.get(key) || [];
          group.push(o);
          groups.set(key, group);
        });
        const sets = Array.from(groups.values());
        const chosenRecords = selected(sets) || [];
        const x = chosenRecords[0]?.detail;
        controls = area(
          q,
          <Options
            items={["All", "A", "AAAA", "NS", "SOA", "CAA", "HTTPS"]}
            value={filter}
            set={(x) => {
              limit(x);
              pick(0);
            }}
          />,
        );
        if (v === 18)
          controls = area(
            controls,
            <button
              aria-pressed={groupAnswers}
              onClick={() => {
                setGroupAnswers(!groupAnswers);
                pick(0);
              }}
            >
              Group matching answers
            </button>,
          );
        content = list(
          v === 18
            ? "Type|Response|Answers|TTL|Time"
            : "Resolver|Transport|Type|Result|Time",
          sets.map((group) => {
            const o = group[0],
              y = o.detail;
            return v === 18
              ? [
                  y.record_type || title(o.method),
                  y.rcode || y.reason || o.outcome,
                  (y.values || y.answers || []).join(", "),
                  group.length > 1 ? "See details" : fmt(y.ttl, " s"),
                  group.length > 1
                    ? group.length + " checks"
                    : us(o.duration_us),
                ]
              : [
                  y.resolver || "Windows",
                  y.transport || "System",
                  y.record_type,
                  y.rcode || y.reason || o.outcome,
                  us(o.duration_us),
                ];
          }),
          pick,
        );
        heading = "Answer details";
        inspector = (
          <>
            {x &&
              note(
                x.resolver || "System lookup",
                (x.aliases || []).join(" → ") ||
                  x.reason ||
                  x.rcode ||
                  "Windows resolver",
              )}
            {note(
              "DNSSEC",
              "AD is the resolver’s authentication flag. NetPulse does not independently validate signatures.",
              1,
            )}
            {note(
              "Encrypted checks",
              "Deep uses supported configured resolvers only. Missing records are distinct from timeouts.",
              2,
            )}
            {chosenRecords.length > 1 &&
              list(
                "Resolver|TTL|Time",
                chosenRecords.map((o: any) => [
                  o.detail.resolver || "Windows",
                  fmt(o.detail.ttl, " s"),
                  us(o.duration_us),
                ]),
              )}
            {chosenRecords.map((o: any, i: number) => (
              <Inspect
                key={o.id}
                label={
                  chosenRecords.length === 1
                    ? "Recorded fields"
                    : (o.detail.resolver || "Windows") + " · request " + (i + 1)
                }
                value={o}
              />
            ))}
          </>
        );
      } else if (v === 20) {
        controls = area(familyPick);
        content = list(
          "Request|Step|Method|Address|HTTP|TLS",
          req.map((x) => [
            <>
              {ip(x.family)}
              <small className="rowDetail">
                {x.role.replace("https", "HTTPS")}
              </small>
            </>,
            x.step,
            x.method,
            x.hostname || x.ip,
            x.status || x.reason,
            us(x.tls_us),
          ]),
          pick,
        );
        const exchange = selected(req);
        heading = "Request details";
        inspector = (
          <>
            {exchange &&
              note(
                [exchange.method, exchange.hostname || exchange.ip]
                  .filter(Boolean)
                  .join(" "),
                [exchange.hostname && exchange.ip, exchange.adapter]
                  .filter(Boolean)
                  .join(" · "),
              )}
            {note(
              "Follow-up rules",
              "Follow eligible 301 and 302 redirects. Retry 405 once with a limited GET. Redirect body and query data are not retained.",
            )}
            {selectedInfo(req)}
            {web.map(
              (o, j) =>
                o.detail.follow_up &&
                note(
                  o.remote_ip,
                  "Final response · " +
                    (o.detail.follow_up.final_status ||
                      o.detail.follow_up.stop_reason ||
                      "Unavailable"),
                  j,
                ),
            )}
          </>
        );
      } else {
        content = <Identity report={r} certificatesOnly />;
        inspector = (
          <>
            {note(
              "Certificate evidence",
              "Trust and expiry are independent. Remaining days are shown at check time.",
            )}
            {note(
              "Deep verification",
              "Inspect the second TLS connection, ALPN, protocol, cipher and certificate agreement.",
              1,
            )}
            {obs
              .filter((o) => o.method.endsWith("tls"))
              .map((o) => (
                <Inspect key={o.id} value={o} />
              ))}
          </>
        );
      }
    } else if ([22, 23, 24, 25, 26, 27].includes(v)) {
      if (net) {
        const loc = net.locations || {},
          place = loc[chosen || path?.ip],
          addresses = Object.values(loc).filter(matches) as any[];
        const selectHop = (p: any, j: number) => {
          const h = p.hops.find((x: any) => x.hop === j);
          if (h?.ip) {
            route(paths.indexOf(p));
            locate(h.ip);
          }
        };
        controls =
          v === 26
            ? q
            : area(
                ...paths.map((p: any, j: number) => (
                  <button
                    key={j}
                    aria-pressed={p === path}
                    onClick={() => {
                      route(j);
                      locate("");
                    }}
                  >
                    {p.side} · {ip(p.family)}
                  </button>
                )),
              );
        if (path)
          summary = stats(
            ["Destination", path.ip],
            ["Family", ip(path.family)],
            ["Scope", path.scope],
            ["Distance", fmt(path.distance, " km")],
          );
        if (v === 26)
          content = list(
            "Address|Network|Operator|City|Source",
            addresses.map((p) => [
              p.ip,
              p.asn ? "AS" + p.asn : p.public ? "Unknown" : "Local",
              p.owner,
              p.city,
              p.source,
            ]),
            (j) => {
              pick(j);
              locate(addresses[j].ip);
            },
          );
        else if (path) {
          if (v === 22)
            content = (
              <>
                {list(
                  "Hop|IP address|Replies (ms)|Median|Change|Spread",
                  path.hops.map((h: any) => [
                    h.hop,
                    h.ip || "*",
                    h.samples.join(" / "),
                    ms(h.median),
                    ms(h.delta),
                    ms(h.spread),
                  ]),
                  (j) => {
                    pick(j);
                    locate(path.hops[j].ip || "");
                  },
                )}
                {list(
                  "ASN|Owner|Hops|Median",
                  path.groups.map((y: any) => [
                    "AS" + y.asn,
                    y.owner,
                    y.first + " – " + y.last,
                    ms(y.median),
                  ]),
                  (j) => selectHop(path, path.groups[j].first),
                )}
              </>
            );
          if (v === 23)
            content = <PathHealth path={path} data={net} inspect={selectHop} />;
          if (v === 24)
            content = list(
              "Role|IP|Adapter|Prior check|Visible change",
              paths.map((y: any) => [
                y.side,
                y.ip,
                y.adapter,
                date(y.prior_route?.time || y.history?.time || y.previous_time),
                y.trend ||
                  y.history?.notes?.join(" · ") ||
                  "No matching history",
              ]),
              (j) => {
                route(j);
                locate("");
              },
              pathIndex,
            );
          if (v === 25)
            content = (
              <RouteMap
                worldView
                key={path.ip}
                path={path}
                data={net}
                chosen={chosen || path.ip}
                select={locate}
              />
            );
          if (v === 27)
            content = net.verification?.results?.[path.ip] ? (
              <Verification path={path} data={net} />
            ) : (
              <p className="aEmpty">
                No RIPEstat snapshot recorded. Enable verification before
                starting a new check. {link(44)}
              </p>
            );
        }
        heading = place?.ip || "Network evidence";
        inspector = (
          <>
            {place &&
              note(
                place.owner || "Address details",
                [place.city, place.region, place.country_name, place.confidence]
                  .filter(Boolean)
                  .join(" · ") || "Location unavailable",
              )}
            {path &&
              note(
                path.host,
                path.trace_error ||
                  path.assessment?.title ||
                  path.rise ||
                  "Estimates do not identify the physical route.",
                1,
              )}
            {note(
              "Data sources",
              "DB-IP City " +
                fmt(net.city_date) +
                " · ASN " +
                fmt(net.asn_date) +
                " · Natural Earth" +
                (net.reconstructed ? " · Reconstructed" : "") +
                (net.verification ? " · RIPEstat / MaxMind GeoLite" : ""),
              2,
            )}
            {place && (
              <Inspect label="Address and geolocation fields" value={place} />
            )}
            {path && <Inspect label="Route and ASN fields" value={path} />}
            {area(
              v <= 24 ? link(25, "View route map") : link(22, "View hops"),
              save(true),
            )}
          </>
        );
      }
    } else if (v === 28) {
      if (r.mode === "deep" && r.context.speed_test)
        content = <SpeedPanel report={r} />;
      inspector = (
        <>
          {note(
            "Deep only",
            "A single stream through speed.cloudflare.com measures throughput and loaded delay. Up to 12 MiB plus overhead.",
          )}
          {note(
            "Missing samples",
            "Transfers may be skipped if the time budget is exhausted. Incomplete transfers do not count.",
            1,
          )}
          {link(42, "Test settings")}
        </>
      );
    } else if (v === 30) {
      if (r.context.comparisons?.length) content = m.baseline;
      inspector = (
        <>
          {note(
            "Matching checks",
            "Verified HEAD on the same probe, site, IP, adapter, time zone, mode and status within 30 days.",
          )}
          {note(
            "MAD",
            "Median absolute deviation measures typical variation. A change alone cannot establish a fault.",
            1,
          )}
          {r.context.comparisons?.map((x: any, j: number) => (
            <Inspect key={j} value={x} />
          ))}
        </>
      );
    } else if (v === 31) {
      const x = selected(r.finding);
      const linked = obs.filter((o) =>
        r.finding_evidence.some(
          (l: any) => l.finding_id === x?.id && l.observation_id === o.id,
        ),
      );
      content = (
        <>
          {list(
            "Scope|Assessment|Confidence",
            r.finding.map((y: any) => [y.scope, y.explanation, y.confidence]),
            pick,
          )}
          {list(
            "Linked observation|Address|Outcome|Duration",
            linked.map((o) => [
              title(o.method),
              o.remote_ip,
              o.detail.reason || o.outcome,
              us(o.duration_us),
            ]),
          )}
        </>
      );
      inspector = (
        <>
          {x && note("Next step", x.next_step)}
          {note(
            "Confirmation checks",
            "Standard and Deep retain the initial attempt and eligible retries. Certificate rejection ends that request.",
            1,
          )}
          {linked.map((o) => (
            <Inspect key={o.id} value={o} />
          ))}
          {link(32)}
        </>
      );
    }
  }

  if (g === 0 || g === 2 || [5, 36, 40, 41, 43].includes(v)) {
    summary = fleetStats;
    heading = "Monitoring";
    action = v === 41 || v === 10 || v === 48 ? pause : null;
    inspector = (
      <>
        {note(
          siteName,
          d.paused
            ? "Paused"
            : d.busy
              ? "Waiting for manual check"
              : date(last.ts),
        )}
        {note(
          "Last observation",
          [
            last.ip,
            last.adapter,
            last.status ? "HTTP " + last.status : "No HTTP status",
          ]
            .filter(Boolean)
            .join(" · "),
          1,
        )}
        {note(
          "Learning",
          Math.min(8, last.learned || 0) +
            " of 8 comparable readings. Two consecutive matching samples confirm an incident or recovery.",
          2,
        )}
        {d.active && note(d.active, d.action || last.evidence, 3)}
        {link(35)}
      </>
    );
    if (!d.fleet || d.error)
      content = (
        <p className="aEmpty">
          {!feed
            ? "Loading monitoring…"
            : "Monitoring unavailable. Check storage or refresh."}
          {a("Refresh", revision)}
        </p>
      );
    else if (!sites.length && ![7, 41].includes(v) && g === 0) {
      label = "No monitored sites";
      content = (
        <div className="aPad">
          Add a site to start collecting measurements.{" "}
          {a("Manage targets", () => go(7))}
        </div>
      );
      inspector = note(
        "Saved checks",
        "Previous reports are still available in Reports.",
      );
    } else if (v === 7 || v === 41) {
      label = "Manage monitored sites";
      summary = null;
      controls = (
        <div className="targetControls">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              change("add", pin);
            }}
          >
            <input
              aria-label="Website hostname"
              placeholder="Hostname"
              value={pin}
              onChange={(e) => type(e.target.value)}
            />
            <button className="aPrimary" disabled={working || !pin.trim()}>
              Add site
            </button>
          </form>{" "}
          <form
            key={d.site_limit}
            onSubmit={(e) => {
              e.preventDefault();
              change(
                "limit",
                String(new FormData(e.currentTarget).get("capacity")),
              );
            }}
          >
            <label>
              Site limit (2–32){" "}
              <input
                name="capacity"
                type="number"
                min={2}
                max={32}
                required
                defaultValue={d.site_limit ?? 6}
              />
            </label>
            <button disabled={working}>Save limit</button>
          </form>
        </div>
      );
      content = !sites.length ? (
        <p className="aEmpty">
          No monitored sites. The first site you add becomes primary.
        </p>
      ) : (
        list(
          "Hostname|Role|Last check|Status|Actions",
          sites.map((s: any) => [
            s.host,
            s.host === d.primary
              ? "Primary"
              : s.host === d.reference
                ? "Reference"
                : "Additional",
            date(s.last),
            s.state,
            area(
              a("History", () => {
                choose(s.host);
                go(8);
              }),
              s.host !== d.primary &&
                a("Make primary", () => change("promote", s.host), working),
              a("Remove", () => change("remove", s.host), working),
            ),
          ]),
        )
      );
      inspector = (
        <>
          {note(
            sites.length + " of " + (d.site_limit ?? 6) + " sites",
            "Two sites are checked at a time. Larger lists can take longer than a minute.",
          )}
          {note(
            "Changing the primary",
            "Make primary swaps roles. Removing the primary promotes the reference first, then the next site alphabetically. Removing a site keeps its saved reports.",
            1,
          )}
          {note(
            "60 second target interval",
            "Windows DNS, three pings and one direct HTTPS HEAD per eligible site. Monitoring pauses during checks. Seven days of history are retained.",
            2,
          )}
          {link(11)}
        </>
      );
    } else if ([8, 36, 48].includes(v)) {
      controls = rangeBar;
      summary = stats(
        ["Latest HTTPS", ms(last.web)],
        ["Sample count", d.count],
        ["Window", hours + " h"],
        ["Bucket", hours === 1 ? "Individual" : fmt(d.width / 60000, " min")],
      );
      content = (
        <>
          {v === 48 &&
            area(
              ...["web", "dns", "ping", "loss"].map((k, j) => (
                <button
                  key={k}
                  aria-pressed={metric === k}
                  onClick={() => measure(k)}
                >
                  {["HTTPS", "DNS", "Ping", "Loss"][j]}
                </button>
              )),
            )}
          {v !== 8 &&
            (points.length ? (
              graph(v === 48 ? metric : "web")
            ) : (
              <p className="aEmpty">
                {d.paused
                  ? "Monitoring is paused."
                  : "No readings in this range."}{" "}
                Choose a longer interval to see earlier samples.
              </p>
            ))}
          {v === 48
            ? null
            : list(
                "Time|HTTPS|DNS|Ping|Unanswered",
                points
                  .slice()
                  .reverse()
                  .map((p: any) => [
                    date(p.ts),
                    ms(p.web),
                    ms(p.dns),
                    ms(p.ping),
                    fmt(p.loss, "%"),
                  ]),
              )}
        </>
      );
      heading = "Sample details";
    } else if (v === 10) {
      content = list("Component|State|Last update", [
        [
          "Monitoring",
          d.paused ? "Paused" : d.busy ? "Waiting" : "Running",
          date(d.now),
        ],
        [
          "Last sample",
          last.unknown
            ? "Unknown"
            : d.paused
              ? "Last known"
              : d.active || "Recorded",
          date(last.ts),
        ],
        [
          "Management report",
          d.report_error ? "Save failed" : "Enabled",
          date(f.generated),
        ],
      ]);
    } else if (v === 35) {
      controls = rangeBar;
      content = list(
        "Time|Event|Evidence",
        events.map((x: any) => [date(x.ts), x.event, x.evidence]),
        pick,
      );
      inspector = (
        <>
          {note(
            "Latest 30 events",
            "Two consecutive readings confirm an issue or recovery. A monitoring gap interrupts confirmation.",
          )}
          {selectedInfo(events)}
          {link(43)}
        </>
      );
    } else if (v === 34) {
      const arr = f.recurring || [];
      content = list(
        "Site|Condition|Count|Latest",
        arr.map((x: any) => [x.host, x.issue, x.count, date(x.last)]),
        pick,
      );
      inspector = (
        <>
          {note(
            "Repeated alerts",
            "At least two confirmations in seven days. An interruption can cause a continuing issue to be confirmed again.",
          )}
          {selected(arr) &&
            a("View history", () => {
              choose(selected(arr).host);
              range(168);
              go(35);
            })}
        </>
      );
    } else if (g === 2) {
      const arr = timeline.filter((x: any) =>
        v === 50
          ? x.state === "Recovered"
          : filter === "All" ||
            (filter === "Active" ? x.state === "Open" : x.state !== "Open"),
      );
      const x =
          arr.find(
            (y: any) => y.start === episode && y.host === incidentHost,
          ) ||
          arr.find((y: any) => y.host === site) ||
          arr[0],
        inv = x?.investigation;
      const select = (j: number) => {
        focus(arr[j].start);
        identify(arr[j].host);
        choose(arr[j].host);
      };
      heading = x?.host || "Incident details";
      controls =
        v !== 50
          ? area(
              ...["All", "Active", "Closed"].map((t) => (
                <button
                  key={t}
                  aria-pressed={filter === t}
                  onClick={() => limit(t)}
                >
                  {t}
                </button>
              )),
            )
          : null;
      action =
        x && a("Open diagnostics", () => setHost(x.host), active || busy, true);
      content = list(
        "Start|Site|Condition|State|End",
        arr.map((y: any) => [
          date(y.start),
          y.host,
          y.issue,
          y.state,
          date(y.end),
        ]),
        select,
        arr.indexOf(x),
      );
      inspector = x ? (
        <>
          {note(x.issue, x.evidence || x.state)}
          {inv && (
            <>
              {note(
                inv.title,
                inv.confidence + " confidence · " + inv.owner,
                1,
              )}
              {inv.facts.map((t: string, j: number) => (
                <p key={j}>{t}</p>
              ))}
              {note("Next step", inv.action, 2)}
            </>
          )}
          {note(
            "Episode",
            date(x.start) +
              (x.continued ? " · continued" : "") +
              " → " +
              (x.end ? date(x.end) : x.state),
            3,
          )}
          {area(
            v !== 33 && link(33),
            a("Event history", () => {
              choose(x.host);
              range(24);
              go(35);
            }),
          )}
        </>
      ) : (
        note(
          "No matching incidents",
          "No recorded episode in this 24-hour window. Use alert history for earlier events.",
        )
      );
      if (v === 4)
        custom = (
          <div className="aIncidents">
            <div className="aPanel">
              {controls}
              {!x && (
                <div className="aPad">
                  {note(
                    timeline.length
                      ? "No matches for this filter"
                      : "No incidents recorded",
                    timeline.length
                      ? "Select All to see every incident in this period."
                      : "Alert history includes earlier events.",
                  )}
                  {link(35, "View alert history")}
                </div>
              )}
              {arr.map((y: any, j: number) => (
                <button
                  className="aEpisode"
                  key={j}
                  aria-pressed={x === y}
                  onClick={() => select(j)}
                >
                  <b>{y.issue}</b>
                  <small>
                    {y.host} · {date(y.start)} · {y.state}
                  </small>
                </button>
              ))}
            </div>
            {x && (
              <div className="aPanel">
                <div className="aHead">{heading}</div>
                {sites.find((s: any) => s.host === x.host) && (
                  <Trend
                    s={sites.find((s: any) => s.host === x.host)}
                    stamp={f.generated}
                  />
                )}
                <div className="aPad">{inspector}</div>
              </div>
            )}
          </div>
        );
    } else if (v === 43) {
      content = (
        <div className="aPad">
          {toggle(
            "Windows notifications",
            !!d.notifications,
            (yes) => change("notify", yes ? "on" : "off"),
            working,
          )}
          {note(
            "Incidents and recovery",
            "Include the hostname for confirmed events. Windows settings can hide notifications.",
          )}
          {d.notify_error && <p role="alert">Windows notification failed.</p>}
        </div>
      );
    } else {
      const health = list(
        v === 5
          ? "Site|Health|Incidents"
          : "Site|Healthy|Known|Unknown|Median|Health|Incidents",
        sites.map((s: any) =>
          v === 5
            ? [
                <>
                  {s.host}
                  <small className="rowDetail">Median {ms(s.median)}</small>
                </>,
                <>
                  {score(s.score)}
                  <small className="rowDetail">
                    {s.clean} healthy of {s.known} known · {s.unknown} unknown
                  </small>
                </>,
                s.incidents,
              ]
            : [
                s.host,
                s.clean,
                s.known,
                s.unknown,
                ms(s.median),
                score(s.score),
                s.incidents,
              ],
        ),
        (j) => {
          choose(sites[j].host);
          go(8);
        },
        sites.findIndex((s: any) => s.host === d.host),
      );
      content = (
        <>
          {health}
          {v === 40 && (
            <>
              {list(
                "Incident|Site|State",
                timeline.map((x: any) => [x.issue, x.host, x.state]),
              )}
              {link(34)}
            </>
          )}
        </>
      );
      action = management;
      inspector = (
        <>
          {note(
            "Last 24 hours",
            "Each scored site has equal weight. A healthy sample has a 2xx or 3xx response and no detected issue.",
          )}
          {note(
            "Coverage",
            "Three known samples are required. Unknowns and gaps are excluded. This is not contractual uptime.",
            1,
          )}
          {note(
            "Management report",
            d.report_error
              ? "Automatic write failed. Check the data folder."
              : "The local HTML file updates after monitoring cycles. Review hostnames before sharing.",
            2,
          )}
          {link(33)}
        </>
      );
      if (v === 5)
        custom = (
          <div className="aReports">
            <div className="aPanel">
              <div className="aHead">
                HTTPS response time {link(36, "Performance")}
              </div>
              {rangeBar}
              {points.length ? (
                graph("web")
              ) : (
                <p className="aEmpty">
                  No readings in the selected range. Try a longer interval.
                </p>
              )}
            </div>
            <div className="aPanel coverage">
              <div className="aHead">Health and coverage · 24 hours</div>
              {health}
            </div>
            <div className="aPanel">
              <div className="aHead">
                Recent checks {link(37, "All saved checks")}
              </div>
              {historyRows(m.runs.slice(0, 5), m.openRun)}
            </div>
          </div>
        );
    }
  }
  if ([37, 38, 39].includes(v)) {
    const arr = m.runs.filter(
      (x: any) => matches(x) && (filter === "All" || filter === x.mode),
    );
    summary = null;
    heading = "Selected check";
    action =
      v === 39 ? save(true) : v === 37 ? link(38, "Export selected") : null;
    if (v === 37) {
      controls = area(
        q,
        <Options
          items={["All", "quick", "standard", "deep"]}
          value={filter}
          set={limit}
        />,
        m.cursor && a("Earlier checks", m.more, busy),
      );
      content = historyRows(arr, m.openRun, r?.id);
    } else if (v === 38)
      content = list("Report|Format|Scope|Action", [
        ["Diagnostic evidence", "JSON", "Saved run", save()],
        ["ISP support", "Text", "Network path", save(true)],
        ["Management", "HTML", "Fleet", management],
      ]);
    else
      content = (
        <>
          {list(
            "Destination|Family|Address|Reached|Assessment",
            paths.map((p: any) => [
              p.host,
              ip(p.family),
              p.ip,
              p.reached
                ? "Yes"
                : p.trace_error
                  ? title(p.trace_error)
                  : p.reached === false
                    ? "Unconfirmed"
                    : !p.hops?.length
                      ? "No hop evidence"
                      : "Unconfirmed",
              p.assessment?.title,
            ]),
          )}
          {area(link(22, "View hop details"), link(38, "All exports"))}
        </>
      );
    inspector = (
      <>
        {v === 39
          ? note(
              "Route evidence",
              "An unconfirmed destination does not establish an outage. Inspect hop details for recorded attempts.",
            )
          : note(
              "Report selection",
              r?.context.reference
                ? "Compared with " + r.context.reference
                : "Opening history does not send traffic.",
            )}
        {note(
          "Review before sharing",
          "JSON includes hostnames, addresses and local adapter details. ISP text omits the local address list. Files stay local.",
          1,
        )}
        {area(
          v === 38 ? link(37, "Choose check") : null,
          link(2, "Open selected"),
          r?.context.reference &&
            a("Run comparison again", () => m.start(r), busy || active),
        )}
      </>
    );
  }

  if (v === 42 || v === 44 || v === 45) {
    heading = "Preferences";
    if (v === 42) {
      content = (
        <div className="aPad">
          {toggle(
            "Test speed and stability in Deep mode",
            m.speed,
            m.setSpeed,
            busy || active,
          )}
          {note(
            "Data usage",
            "Cloudflare receives your public IP. Up to 12 MiB plus overhead. Disable on metered connections.",
          )}
          {list("Mode|Pings per IP|Budget", [
            ["Quick", 3, "20 s"],
            ["Standard", 8, "35 s"],
            ["Deep", 20, "75 s"],
          ])}
        </div>
      );
      inspector = (
        <>
          {note(
            "Run options",
            "Select an optional reference in Standard or Deep. Certificate verification is required.",
          )}
          {link(11)}
        </>
      );
    } else if (v === 44) {
      content = (
        <div className="aPad">
          {toggle(
            "Verify online with RIPEstat · this session",
            m.online,
            m.setOnline,
            busy || active,
          )}
          {note(
            "Optional external lookup",
            "Applies to subsequent runs. Sends public destination IPs, derived prefixes and ASNs. Providers see your connection IP. No private addresses, intermediate hops or hostnames. Allow up to 24 extra seconds.",
          )}
          {note(
            "Offline maps",
            "Automatic database updates may transfer tens of megabytes. Measured addresses are not submitted for updates.",
            1,
          )}
        </div>
      );
      inspector = note(
        "Local records",
        "Manual checks stay on this device. Monitoring samples expire after seven days. Open saved reports without new checks.",
      );
    } else {
      action = a("Refresh capabilities", m.init, active || busy);
      content = list("Resource|Provider|Availability|Database build date", [
        ["Ping", "Windows", m.caps?.icmp ? "Available" : "Unavailable", "—"],
        [
          "HTTPS",
          "Windows curl",
          m.caps?.https ? "Available" : "Unavailable",
          "—",
        ],
        ["Map", "Natural Earth", "Bundled", "—"],
        [
          "City",
          "DB-IP",
          net?.city_date ? "Recorded" : "Unknown",
          net?.city_date ?? "—",
        ],
        [
          "ASN",
          "DB-IP",
          net?.asn_date ? "Recorded" : "Unknown",
          net?.asn_date ?? "—",
        ],
        ["Fallback", "IPtoASN", "Local", "—"],
      ]);
      inspector = (
        <>
          {note(
            "Refresh scope",
            "Rechecks local capabilities and reloads the saved check list. Dates come from the selected report. Refresh does not download databases.",
            2,
          )}
          {note("NetPulse", "Windows preview · 1.5.3 · Workspace edition")}
          {note(
            "Sources",
            "DB-IP.com · CC BY 4.0. Natural Earth map. IPtoASN · ODC-PDDL. RIPEstat and MaxMind GeoLite.",
            1,
          )}
        </>
      );
    }
  }
  if (v === 6)
    custom = (
      <div className="aPanel preferences">
        <div className="aSettings">
          <div className="aPad">
            <h2>Appearance</h2>
            <div className="aThemes">
              {["Dark", "Light", "System"].map((t) => (
                <button
                  key={t}
                  aria-pressed={t === m.scheme}
                  onClick={() => m.setScheme(t)}
                >
                  <div className={"tile" + t} />
                  {t}
                </button>
              ))}
            </div>
            {toggle("Compact display density", m.compact, m.setCompact)}
            {toggle("Remember panel sizes", m.remember, m.setRemember)}
            {toggle("Reduce motion", m.motion, m.setMotion)}
            {toggle("Open last workspace on startup", m.restore, m.setRestore)}
            <small>Changes apply immediately on this device.</small>
          </div>
        </div>
      </div>
    );
  const sections: [number, string, number[]][][] = [
    [
      [1, "Live topology", [1]],
      [7, "Targets", [7]],
      [48, "Trends", [48, 8]],
      [9, "Health & coverage", [9]],
      [10, "Monitor status", [10]],
    ],
    [
      [2, "Overview", [2, 12, 13, 46]],
      [14, "Local network", [14, 15, 49]],
      [16, "Connectivity", [16, 17]],
      [18, "DNS", [18, 19]],
      [20, "Web & TLS", [20, 21]],
      [22, "Route", [22, 23, 24]],
      [25, "Geography", [25, 26, 27]],
      [28, "Speed", [28]],
      [3, "Comparison", [3, 29, 30]],
      [31, "Evidence", [31, 32, 47]],
    ],
    [
      [4, "Timeline", [4]],
      [33, "Investigation", [33]],
      [34, "Recurring", [34]],
      [35, "Alert history", [35]],
      [50, "Recovery", [50]],
    ],
    [
      [5, "Overview", [5]],
      [36, "Performance", [36]],
      [37, "Saved checks", [37]],
      [38, "Exports", [38]],
      [39, "ISP report", [39]],
      [40, "Management report", [40]],
    ],
    matching.map((id) => [id, views[id - 1][0], [id]]),
  ];
  const section = sections[g].find((x) => x[2].includes(v));
  const tabs =
    section && section[2].length > 1 && ![2, 12, 13, 46].includes(v) ? (
      <div className="aTabs">
        {section[2]
          .filter((id) => id !== 47)
          .map((id) =>
            tab(
              id,
              id === 16
                ? "Ping / ICMP"
                : id === 3
                  ? "Request timing"
                  : id === 8
                    ? "Samples"
                    : id === 48
                      ? "Metric chart"
                      : views[id - 1][0],
            ),
          )}
      </div>
    ) : null;
  const reportMode = g === 1 && v !== 11 && r;
  if (summary === reportStats || v === 11 || v === 41 || v === 43)
    summary = null;
  if (v === 38 || v === 37 || v === 39) heading = "Report details";
  if (v === 41 && d.fleet) {
    content = list("Setting|Current value", [
      ["Automatic checks", d.paused ? "Paused" : "Enabled"],
      ["Interval", "Every minute while the app is open"],
      ["Retention", "7 days"],
      ["Primary", d.primary],
      ["Reference", d.reference || "None"],
      ["Monitored sites", sites.length],
    ]);
    inspector = (
      <>
        {note(
          "Monitoring schedule",
          "Manual checks take priority. The pause setting is saved when you close the application.",
        )}
        {link(7, "Manage targets")}
      </>
    );
  }
  if (v === 11 || (!r && g === 1)) summary = null;
  if (v === 11 || v === 6 || (!r && g === 1))
    label =
      v === 6
        ? "Personalize NetPulse"
        : r
          ? "Configure a diagnostic check"
          : "Start a diagnostic check";
  if (reportMode) {
    label = r.hostname;
    if (!active && [3, 29].includes(v))
      action = area(
        more(),
        a("New check", () => go(11), busy, true),
      );
    if (v === 3 && r.context.reference)
      controls = area(
        a("Run comparison again", () => m.start(r), busy || active),
      );
  }
  if (g === 3 && [37, 38, 39].includes(v))
    label = r?.hostname || "No saved check";
  if (v === 5) label = "Network activity";
  if (v === 4) label = "Incidents · Last 24 hours";
  if (v === 6) action = a("Close", m.back);
  const savedContext = reportMode || (g === 3 && [37, 38, 39].includes(v) && r);
  const description = savedContext
    ? [r.mode.toUpperCase(), date(r.started_ms), r.state].join("  ·  ")
    : "";
  return (
    <div ref={workspace} className="aBody workspace" data-group={g}>
      <div
        ref={subgroup}
        className="sectionNav"
        role="navigation"
        aria-label={names[g]}
      >
        {sections[g].map(([id, t, ids]) => (
          <button
            key={id}
            aria-current={ids.includes(v) ? "page" : undefined}
            onClick={() => go(id)}
          >
            {t}
          </button>
        ))}
      </div>
      <div className="aBar">
        <h2 title={label}>{label}</h2>
        {description && <small title={description}>{description}</small>}
        <span />
        {active && v !== 11 && a("Stop check", m.cancel, busy, true)}
        {action}
      </div>
      <div className="aFeedback">{message}</div>
      {v === 3 && custom && (
        <div className="comparisonTools">
          {tabs}
          {controls}
        </div>
      )}
      {custom || (
        <div className="aStage" key={v}>
          <div className="aPanel aMain">
            {tabs}
            {summary}
            {controls}
            {content ?? (
              <div className="aEmpty">
                No evidence saved for this view. Run a compatible check to
                collect it.
              </div>
            )}
          </div>
          <div className="aPanel aNotes">
            <div className="aHead">{heading}</div>
            <div className="aPad">{inspector}</div>
          </div>
        </div>
      )}
      {detail && (
        <dialog
          aria-label="Full evidence"
          ref={dialog}
          onClose={() => expand(false)}
        >
          <div className="aHead">
            Full evidence · diagnostic report
            <button aria-label="Close evidence" onClick={() => expand(false)}>
              <X />
            </button>
          </div>
          <div className="aPad">
            {message}
            {m.full}
          </div>
        </dialog>
      )}
    </div>
  );
}
function historyRows(
  arr: any[],
  open: (id: string) => void,
  selectedId?: string,
) {
  return (
    <Grid
      head="Started|Target|Reference|Mode|State|Report"
      select={(j) => open(arr[j].id)}
      index={arr.findIndex((x) => x.id === selectedId)}
      rows={arr.map((x) => [
        date(x.started_ms),
        x.hostname,
        x.reference || "—",
        x.mode,
        x.state,
        <button
          onClick={(e) => {
            e.stopPropagation();
            open(x.id);
          }}
          onKeyDown={(e) => e.stopPropagation()}
        >
          Diagnostics overview <ArrowUpRight />
        </button>,
      ])}
    />
  );
}
