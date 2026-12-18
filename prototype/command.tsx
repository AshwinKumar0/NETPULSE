import { Settings, LayoutGrid, Maximize, Minimize } from "lucide-react";
import {
  useLayoutEffect,
  Fragment,
  type ReactNode,
  useEffect,
  useState,
  useRef,
} from "react";
import { Move, Sun, Moon, Minus, Plus } from "lucide-react";

function DashboardScroll({ children }: { children: ReactNode }) {
  return <div className="dashboardScroll">{children}</div>;
}

type Site = {
  host: string;
  state: string;
  last: number;
  status?: number;
  active?: string;
  trend: (number | null)[];
  reading: {
    source?: string;
    gateway?: string;
    interface?: string;
    adapter?: string;
    ip?: string;
    asn?: number;
    issue?: string;
    baseline?: number;
    web?: number;
    loss?: number;
    dns?: number;
    tcp?: number;
    tls?: number;
    first?: number;
    ping?: number;
  };
};
type Feed = {
  paused: boolean;
  busy: boolean;
  error: boolean;
  fleet: {
    open: number;
    generated: number;
    sites: Site[];
    events: {
      host: string;
      time: number;
      message: string;
      evidence?: string;
      warning: boolean;
    }[];
  };
};
const time = (ts: number) =>
  ts ? new Date(ts).toLocaleTimeString("en-GB") : "—";
const ms = (n?: number | null) =>
  n == null
    ? "—"
    : n.toLocaleString(undefined, { maximumFractionDigits: 1 }) + " ms";
const warn = (s: Site) => !!(s.active || s.reading.issue);

const zone =
  new Intl.DateTimeFormat("en-IN", { timeZoneName: "short" })
    .formatToParts(new Date())
    .find((v) => v.type === "timeZoneName")?.value || "";
