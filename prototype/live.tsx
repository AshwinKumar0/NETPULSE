import { Atlas, views } from "./atlas";
import { Identity, type TLSData, type RecordData } from "./identity";
import { LocalPanel, type LocalData } from "./local";
import { SpeedPanel, type SpeedData } from "./speed";
import { Command } from "./command";
import { Monitoring } from "./watch";
import { Geography, type NetworkData } from "./geography";
import { Reference, type Pair } from "./reference";
import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  LayoutDashboard,
  History,
  FileChartColumn,
  Monitor,
  Sun,
  Moon,
  PanelLeft,
  Play,
  Square,
  Download,
  Globe2,
  Timer,
  RadioTower,
  Server,
  Clock,
  Network,
  ChevronRight,
  ShieldCheck,
  ArrowRight,
  RefreshCw,
} from "lucide-react";

type Hop = {
  hop: number;
  ip: string | null;
  asn?: number;
  owner?: string;
  samples: string[];
};
type Stats = {
  ip: string;
  missed: number;
  replies: number;
  excluded: number;
  longest_burst: number;
  median_us: number | null;
  variation_us: number | null;
  pairs: number;
  nonresponse_pct: number | null;
};
type Summary = {
  reference?: string | null;
  mode: string;
  id: string;
  hostname: string;
  started_ms: number;
  state: string;
};
type Adapter = { name: string; ips: string[]; mtu: number; speed_mbps: number };
type Measurement = {
  count: number;
  current: number;
  median: number;
  delta: number;
  mad: number;
};
type Match = {
  ip: string;
  adapter: string;
  family: number;
  reason?: string;
  samples: { started_ms: number; ttfb_us: number | null }[];
  metrics: Record<string, Measurement>;
};
type Caps = {
  speed_test?: boolean;
  settings?: { certificate_warning_days?: number };
  reference?: string;
  comparisons?: Match[];
  adapters: Adapter[];
  https: boolean;
  icmp: boolean;
};
type Step = TLSData & {
  hostname: string;
  method: string;
  ip: string;
  status?: number | null;
  adapter?: string | null;
  reason?: string | null;
};
type FollowUp = {
  steps: Step[];
  final_status: number | null;
  stop_reason?: string | null;
};
export type Observation = {
  id: string;
  method: string;
  outcome: string;
  family: number | null;
  remote_ip: string | null;
  adapter: string | null;
  duration_us: number | null;
  detail: TLSData &
    RecordData &
    SpeedData & {
      follow_up?: FollowUp;
      hostname?: string;
      hops?: Hop[];
      asn_imported?: string;
      reached?: boolean;
      record_type?: string;
      ttl?: number;
      canonical?: string;
      rcode?: string;
      resolver?: string;
      answers?: string[];
      status?: number;
      tcp_ready_us?: number;
      ttfb_us?: number;
      below_ms?: number;
      reason?: string;
      tls_us?: number;
      tls_verified?: boolean;
      attempt?: number;
    };
};
export type Report = Summary & {
  local?: LocalData;
  network?: NetworkData;
  verifying?: boolean;
  reference_comparison?: Pair[];
  end_reason: string | null;
  observation: Observation[];
  icmp_summary?: Stats[];
  finding: {
    id: string;
    confidence?: string;
    scope: string;
    explanation: string;
    next_step: string;
  }[];
  finding_evidence: { finding_id: string; observation_id: string }[];
  context: Caps;
};
declare global {
  interface Window {
    netPulseStart: (key: string) => void;
    pywebview: {
      api: {
        save_report: (
          id: string,
          token: string,
          support?: boolean,
        ) => Promise<boolean>;
      };
    };
  }
}
let token = "";
async function api(path: string, body?: object) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 10000);
  try {
    const res = await fetch("/api/v1/" + path, {
      signal: controller.signal,
      headers: { "x-netpulse": token, "content-type": "application/json" },
      method: body ? "POST" : "GET",
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json();
    if (!res.ok) throw Error(data.message || "Unable to load the local data.");
    return data;
  } catch (err) {
    if (
      controller.signal.aborted ||
      err instanceof TypeError ||
      err instanceof SyntaxError
    )
      throw Error(
        "NetPulse could not reach the local service. Click Refresh to reconnect or reopen the app.",
      );
    throw err;
  } finally {
    window.clearTimeout(timer);
  }
}
const date = (ms: number) => new Date(ms).toLocaleString();
const timing = (v?: number | null) =>
  v == null
    ? "—"
    : (v / 1000).toLocaleString(undefined, { maximumFractionDigits: 2 }) +
      " ms";
const label = (o: Observation) =>
  o.detail.reason?.replaceAll("_", " ") || o.outcome;

function httpResult(o: Observation, prefix = "") {
  const first = o.detail.status;
  const follow = o.detail.follow_up;
  if (!first) return label(o);
  if (!follow) return prefix + first;
  return (
    prefix +
    first +
    " → " +
    (follow.final_status
      ? prefix + follow.final_status
      : follow.stop_reason?.replaceAll("_", " ") || "No final reply")
  );
}
function Comparisons({ report }: { report: Report }) {
  const retry = report.observation.filter((o) => o.method.endsWith("_retry"));
  const baseline = report.context.comparisons || [];
  return (
    <>
      {retry.length > 0 && (
        <section className="block">
          <h2>Confirmation checks</h2>
          {retry.map((r) => (
            <div className="compareRow" key={r.id}>
              <b>
                {r.method
                  .replace("reference_", "Reference ")
                  .replace("_retry", " retry")
                  .replace("https", "HTTPS")
                  .replace("dns", "DNS")}
              </b>
              <span>
                {r.remote_ip || r.detail.answers?.join(", ") || "System"}
              </span>
              <span>{httpResult(r, "HTTP ")}</span>
              <span>
                {r.method.includes("https")
                  ? "TTFB " + timing(r.detail.ttfb_us)
                  : timing(r.duration_us)}
              </span>
            </div>
          ))}
        </section>
      )}
      {baseline.map((match, index) => {
        const values = match.samples.filter((s) => s.ttfb_us != null);
        const max = Math.max(
          1,
          ...values.map((s) => s.ttfb_us || 0),
          match.metrics.ttfb_us?.current || 0,
        );
        return (
          <section className="block" key={index}>
            <div className="row between">
              <h2>
                Historical baseline{match.family ? " · IPv" + match.family : ""}
              </h2>
              <small>{match.samples.length} prior checks · 30 days</small>
            </div>
            <p>
              {match.ip || "No address"} · {match.adapter || "Unknown adapter"}{" "}
              ·{" "}
              {match.reason ||
                "Same host, address, adapter, mode and HTTP status"}
            </p>
            {Object.keys(match.metrics).length > 0 && (
              <>
                {values.length > 0 && match.metrics.ttfb_us && (
                  <div
                    className="ribbon"
                    aria-label="Time to first byte, oldest to newest"
                  >
                    {values.map((v, i) => (
                      <span
                        key={i}
                        title={date(v.started_ms) + " · " + timing(v.ttfb_us)}
                        style={{
                          height:
                            Math.max(3, ((v.ttfb_us || 0) * 100) / max) + "%",
                        }}
                      />
                    ))}
                    <span
                      title={
                        "Current · " + timing(match.metrics.ttfb_us.current)
                      }
                      style={{
                        height:
                          Math.max(
                            3,
                            (match.metrics.ttfb_us.current * 100) / max,
                          ) + "%",
                      }}
                    />
                    <small>First byte · oldest to current</small>
                  </div>
                )}
                <div className="historyGrid">
                  <small>Phase</small>
                  <small>Current</small>
                  <small>Median</small>
                  <small>Change</small>
                  <small>MAD</small>
                  {Object.entries(match.metrics).map(([k, v]) => (
                    <div key={k}>
                      <b>
                        {k === "tcp_ready_us"
                          ? "TCP ready"
                          : k === "tls_us"
                            ? "TLS"
                            : "First byte"}
                      </b>
                      <span>{timing(v.current)}</span>
                      <span>{timing(v.median)}</span>
                      <span>
                        {v.delta > 0 ? "+" : ""}
                        {timing(v.delta)}
                      </span>
                      <span>{timing(v.mad)}</span>
                    </div>
                  ))}
                </div>
                <p>
                  MAD measures the typical distance from the median. These
                  differences are descriptive and do not trigger alerts.
                </p>
              </>
            )}
          </section>
        );
      })}
    </>
  );
}
function Evidence({ report }: { report: Report }) {
  const records = report.context.settings?.certificate_warning_days
    ? []
    : report.observation.filter((o) => o.method === "dns_record");
  const traces = report.network?.paths.length
    ? []
    : report.observation.filter((o) => o.method === "route");
  return (
    <>
      {report.icmp_summary?.map((s) => {
        const samples = report.observation.filter(
          (o) => o.method === "icmp" && o.remote_ip === s.ip,
        );
        return (
          <section key={s.ip} className="block">
            <div className="row between">
              <h2>Ping / ICMP · Stability</h2>
              <small>{s.ip}</small>
            </div>
            <div className="sampleStrip">
              {samples.map((o, i) => (
                <span
                  key={o.id}
                  className={
                    o.outcome === "observed"
                      ? "hit"
                      : o.detail.reason === "no_reply"
                        ? "miss"
                        : "excluded"
                  }
                  title={"Attempt " + (i + 1) + " · " + label(o)}
                >
                  {o.detail.below_ms
                    ? "‹1"
                    : o.duration_us != null
                      ? o.duration_us / 1000
                      : o.detail.reason === "no_reply"
                        ? "×"
                        : "?"}
                </span>
              ))}
            </div>
            <div className="statGrid">
              {[
                ["Median RTT", timing(s.median_us)],
                ["RTT variation", timing(s.variation_us)],
                [
                  "No reply",
                  s.nonresponse_pct == null ? "—" : s.nonresponse_pct + "%",
                ],
                ["Longest miss streak", s.longest_burst],
                ["Excluded", s.excluded],
              ].map(([k, v]) => (
                <div key={k}>
                  <small>{k}</small>
                  <b>{v}</b>
                </div>
              ))}
            </div>
            <p>
              Samples in ms · × no reply · ? excluded. Variation uses {s.pairs}{" "}
              adjacent reply pairs. ICMP misses alone cannot confirm service
              packet loss.
            </p>
          </section>
        );
      })}
      {records.length > 0 && (
        <section className="tableCard">
          <div className="tableHead">
            <h2>DNS comparison</h2>
            <small>Configured resolvers</small>
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Resolver",
                    "Type",
                    "Response",
                    "Time",
                    "TTL",
                    "Answers",
                  ].map((t) => (
                    <th key={t}>{t}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {records.map(({ detail: d, ...o }) => (
                  <tr key={o.id}>
                    <td>{d.resolver || "—"}</td>
                    <td>{d.record_type || "—"}</td>
                    <td>{d.rcode || d.reason}</td>
                    <td>{timing(o.duration_us)}</td>
                    <td>{d.ttl == null ? "—" : d.ttl + " s"}</td>
                    <td>
                      {d.answers?.map((a) => <div key={a}>{a}</div>)}
                      {d.canonical && d.canonical !== report.hostname + "." && (
                        <small>{d.canonical}</small>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {traces.map((o) => (
        <section key={o.id} className="tableCard">
          <div className="tableHead">
            <h2>Network path · IPv{o.family}</h2>
            <small>
              {o.detail.reached
                ? "Destination replied"
                : o.detail.reason || "Incomplete route"}
            </small>
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {["Hop", "Address", "Replies (ms)", "ASN", "Network"].map(
                    (t) => (
                      <th key={t}>{t}</th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {o.detail.hops?.map((h) => (
                  <tr key={h.hop}>
                    <td>{h.hop}</td>
                    <td>{h.ip || "No reply"}</td>
                    <td>{h.samples.join("   /   ")}</td>
                    <td>{h.asn ? "AS" + h.asn : "—"}</td>
                    <td>{h.owner || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="pathNote">
            IPtoASN · {o.detail.asn_imported || "Mapping unavailable"} · Network
            labels are estimates. A silent hop does not locate a fault.
          </p>
        </section>
      ))}
    </>
  );
}
function App() {
  const [online, setOnline] = useState(false);
  const [speed, setSpeed] = useState(true);
  const [customReference, setReference] = useState<string>();
  const [mode, setMode] = useState("quick");
  const description: Record<string, string> = {
    quick: "3 pings · System DNS",
    standard: "8 pings · A and AAAA via one configured resolver",
    deep: "20 pings · Advanced DNS, TLS and routes · Up to 75 seconds",
  };
  const [view, navigate] = useState(() =>
    localStorage.getItem("restore") === "1"
      ? Number(localStorage.getItem("lastView")) || 1
      : 1,
  );
  const [scheme, setScheme] = useState(
    localStorage.getItem("scheme") || "System",
  );
  const [compact, setCompact] = useState(
      localStorage.getItem("compact") === "1",
    ),
    [motion, setMotion] = useState(localStorage.getItem("motion") === "1"),
    [remember, setRemember] = useState(
      localStorage.getItem("remember") !== "0",
    ),
    [restore, setRestore] = useState(localStorage.getItem("restore") === "1");
  const [os, update] = useState(
    matchMedia("(prefers-color-scheme:light)").matches,
  );
  useEffect(() => {
    const q = matchMedia("(prefers-color-scheme:light)");
    const cb = () => update(q.matches);
    q.addEventListener("change", cb);
    return () => q.removeEventListener("change", cb);
  }, []);
  const light = scheme === "System" ? os : scheme === "Light";
  const [site, choose] = useState(""),
    [directory, showDirectory] = useState(false);
  const trail = useRef<number[]>([]);
  function go(n: number) {
    if (n === 11 && !busy && !active) {
      if (view === 1 && site) input(site);
      else if (views[view - 1][1] === 1 && report && view !== 11)
        input(report.hostname);
    }
    showDirectory(false);
    notice("");
    if (!n) {
      showDirectory(true);
      return;
    }
    if (view !== n) trail.current.push(view);
    navigate(n);
  }
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (
        event.altKey &&
        event.key === "ArrowLeft" &&
        !document.querySelector("dialog[open]")
      ) {
        event.preventDefault();
        if (directory) showDirectory(false);
        else back();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  const workspaceMemory = useRef(new Map<number, any>());
  const back = () => {
    showDirectory(false);
    navigate(trail.current.pop() || 1);
  };
  useEffect(() => {
    for (const [k, v] of Object.entries({
      scheme,
      compact: +compact,
      motion: +motion,
      remember: +remember,
      restore: +restore,
      lastView: view,
    }))
      localStorage.setItem(k, String(v));
  }, [scheme, compact, motion, remember, restore, view]);
  useEffect(() => {
    const save = () =>
      api("appearance", {
        scheme,
        compact,
        motion,
        restore,
        remember,
        lastView: view,
        split: remember
          ? JSON.parse(localStorage.getItem("netpulse.split") || "null")
          : null,
      }).catch(() => error("Unable to save display preferences."));
    const timer = setTimeout(save, 180);
    window.addEventListener("netpulse-resize", save);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("netpulse-resize", save);
    };
  }, [scheme, compact, restore, remember, motion, view]);
  const launched = useRef<string | undefined>(undefined);
  const [newCheck, setNewCheck] = useState(false);
  const modal = useRef<HTMLDialogElement>(null);
  const draft = useRef<null | {
    host: string;
    mode: string;
    reference?: string;
    speed: boolean;
    online: boolean;
  }>(null);
  function openCheck() {
    if (active || busy) return;
    draft.current = { host, mode, reference: customReference, speed, online };
    input("");
    setMode("quick");
    setReference(undefined);
    error("");
    setNewCheck(true);
  }
  function dismiss() {
    if (busy) return;
    const previous = draft.current;
    if (previous) {
      input(previous.host);
      setMode(previous.mode);
      setReference(previous.reference);
      setSpeed(previous.speed);
      setOnline(previous.online);
    }
    setNewCheck(false);
    error("");
  }
  useEffect(() => {
    if (newCheck) {
      modal.current?.showModal();
      hostField.current?.focus();
    }
  }, [newCheck]);
  const [host, input] = useState("example.com");
  function hostname(raw: string) {
    const value = raw.trim();
    if (!value) return "";
    if (!/[/:?#@]/.test(value)) return value;
    if (value.startsWith("/") || value.includes("\\")) return "";
    try {
      const u = new URL(
        /^https?:\/\//i.test(value) ? value : "https://" + value,
      );
      if (
        !/^https?:$/.test(u.protocol) ||
        u.username ||
        u.password ||
        u.port ||
        !u.hostname ||
        /\s/.test(value) ||
        (value.includes("://") && !/^https?:\/\//i.test(value))
      )
        return "";
      return u.hostname;
    } catch {
      return "";
    }
  }
  const reference =
    customReference ??
    (mode === "deep"
      ? hostname(host).toLowerCase().replace(/\.$/, "") === "example.org"
        ? "example.com"
        : "example.org"
      : "");
  const hostField = useRef<HTMLInputElement>(null);
  const [caps, setCaps] = useState<Caps>(),
    [runs, history] = useState<Summary[]>([]),
    [cursor, setCursor] = useState("");
  const [report, select] = useState<Report>(),
    [busy, working] = useState(false),
    [err, error] = useState(""),
    [saved, notice] = useState("");
  const active = report?.state === "running";
  const current = useRef(0);
  async function safe(action: () => Promise<void>) {
    if (busy) return;
    working(true);
    error("");
    notice("");
    try {
      await action();
    } catch (e) {
      error(
        e instanceof Error
          ? e.message
          : "Operation failed. Check your data folder.",
      );
    } finally {
      working(false);
    }
  }
  async function list(before = "") {
    const data = await api("runs" + (before ? "?before=" + before : ""));
    history((prev) => (before ? [...prev, ...data.items] : data.items));
    setCursor(data.next_cursor);
    return data.items as Summary[];
  }
  async function load(id: string) {
    const seq = ++current.current;
    const data = (await api("runs/" + id)) as Report;
    if (current.current !== seq) return;
    select(data);
    if (
      data.state !== "running" &&
      !runs.some((x) => x.id === id && x.state === data.state)
    )
      await list();
  }
  function init() {
    safe(async () => {
      setCaps(await api("capabilities"));
      const items = await list();
      if (items.length && !report) await load(items[0].id);
    });
  }
  useEffect(init, []);
  useEffect(() => {
    if (!active || !report) return;
    let stopped = false,
      t = 0;
    async function refresh() {
      try {
        await load(report!.id);
        if (!stopped) error("");
      } catch {
        if (!stopped) error("Refreshing saved evidence…");
      }
      if (!stopped) t = window.setTimeout(refresh, 650);
    }
    t = window.setTimeout(refresh, 500);
    return () => {
      stopped = true;
      clearTimeout(t);
    };
  }, [report?.id, active]);
  function start(previous?: Report) {
    if (previous) {
      if (busy || active) return;
      const {
        hostname,
        mode,
        context: { reference },
      } = previous;
      input(hostname);
      setMode(mode);
      setReference(reference || "");
      safe(async () => {
        const { id } = await api("runs", {
          hostname,
          mode,
          reference,
          speed_test: speed && previous.context.speed_test === true,
          verify_online: online,
        });
        await load(id);
        launched.current = id;
        go(12);
      });
      return;
    }
    if (busy || active) return;
    if (!host.trim()) {
      error(
        "Enter a hostname in the target field, such as example.com, then click Run check.",
      );
      notice("");
      hostField.current?.focus();
      return;
    }
    const target = hostname(host),
      ref = mode === "quick" ? "" : hostname(reference);
    if (!target || (mode !== "quick" && reference.trim() && !ref)) {
      error(
        "Enter a hostname or HTTP(S) URL without credentials or a custom port.",
      );
      return;
    }
    submitCheck(target, mode, ref, newCheck);
  }
  function submitCheck(
    target: string,
    scanMode: string,
    ref: string,
    keep: boolean,
  ) {
    if (active || busy) return;
    safe(async () => {
      const { id } = await api("runs", {
        hostname: target,
        mode: scanMode,
        reference: ref || undefined,
        keep_targets: keep,
        speed_test: scanMode === "deep" && speed,
        verify_online: scanMode === "quick" && keep ? false : online,
      });
      await load(id);
      input(target);
      setNewCheck(false);
      launched.current = id;
      go(12);
    });
  }
  useEffect(() => {
    if (report && launched.current === report.id && !active && !busy) {
      launched.current = undefined;
      if (view === 12) navigate(2);
    }
  }, [view, report?.id, active, busy]);
  function cancel() {
    safe(async () => {
      current.current++;
      const result = await api("runs/" + report!.id + "/cancel", {});
      current.current++;
      select(result);
      await list();
    });
  }
  function download(id: string, support = false) {
    safe(async () => {
      if (await window.pywebview.api.save_report(id, token, support))
        notice(
          id === "management"
            ? "Management report saved locally."
            : support
              ? "ISP report saved locally."
              : "JSON saved locally.",
        );
    });
  }
  const obs = report?.observation || [],
    dns =
      obs.find((o) => o.method === "dns_retry") ||
      obs.find((o) => o.method === "dns");
  const pings = obs.filter((o) => o.method === "icmp"),
    replies = pings.filter((o) => o.outcome === "observed");
  const web = obs
    .filter((o) => o.method === "https")
    .map(
      (first) =>
        obs.find(
          (o) => o.method === "https_retry" && o.remote_ip === first.remote_ip,
        ) || first,
    )
    .sort((a, b) => (a.family ?? 0) - (b.family ?? 0));
  const groups = [4, 6].filter((f) => obs.some((o) => o.family === f));
  const metrics = [
    [
      dns?.method === "dns_retry" ? "DNS retry" : "System DNS",
      timing(dns?.duration_us),
      Globe2,
      "cyan",
    ],
    [
      "ICMP replies",
      pings.length ? replies.length + " / " + pings.length : "—",
      RadioTower,
      "purple",
    ],
    [
      web.some((w) => w.detail.follow_up)
        ? "HTTP first → final"
        : web.some((w) => w.method === "https_retry")
          ? "Final HTTPS status"
          : "HTTPS status",
      web.map((w) => httpResult(w)).join(" · ") || "—",
      ShieldCheck,
      "green",
    ],
    [
      "First byte",
      web.map((w) => timing(w.detail.ttfb_us)).join(" · ") || "—",
      Timer,
      "amber",
    ],
  ] as const;
  const exportButton = (r: Summary) => (
    <button
      className="outline"
      disabled={busy || r.state === "running"}
      onClick={() => download(r.id)}
    >
      <Download />
      Export JSON
    </button>
  );
  const launcher = (
    <section className="launcher">
      <form
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          start();
        }}
      >
        <select
          value={mode}
          disabled={busy || active}
          aria-label="Diagnostic mode"
          onChange={(e) => setMode(e.target.value)}
        >
          <option value="quick">Quick</option>
          <option value="standard">Standard</option>
          <option value="deep">Deep</option>
        </select>
        <label className="hostField">
          <Globe2 />
          <span>Website URL or hostname</span>
          <input
            ref={hostField}
            aria-label="Hostname"
            placeholder="Enter a hostname"
            autoComplete="off"
            spellCheck="false"
            required
            value={host}
            disabled={active || busy}
            onFocus={(e) => e.target.select()}
            onChange={(e) => {
              input(e.target.value);
              error("");
            }}
          />
        </label>
        {active ? (
          <button
            key="stop"
            type="button"
            className="outline"
            onClick={cancel}
            disabled={busy}
          >
            <Square />
            Stop
          </button>
        ) : (
          <button key="start" type="submit" className="primary" disabled={busy}>
            <Play />
            {busy ? "Please wait…" : "Run check"}
          </button>
        )}
      </form>
      <p className="urlScope">
        Checks HTTPS on {hostname(host) || "the entered host"} at /. Paths,
        queries and fragments are ignored.
      </p>
      {mode !== "quick" && (
        <label className="referenceInput">
          Compare with{" "}
          <input
            aria-label="Optional reference"
            placeholder="Optional reference hostname"
            spellCheck="false"
            disabled={active || busy}
            value={reference}
            onChange={(e) => setReference(e.target.value)}
          />
          <small>
            {mode === "deep"
              ? "Deep checks DNS, HTTPS, TLS, pings and the route to this site. Clear to skip."
              : "Use a second site you expect to work. NetPulse checks its DNS and HTTPS response."}
          </small>
        </label>
      )}
      {mode === "deep" && (
        <label className="verifyBox">
          <input
            type="checkbox"
            checked={speed}
            disabled={active || busy}
            onChange={(e) => setSpeed(e.target.checked)}
          />
          <span>
            Test speed and stability{" "}
            <small>
              Up to 12 MiB of test data with speed.cloudflare.com · 20 seconds
              within Deep · Clear to save data.
            </small>
          </span>
        </label>
      )}
      <details className="checkOptions">
        <summary>
          Check details · {online ? "RIPEstat enabled" : "Offline IP lookup"}
        </summary>
        <label className="verifyBox">
          <input
            type="checkbox"
            checked={online}
            onChange={(e) => setOnline(e.target.checked)}
            disabled={busy || active}
          />
          <span>
            Verify online with RIPEstat{" "}
            <small>
              Optional for this session · Shares public destination IPs for
              location, routing and RPKI checks. Adds up to 24 seconds.
            </small>
          </span>
        </label>
        <p>
          {newCheck
            ? "This one-time check keeps monitored targets unchanged."
            : "Monitoring follows the target and reference you submit. Pinned sites stay active."}
        </p>
        <p>
          {description[mode]} · Local gateway · TLS certificates · Direct HTTPS
          · Follows 301 and 302 redirects · Retries 405 with GET
        </p>
      </details>
    </section>
  );
  const full = report && (
    <>
      <div className="title">
        <div>
          <small>{active ? "CHECK IN PROGRESS" : "SAVED CHECK"}</small>
          <h2 className="targetName">
            {report.hostname} <span className="badge">{report.state}</span>
          </h2>
          <p>
            {date(report.started_ms)} ·{" "}
            {web.length > 1 ? "IPv4 then IPv6 · " : ""}
            {report.mode.toUpperCase()} {report.end_reason || ""}
          </p>
        </div>
        {!active && (
          <div className="reportActions">
            {report.context.reference && (
              <button
                className="outline replay"
                disabled={busy}
                onClick={() => start(report)}
              >
                <RefreshCw />
                Run comparison again
                {report.context.speed_test && speed ? " · up to 12 MiB" : ""}
              </button>
            )}
            {exportButton(report)}
          </div>
        )}
      </div>
      {active && (
        <>
          {report.verifying && (
            <p role="status">Checking public destinations with RIPEstat…</p>
          )}
          <progress aria-label="Collecting evidence" />
        </>
      )}
      {report.context.reference ? (
        <Reference report={report} />
      ) : (
        <div className="metrics">
          {metrics.map(([name, val, Icon, c]) => (
            <section className={"metric " + c} key={name}>
              <div className="metricLabel">
                <Icon />
                {name}
              </div>
              <strong>{val}</strong>
            </section>
          ))}
        </div>
      )}
      {report.mode === "deep" && <SpeedPanel report={report} />}
      {report.local && (
        <LocalPanel
          key={"lan-" + report.id}
          data={report.local}
          report={report}
        />
      )}
      {report.state !== "running" &&
        report.context.settings?.certificate_warning_days && (
          <Identity report={report} />
        )}
      {report.network && (
        <Geography
          data={report.network}
          key={"map-" + report.id}
          deep={report.mode === "deep"}
          support={() => download(report.id, true)}
          busy={busy}
        />
      )}
      <section className="block">
        <h2>Diagnostic findings</h2>
        {dns && (
          <p>
            {dns.detail.answers?.length
              ? "Resolved addresses · " + dns.detail.answers.join(", ")
              : "System DNS · " + label(dns)}
          </p>
        )}
        {report.finding
          .filter((f) => f.scope !== "Reference")
          .map((f) => {
            const linked = obs.filter((o) =>
              report.finding_evidence.some(
                (l) => l.finding_id === f.id && l.observation_id === o.id,
              ),
            );
            const h =
              linked.find((o) => o.method === "https_retry") ||
              linked.find((o) => o.method === "https");
            return (
              <div key={f.id} className="finding">
                {f.confidence && (
                  <small className="assessment">
                    {f.scope} · {f.confidence} confidence
                  </small>
                )}
                <b>
                  {h?.family ? "IPv" + h.family + " · " : ""}
                  {h?.method === "https_retry" && f.scope === "HTTPS access"
                    ? "Retry · "
                    : ""}
                  {f.explanation}
                </b>{" "}
                {f.next_step}
                {linked.length > 0 && (
                  <details>
                    <summary>Evidence ({linked.length})</summary>
                    {linked.map((o) => (
                      <small key={o.id}>
                        {o.method.replaceAll("_", " ")} ·{" "}
                        {o.remote_ip || o.detail.resolver || "System"} ·{" "}
                        {httpResult(o, "HTTP ")} · {timing(o.duration_us)}
                      </small>
                    ))}
                  </details>
                )}
              </div>
            );
          })}
        {!report.finding.length && (
          <p>
            {active
              ? "Collecting observations…"
              : "No HTTPS assessment available for this run."}
          </p>
        )}
        {pings.length > replies.length && (
          <p>
            Some ping attempts have no confirmed reply. This alone cannot
            establish an outage.
          </p>
        )}
      </section>
      <Comparisons report={report} />
      <Evidence report={report} />
      <details
        className="tableCard rawEvidence"
        key={report.id}
        open={!report.context.reference}
      >
        <summary>
          Technical measurements{" "}
          <small>
            {
              obs.filter(
                (o) =>
                  ![
                    "route",
                    "reference_route",
                    "dns_record",
                    "tls",
                    "reference_tls",
                    "gateway_icmp",
                    "local_route",
                    "local_start",
                    "local_end",
                  ].includes(o.method),
              ).length
            }
          </small>
          <small>{groups.map((f) => "IPv" + f).join(" · ")}</small>
        </summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["Method", "Address", "Outcome", "Duration", "Details"].map(
                  (v) => (
                    <th key={v}>{v}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {obs
                .filter(
                  (o) =>
                    ![
                      "route",
                      "reference_route",
                      "dns_record",
                      "tls",
                      "reference_tls",
                      "gateway_icmp",
                      "local_route",
                      "local_start",
                      "local_end",
                    ].includes(o.method),
                )
                .map((o) => (
                  <tr key={o.id}>
                    <td>
                      {o.method.toUpperCase().replaceAll("_", " ")}{" "}
                      {o.detail.attempt}
                    </td>
                    <td>{o.remote_ip || "System"}</td>
                    <td>{httpResult(o, "HTTP ")}</td>
                    <td>
                      {o.detail.below_ms
                        ? "<" + o.detail.below_ms + " ms"
                        : timing(o.duration_us)}
                    </td>
                    <td>
                      {o.method.includes("https")
                        ? "TLS " +
                          timing(o.detail.tls_us) +
                          " · TTFB " +
                          timing(o.detail.ttfb_us) +
                          (o.adapter ? " · " + o.adapter : "")
                        : o.method.includes("dns")
                          ? (o.detail.answers?.length ?? 0) + " answers"
                          : "Echo"}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
  const openRun = (id: string) => {
    if (!active && !busy)
      safe(async () => {
        await load(id);
        go(2);
      });
  };
  const quick = (h: string) => {
    if (active || busy) return;
    input(h);
    setMode("quick");
    setReference("");
    submitCheck(h, "quick", "", true);
  };
  useEffect(() => {
    if (!saved) return;
    const timer = setTimeout(() => notice(""), 4200);
    return () => clearTimeout(timer);
  }, [saved]);
  const model = {
    memory: workspaceMemory.current,
    view,
    go,
    back,
    directory,
    showDirectory,
    site,
    choose,
    api,
    report,
    busy,
    active,
    err,
    saved,
    init,
    launcher,
    full,
    openRun,
    runs,
    cursor,
    more: () =>
      safe(async () => {
        await list(cursor);
      }),
    download,
    host,
    input,
    mode,
    setMode,
    reference,
    setReference,
    online,
    setOnline,
    speed,
    setSpeed,
    caps,
    start,
    cancel,
    scheme,
    setScheme,
    compact,
    setCompact,
    motion,
    setMotion,
    remember,
    setRemember,
    restore,
    setRestore,
    openHistory: () => go(37),
    baseline: report && <Comparisons report={report} />,
    ping: report && <Evidence report={report} />,
  };
  return (
    <div
      className={
        "shell live atlas " +
        (light ? "light " : "") +
        (compact ? "compact " : "") +
        (motion ? "still" : "")
      }
    >
      <Command
        api={api}
        go={go}
        group={views[view - 1]?.[1] ?? 0}
        open={go}
        light={light}
        theme={(v) => setScheme(v ? "Light" : "Dark")}
        run={quick}
        newCheck={openCheck}
        checking={busy || active}
        site={site}
        choose={choose}
        remember={remember}
        overlay={false}
      >
        {view !== 1 || directory
          ? (snapshot: unknown) => <Atlas {...model} snapshot={snapshot} />
          : null}
      </Command>
      <div className="cc dialogTheme">
        {view === 1 && !directory && !newCheck && err && (
          <div className="checkError" role="alert">
            {err}
            <button onClick={() => error("")}>Dismiss</button>
          </div>
        )}
        {newCheck && (
          <dialog
            className="checkDialog"
            ref={modal}
            aria-labelledby="newTitle"
            onCancel={(e) => {
              e.preventDefault();
              dismiss();
            }}
          >
            <div className="aHead">
              <h2 id="newTitle">New check</h2>
              <button disabled={busy} onClick={dismiss}>
                Cancel
              </button>
            </div>
            <p>One-time check · Monitored websites stay unchanged.</p>
            {launcher}
            {err && <p role="alert">{err}</p>}
          </dialog>
        )}
      </div>
    </div>
  );
}
window.netPulseStart = async (key) => {
  token = key;
  try {
    const prefs = await api("appearance");
    if (prefs.scheme) {
      for (const [k, v] of Object.entries(prefs)) {
        if (k === "split") {
          if (Array.isArray(v) && v.length === 3)
            localStorage.setItem("netpulse.split", JSON.stringify(v));
        } else
          localStorage.setItem(
            k,
            typeof v === "boolean" ? String(+v) : String(v),
          );
      }
    }
  } catch {
    /* Keep the UI available if preferences cannot be read. */
  }
  createRoot(document.getElementById("root")!).render(<App />);
};