const count = (v: number) => String(v).padStart(2, "0");
function Clock() {
  const [now, set] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => set(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <time>
      {time(now)} {zone}
    </time>
  );
}
export function Chart({
  s,
  mini = false,
  stamp,
}: {
  s: Site;
  mini?: boolean;
  stamp?: number;
}) {
  const [pos, hover] = useState<number>();
  const values = s.trend.filter((n): n is number => n != null),
    base = s.reading.baseline;
  const step = Math.ceil(Math.max(1, ...values, base ?? 0) / 6),
    top = step * 7;
  const x = (i: number) => 5 + (i * 490) / 29,
    y = (n: number) => 115 - (107 * n) / top;
  const line = s.trend
    .map((n, i) =>
      n == null ? "" : (s.trend[i - 1] == null ? "M" : "L") + x(i) + " " + y(n),
    )
    .join(" ");
  return (
    <div className={mini ? "ccMini" : "ccPlot"}>
      {!mini && (
        <div className="ccLine">
          <b>Latency (last 30 minutes)</b>
          <small>
            Avg{" "}
            {ms(
              values.length
                ? values.reduce((a, b) => a + b, 0) / values.length
                : null,
            )}{" "}
            · Max {ms(values.length ? Math.max(...values) : null)}
          </small>
        </div>
      )}
      {!mini && (
        <div className="ccAxis">
          {Array.from({ length: 8 }, (_, i) => (
            <small key={i}>{ms((7 - i) * step)}</small>
          ))}
        </div>
      )}
      <svg
        viewBox="0 0 500 124"
        preserveAspectRatio="none"
        role="img"
        aria-label="30 minute HTTPS response times"
        tabIndex={mini ? undefined : 0}
        onPointerMove={(e) => {
          if (!mini) {
            const b = e.currentTarget.getBoundingClientRect();
            hover(
              Math.max(
                0,
                Math.min(
                  29,
                  Math.round(
                    ((((e.clientX - b.left) / b.width) * 500 - 5) * 29) / 490,
                  ),
                ),
              ),
            );
          }
        }}
        onPointerLeave={() => hover(undefined)}
        onFocus={() => hover(29)}
        onBlur={() => hover(undefined)}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
            e.preventDefault();
            hover(
              Math.max(
                0,
                Math.min(29, (pos ?? 29) + (e.key === "ArrowLeft" ? -1 : 1)),
              ),
            );
          }
        }}
      >
        {!mini &&
          Array.from({ length: 8 }, (_, i) => y(step * i)).map((v) => (
            <path key={v} d={"M0 " + v + "H500"} stroke="var(--line)" />
          ))}
        {!mini && base != null && (
          <path
            d={"M0 " + y(base) + "H500"}
            stroke="var(--muted)"
            strokeDasharray="5 5"
          />
        )}
        <path
          d={line}
          fill="none"
          stroke={"var(--trace)"}
          vectorEffect="non-scaling-stroke"
          strokeWidth="1.6"
        />
        {warn(s) && s.trend[28] != null && s.trend[29] != null && (
          <path
            d={
              "M" +
              x(28) +
              " " +
              y(s.trend[28]) +
              "L" +
              x(29) +
              " " +
              y(s.trend[29])
            }
            stroke="var(--orange)"
            strokeWidth={mini ? 4 : 2.5}
          />
        )}
        {s.trend.map(
          (n, i) =>
            n != null &&
            (i === pos ||
              (i === 29 && !mini) ||
              (s.trend[i - 1] == null && s.trend[i + 1] == null)) && (
              <circle
                key={i}
                cx={x(i)}
                cy={y(n)}
                r={mini ? 5 : pos === i || i === 29 ? 4 : 2}
                fill={warn(s) && i === 29 ? "var(--warn)" : "var(--accent)"}
              />
            ),
        )}
        {pos != null && !mini && (
          <path d={"M" + x(pos) + " 0v124"} stroke="var(--muted)" />
        )}
      </svg>
      {!mini && (
        <div className="ccTicks">
          {Array.from({ length: 11 }, (_, i) => (
            <small key={i}>
              {time(
                (stamp || Date.now()) - (29 - Math.round(i * 2.9)) * 60000,
              ).slice(0, 5)}
            </small>
          ))}
        </div>
      )}
      {!mini && (
        <small
          className="ccHint"
          style={{
            bottom:
              pos != null || !base
                ? "24px"
                : 24 + Math.min(90, (base / top) * 107) + "px",
          }}
        >
          {pos != null
            ? 29 - pos + " min ago · " + ms(s.trend[pos])
            : values.length
              ? base
                ? "Baseline " + ms(base)
                : ""
              : "Awaiting timed samples"}
        </small>
      )}
    </div>
  );
}

function MapView({
  sites,
  s,
  pick,
  live,
}: {
  sites: Site[];
  s: Site;
  pick: (h: string) => void;
  live: boolean;
}) {
  const [zoom, set] = useState(1),
    [note, inspect] = useState("");
  const viewport = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  const [expanded, expand] = useState(false);
  const [size, resize] = useState({ width: 0, height: 0 });
  const drag = useRef<{
    x: number;
    y: number;
    left: number;
    top: number;
  } | null>(null);
  const moved = useRef(false);
  const anchor = useRef<{
    x: number;
    y: number;
    left: number;
    top: number;
  } | null>(null);
  function zoomTo(n: number) {
    const el = viewport.current;
    if (!el) return;
    const next = Math.min(3, Math.max(0.25, n));
    const px = el.clientWidth / 2,
      py = el.clientHeight / 2;
    anchor.current = {
      x: px,
      y: py,
      left: (el.scrollLeft + px) / zoom,
      top: (el.scrollTop + py) / zoom,
    };
    set(next);
  }
  useLayoutEffect(() => {
    const el = viewport.current,
      a = anchor.current;
    if (el && a) {
      el.scrollLeft = a.left * zoom - a.x;
      el.scrollTop = a.top * zoom - a.y;
      anchor.current = null;
    }
  }, [zoom]);
  useEffect(() => {
    const el = viewport.current!;
    const observer = new ResizeObserver(() =>
      resize({ width: el.clientWidth, height: el.clientHeight }),
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    const cancel = (e: KeyboardEvent) => {
      if (e.key === "Escape") expand(false);
    };
    const sync = () => expand(document.fullscreenElement === panel.current);
    document.addEventListener("fullscreenchange", sync);
    document.addEventListener("keydown", cancel);
    return () => {
      document.removeEventListener("fullscreenchange", sync);
      document.removeEventListener("keydown", cancel);
    };
  }, []);
  async function fullscreen() {
    if (expanded) {
      if (document.fullscreenElement) await document.exitFullscreen();
      expand(false);
    } else {
      expand(true);
      try {
        await panel.current?.requestFullscreen();
      } catch {
        /* The Windows webview can use the fixed panel. */
      }
      viewport.current?.focus();
    }
  }
  const r = s.reading;
  const group = (a: Site) =>
    a.reading.gateway || a.reading.adapter || a.reading.interface || "Unknown";
  const lane = (a: Site) => group(a) + "/" + (a.reading.asn || "?");
  const gates = [...new Set(sites.map(group))],
    nets = [...new Set(sites.map(lane))];
  const h = Math.max(
    304,
    sites.length * 80,
    gates.length * 116,
    nets.length * 116,
  );
  const y = (i: number, n: number) =>
    n === 1
      ? h / 2 - 8
      : n <= 4 && h === 304
        ? (h * (i + 0.5)) / n - 8
        : 40 + (h - 102) * (i / (n - 1));
  const laneY = (i: number, n: number) =>
    n === 1
      ? h / 2 - 8
      : n === 2
        ? h / 4 - 8 + (i * h) / 2
        : 34 + ((h - 116) * i) / (n - 1);
  const nodes = sites.map((a, i) => [
    h / 2 - 8,
    laneY(gates.indexOf(group(a)), gates.length),
    laneY(nets.indexOf(lane(a)), nets.length),
    y(i, sites.length),
  ]);
  const xs = [63, 261, 481, 694];
  function node(
    col: number,
    v: number,
    title: string,
    caption: string,
    detail: string,
    target?: Site,
  ) {
    const icon =
      col === 2 ? (
        <Move />
      ) : (
        <svg
          viewBox="0 0 36 36"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        >
          <path
            d={
              [
                "M3 5H33V25H3ZM18 25V32M10 32H26",
                "M3 10H33V26H3ZM7 18h2m5 0h2m5 0h2m5 0h2",
                "",
                "M3 5H33V16H3ZM3 20H33V31H3Z",
              ][col]
            }
          />
        </svg>
      );
    return (
      <button
        key={col + "-" + v}
        title={detail}
        className={
          "ccNode " +
          (target ? "endpoint " : "") +
          (target && warn(target) ? "alert" : "")
        }
        style={{ top: (v / h) * 100 + "%", left: (xs[col] / 920) * 100 + "%" }}
        aria-pressed={target ? target === s : undefined}
        onClick={() => {
          if (target) {
            pick(target.host);
            inspect("");
          } else inspect(detail);
        }}
      >
        <i>{icon}</i>
        <span>
          <b>
            {target
              ? title
                  .replace(/^www[.]/, "")
                  .split(".")[0]
                  .replace(/^(api|dns)$|^./i, (c) => c.toUpperCase())
              : title}
            {target && <strong>{ms(target.reading.web)}</strong>}
          </b>
          <small>{caption}</small>
        </span>
      </button>
    );
  }
  return (
    <section
      ref={panel}
      className={"ccPane ccMap" + (expanded ? " expandedMap" : "")}
    >
      <div className="ccTitle">
        <div>
          <h2>{live ? "Live network paths" : "Last network paths"}</h2>
          <small>Logical topology (local probe)</small>
        </div>
        <button
          onClick={() =>
            zoomTo(Math.min(1, size.width / 610, size.height / (h + 54)))
          }
        >
          Fit
        </button>
        <button aria-label="Zoom out" onClick={() => zoomTo(zoom / 1.2)}>
          <Minus />
        </button>
        <b>{Math.round(zoom * 100)}%</b>
        <button aria-label="Zoom in" onClick={() => zoomTo(zoom * 1.2)}>
          <Plus />
        </button>
        <button
          onClick={fullscreen}
          title={expanded ? "Exit full screen" : "Full screen"}
          aria-label={expanded ? "Exit full screen" : "Full screen"}
        >
          {expanded ? <Minimize /> : <Maximize />}
        </button>
      </div>
      {note && (
        <button className="ccNote" onClick={() => inspect("")}>
          {note}　×
        </button>
      )}
      <div className="ccColumns">
        <span>Probe</span>
        <span>Gateway</span>
        <span>Network</span>
        <span>Services</span>
      </div>
      <div
        className="ccScroll"
        ref={viewport}
        tabIndex={0}
        role="region"
        aria-label="Network paths. Scroll, drag or use arrow keys to pan. Plus and minus to zoom."
        onPointerDown={(e) => {
          if (e.button !== 0) return;
          const el = e.currentTarget;
          moved.current = false;
          drag.current = {
            x: e.clientX,
            y: e.clientY,
            left: el.scrollLeft,
            top: el.scrollTop,
          };
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (!d || !(e.buttons & 1)) return;
          const dx = e.clientX - d.x,
            dy = e.clientY - d.y;
          if (!moved.current && Math.hypot(dx, dy) < 4) return;
          moved.current = true;
          e.currentTarget.setPointerCapture(e.pointerId);
          e.currentTarget.scrollTo(d.left - dx, d.top - dy);
        }}
        onPointerUp={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
        onClickCapture={(e) => {
          if (moved.current && e.detail) {
            e.stopPropagation();
            moved.current = false;
          }
        }}
        onKeyDown={(e) => {
          if (e.key === "+" || e.key === "=") zoomTo(zoom * 1.2);
          if (e.key === "-") zoomTo(zoom / 1.2);
        }}
      >
        <div
          className="ccCanvas"
          style={{
            zoom,
            width: Math.max(610, size.width),
            height: Math.max(h + 54, size.height),
            paddingInline: 18,
          }}
        >
          <svg viewBox={"0 0 920 " + h} preserveAspectRatio="none">
            {sites.map((a, i) =>
              nodes[i].slice(1).map((v, j) => {
                const from = xs[j],
                  to = xs[j + 1],
                  mid = j === 2 ? 548 : (from + to) / 2,
                  u = nodes[i][j];
                const bend =
                  Math.sign(v - u) * Math.min(10, Math.abs(v - u) / 2);
                const d =
                  "M" +
                  from +
                  " " +
                  u +
                  " H" +
                  (mid - 10) +
                  " Q" +
                  mid +
                  " " +
                  u +
                  " " +
                  mid +
                  " " +
                  (u + bend) +
                  " V" +
                  (v - bend) +
                  " Q" +
                  mid +
                  " " +
                  v +
                  " " +
                  (mid + 10) +
                  " " +
                  v +
                  " H" +
                  to;
                const color =
                  j === 2 && warn(a) ? "var(--orange)" : "var(--dot)";
                return (
                  <g key={a.host + j}>
                    <path
                      d={d}
                      fill="none"
                      stroke={color}
                      strokeWidth="2.2"
                      vectorEffect="non-scaling-stroke"
                      strokeDasharray={!a.reading.ip ? "5 5" : undefined}
                    />
                    {live && a === s && a.last && a.reading.ip && (
                      <circle
                        key={a.last}
                        opacity="0"
                        r="4"
                        fill={color}
                        ref={(el) => {
                          if (el && !el.dataset.started) {
                            el.dataset.started = "1";
                            el.querySelectorAll(
                              "animateMotion,animate",
                            ).forEach((t) =>
                              (t as SVGAnimationElement).beginElementAt(
                                j * 0.7,
                              ),
                            );
                          }
                        }}
                      >
                        <animateMotion path={d} dur=".7s" begin="indefinite" />
                        <animate
                          attributeName="opacity"
                          values="0;1;1;0"
                          dur=".7s"
                          begin="indefinite"
                        />
                      </circle>
                    )}
                  </g>
                );
              }),
            )}
          </svg>
          {node(
            0,
            h / 2 - 8,
            "Local probe",
            r.source || "This PC",
            "Source · " + (r.source || "Unavailable"),
          )}
          {gates.map((g, i) =>
            node(1, laneY(i, gates.length), "Gateway", g, "Route · " + g),
          )}
          {nets.map((n, i) => {
            const a = sites.find((t) => lane(t) === n)!;
            return node(
              2,
              laneY(i, nets.length),
              a.reading.asn ? "AS" + a.reading.asn : "Network",
              a.reading.asn ? "Destination" : "ASN unavailable",
              "Destination network · " + n.split("/").pop(),
            );
          })}
          {sites.map(
            (a, i) =>
              a.reading.ping != null && (
                <span
                  key={a.host}
                  className="ccPing"
                  title="End-to-end ping"
                  style={{ top: (nodes[i][3] / h) * 100 + "%" }}
                >
                  {ms(a.reading.ping)}
                </span>
              ),
          )}
          {sites.map((a, i) =>
            node(
              3,
              nodes[i][3],
              a.host,
              a.host,
              a.host + " · " + (a.reading.ip || "No address") + " · " + a.state,
              a,
            ),
          )}
        </div>
      </div>
    </section>
  );
}

function Grip({ move, axis }: { move: (n: number) => void; axis: "x" | "y" }) {
  return (
    <button
      className={"ccGrip " + axis}
      aria-label={axis === "x" ? "Resize columns" : "Resize rows"}
      onPointerDown={(e) => e.currentTarget.setPointerCapture(e.pointerId)}
      onPointerMove={(e) => {
        if (e.currentTarget.hasPointerCapture(e.pointerId))
          move(axis === "x" ? e.movementX : e.movementY);
      }}
      onKeyDown={(e) => {
        if (e.key.startsWith("Arrow")) {
          e.preventDefault();
          move(["ArrowLeft", "ArrowUp"].includes(e.key) ? -20 : 20);
        }
      }}
    />
  );
}

export function useScrollHeaders(
  root: { current: HTMLElement | null },
  selector: string,
) {
  useLayoutEffect(() => {
    const headers = root.current?.querySelectorAll<HTMLElement>(selector);
    const observer = new ResizeObserver((entries) => {
      for (const { target } of entries) {
        target.parentElement?.style.setProperty(
          "--rail-start",
          target.getBoundingClientRect().height + "px",
        );
      }
    });
    headers?.forEach((header) => observer.observe(header));
    return () => {
      observer.disconnect();
      headers?.forEach((header) =>
        header.parentElement?.style.removeProperty("--rail-start"),
      );
    };
  });
}

export function Command({
  api,
  go,
  run,
  newCheck,
  checking,
  light,
  theme,
  group,
  open,
  overlay,
  children,
  site,
  choose,
  remember,
}: {
  group: number;
  open: (n: number) => void;
  overlay: boolean;
  children?: ((snapshot: Feed | undefined) => React.ReactNode) | null;
  site: string;
  choose: (h: string) => void;
  remember: boolean;
  api: (path: string, body?: object) => Promise<any>;
  go: (n: number) => void;
  run: (h: string) => void;
  newCheck: () => void;
  checking: boolean;
  light: boolean;
  theme: (v: boolean) => void;
}) {
  const [data, show] = useState<Feed>(),
    [err, error] = useState(false);
  const [top, T] = useState((100 * 920) / 1624),
    [bottom, B] = useState((100 * 920) / 1624),
    [height, H] = useState(0);
  const selected = site,
    pick = choose;
  useEffect(() => {
    if (remember) {
      const raw = localStorage.getItem("netpulse.split");
      if (raw) {
        const [x, y, z] = JSON.parse(raw);
        if (
          x >= 36 &&
          x <= 70 &&
          y >= 36 &&
          y <= 70 &&
          (!z || (z >= 410 && z <= 850))
        ) {
          T(x);
          B(y);
          H(z);
        }
      }
    }
  }, [remember]);
  useEffect(() => {
    if (!remember) return;
    const timer = setTimeout(() => {
      localStorage.setItem(
        "netpulse.split",
        JSON.stringify([top, bottom, height]),
      );
      window.dispatchEvent(new Event("netpulse-resize"));
    }, 280);
    return () => clearTimeout(timer);
  }, [top, bottom, height, remember]);
  const ref = useRef<HTMLDivElement>(null);
  useScrollHeaders(ref, ".ccPane:not(.ccMap) > :is(.monitorHeading,.ccTitle)");
  const seq = useRef(0);
  async function refresh(post = false) {
    const id = ++seq.current;
    try {
      if (post) await api("monitor?paused=" + !data?.paused, {});
      const next = await api("monitor");
      if (id === seq.current) {
        show(next);
        error(false);
      }
    } catch {
      if (id === seq.current) error(true);
    }
  }
  useEffect(() => {
    const shortcut = (e: KeyboardEvent) => {
      if (
        e.ctrlKey &&
        e.key.toLowerCase() === "k" &&
        !document.querySelector("dialog[open]")
      ) {
        e.preventDefault();
        open(0);
      }
    };
    window.addEventListener("keydown", shortcut);
    if (children) refresh();
    const t = setInterval(() => refresh(), 6000);
    return () => {
      clearInterval(t);
      window.removeEventListener("keydown", shortcut);
    };
  }, []);
  const f = data?.fleet,
    sites = f?.sites ?? [],
    s =
      sites.find((a) => a.host === selected) ??
      sites.find((a) => a.active) ??
      sites.find(warn) ??
      sites[0],
    r = s?.reading;
  const live = !!data && !err && !data.error && !data.busy && !data.paused;
  const resize = (n: number, fn: typeof T) =>
    fn((v) =>
      Math.min(
        70,
        Math.max(36, v + (n * 100) / (ref.current?.clientWidth || 1200)),
      ),
    );
  const dashboard = !children;
  useEffect(() => {
    if (dashboard) refresh();
  }, [dashboard]);
  const Body = children ? Fragment : DashboardScroll;
  return (
    <div className={children && !overlay ? "cc work" : "cc"} ref={ref}>
      <div className="ccNav">
        <b>
          <svg viewBox="0 0 52 32">
            <path
              d="M2 16H12L19 4L31 28L39 16H51"
              stroke="currentColor"
              strokeWidth="3"
              fill="none"
              strokeLinecap="round"
            />
          </svg>
          NetPulse
        </b>
        <button
          aria-current={group === 0 ? "page" : undefined}
          onClick={() => {
            go(1);
            refresh();
          }}
        >
          Command center
        </button>
        {[2, 4, 5].map((i, j) => (
          <button
            key={i}
            aria-current={group === j + 1 ? "page" : undefined}
            onClick={() => go(i)}
          >
            {["Diagnostics", "Incidents", "Reports"][j]}
          </button>
        ))}
        <span />
        <button
          aria-label="All views"
          aria-keyshortcuts="Control+k"
          className="allViews"
          onClick={() => open(0)}
        >
          <LayoutGrid />
          Find
        </button>
        <button aria-label="Settings" onClick={() => open(6)}>
          <Settings />
        </button>
        <button aria-label="Switch theme" onClick={() => theme(!light)}>
          {light ? <Moon /> : <Sun />}
        </button>
        <button
          onClick={() => refresh(true)}
          disabled={!data}
          title="Pause or resume monitoring"
        >
          ●{" "}
          {err || data?.error
            ? "Offline"
            : data?.paused
              ? "Paused"
              : data?.busy
                ? "Manual check"
                : f && !sites.length
                  ? "Idle"
                  : live
                    ? "Live"
                    : "Connecting"}
        </button>
        <Clock />
      </div>
      <Body>
        {err && (
          <p role="alert">Service unavailable. Showing last known readings.</p>
        )}
        {!children && s && data && f && (
          <>
            <div className="ccMeta">
              <span>
                Probe <b>Local PC</b>
              </span>
              <span>
                Interface <b>{r.adapter || r.interface || "—"}</b>
              </span>
              <span>
                Poll <b>60 s</b>
              </span>
              <span>
                Targets <b>{count(sites.length)}</b>
              </span>
              <span>
                Alerts{" "}
                <b
                  style={{ color: live && f.open ? "var(--warn)" : undefined }}
                >
                  {live ? count(f.open) : "—"}
                </b>
              </span>
              <span>
                Last check <b>{time(s.last)}</b>
              </span>
            </div>
          </>
        )}
        {children?.(data) ||
          (s && data && f ? (
            <>
              <div
                className="ccRow"
                style={{
                  gridTemplateColumns: top + "fr 16px " + (100 - top) + "fr",
                  height: height || undefined,
                }}
              >
                <MapView sites={sites} s={s} pick={pick} live={live} />
                <Grip axis="x" move={(n) => resize(n, T)} />
                <section className="ccPane inspector">
                  <div className="ccTitle">
                    <div>
                      <h2>{s.host}</h2>
                      <small>HTTPS (443) · {r.ip || "Awaiting address"}</small>
                    </div>
                    <b className={"ccBadge " + (warn(s) ? "hot" : "")}>
                      {!live ? "Historical" : warn(s) ? "Degraded" : s.state}
                    </b>
                    <button
                      className="ccRun"
                      title="Start Quick diagnostics for this site"
                      disabled={data.busy || checking}
                      onClick={() => run(s.host)}
                    >
                      {data.busy || checking ? "Checking…" : "Run check"}
                    </button>
                    <button
                      className="newCheck"
                      disabled={checking || data.busy}
                      onClick={newCheck}
                    >
                      New check
                    </button>
                  </div>
                  {(!live || warn(s)) && (
                    <button
                      className="triage"
                      onClick={() => {
                        pick(s.host);
                        open(live && s.active ? 33 : 48);
                      }}
                    >
                      <strong>
                        {!live ? "Historical readings" : s.active || r.issue}
                      </strong>
                      {live && s.active ? "Investigate" : "View trends"} →
                    </button>
                  )}
                  <Chart s={s} stamp={f.generated} />
                  <div className="ccLine">
                    <b>Request breakdown</b>
                    <small>latest check at {time(s.last)}</small>
                  </div>
                  {(
                    [
                      ["DNS (resolution)", r.dns],
                      ["TCP (connect)", r.tcp],
                      ["TLS (handshake)", r.tls],
                      ["TTFB (server response)", r.first],
                    ] as const
                  ).map(([k, v]) => (
                    <div
                      className="ccMetric"
                      data-warn={
                        k === "TTFB (server response)" &&
                        r.issue === "Slow HTTPS" &&
                        r.first != null &&
                        r.first > (r.baseline ?? Infinity)
                      }
                      key={k}
                    >
                      {k}
                      <b>{ms(v)}</b>
                    </div>
                  ))}
                </section>
              </div>
              <Grip
                axis="y"
                move={(n) =>
                  H((v) =>
                    Math.max(
                      410,
                      Math.min(
                        850,
                        (v ||
                          ref.current?.querySelector(".ccRow")?.clientHeight ||
                          436) + n,
                      ),
                    ),
                  )
                }
              />
              <div
                className="ccRow"
                style={{
                  gridTemplateColumns:
                    bottom + "fr 16px " + (100 - bottom) + "fr",
                }}
              >
                <section className="ccPane">
                  <div className="monitorHeading">
                    <div className="ccTitle">
                      <h2>Service monitors</h2>
                      <button onClick={() => open(7)}>Targets</button>
                      <button onClick={() => open(48)}>Trends</button>
                      <small>{count(sites.length)} targets · Poll 60 s</small>
                    </div>
                    <div className="ccService">
                      <span>Target</span>
                      <span>HTTP</span>
                      <span>Latency</span>
                      <span>Loss</span>
                      <span>30 min (latency)</span>
                      <span>Status</span>
                    </div>
                  </div>
                  {sites.map((a) => (
                    <button
                      className={"ccService " + (warn(a) ? "alert" : "")}
                      key={a.host}
                      aria-pressed={s === a}
                      onDoubleClick={() => open(8)}
                      onClick={() => pick(a.host)}
                      title={a.host + " · " + a.state}
                    >
                      <b>{a.host}</b>
                      <span>{a.status || "—"}</span>
                      <span>{ms(a.reading.web)}</span>
                      <span>
                        {a.reading.loss == null
                          ? "—"
                          : a.reading.loss.toFixed(2) + " %"}
                      </span>
                      <Chart s={a} mini />
                      <span>
                        {!live
                          ? "History"
                          : a.active
                            ? "Alert"
                            : a.reading.issue
                              ? "Review"
                              : a.state}
                      </span>
                    </button>
                  ))}
                </section>
                <Grip axis="x" move={(n) => resize(n, B)} />
                <section className="ccPane">
                  <div className="monitorHeading">
                    <div className="ccTitle">
                      <h2>Event stream</h2>
                      <button onClick={() => open(35)}>History</button>
                      <small>24h (latest first)</small>
                    </div>
                    <div className="ccEvent">
                      <span>Time ({zone})</span>
                      <span>Severity</span>
                      <span>Event</span>
                    </div>
                  </div>
                  {f.events.length === 0 && <p>Waiting for the first sample</p>}
                  {f.events.map((e) => (
                    <button
                      className={"ccEvent " + (e.warning ? "alert" : "")}
                      title={
                        e.host + " · " + e.message + " " + (e.evidence || "")
                      }
                      key={e.host + e.time}
                      aria-pressed={e.host === s.host}
                      onDoubleClick={() => open(35)}
                      onClick={() => pick(e.host)}
                    >
                      <span>{time(e.time)}</span>
                      <b>{e.warning ? "Warn" : "Info"}</b>
                      <span>
                        {e.host} · {e.message} {e.evidence}
                      </span>
                    </button>
                  ))}
                </section>
              </div>
            </>
          ) : f && data && !err ? (
            <section className="ccPane emptyMonitors">
              <h2>No monitored sites</h2>
              <p>
                Add a website for ongoing monitoring or run a one-time check.
                Saved checks remain in Reports.
              </p>
              <button className="ccRun" onClick={() => open(7)}>
                Manage targets
              </button>
              <button
                className="newCheck"
                disabled={checking || data.busy}
                onClick={newCheck}
              >
                New check
              </button>
            </section>
          ) : (
            <p>{err ? "Monitoring unavailable" : "Loading network paths…"}</p>
          ))}
        {s && f && (
          <>
            <div className="ccMeta">
              <span>
                Local probe · {r.source || "Source unavailable"} ·{" "}
                {r.adapter || r.interface}
              </span>
              <span>
                Last sync {time(f.generated)} {zone}
              </span>
            </div>
          </>
        )}
      </Body>
    </div>
  );
}
