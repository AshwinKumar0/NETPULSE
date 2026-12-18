import {
  ArrowRight,
  CheckCircle2,
  Info,
  ArrowUpRight,
  Globe2,
  ShieldCheck,
  Timer,
  RadioTower,
} from "lucide-react";
import type { Report, Observation } from "./live";

type Result = {
  text: string;
  method?: string;
  status?: number | null;
  hostname?: string;
};
export type Pair = {
  target_original: number | null;
  reference_original: number | null;
  target_final: Result;
  reference_final: Result;
  family: number | null;
  target_id: string | null;
  reference_id: string | null;
  target_response: string;
  reference_response: string;
  label: string;
  title: string;
  advice: string;
  retry: boolean;
};

function ms(value: number) {
  return (
    (value / 1000).toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }) + " ms"
  );
}

function Timing({ value, max }: { value?: number | null; max: number }) {
  if (value == null) return <span className="absent">Not measured</span>;
  return (
    <div className="compareTime">
      {ms(value)}
      {!!max && (
        <div>
          <span style={{ width: (100 * value) / max + "%" }} />
        </div>
      )}
    </div>
  );
}

function difference(a?: number | null, b?: number | null) {
  if (a == null || b == null) return "No comparison";
  const gap = Math.round(Math.abs(a - b) / 10) * 10;
  return gap === 0
    ? "About the same"
    : "Target took " + ms(gap) + (a < b ? " less" : " more");
}

function Answer({ text, status, method, hostname }: Result) {
  const Icon =
    text === "Success"
      ? CheckCircle2
      : text === "Redirected"
        ? ArrowUpRight
        : Info;
  return (
    <div
      className={
        "siteAnswer " + (text === "Success" ? "answered" : "attention")
      }
    >
      <Icon />
      {text}
      {status && (
        <small>
          HTTP {status} · {method}
        </small>
      )}
      {hostname && <small>{hostname}</small>}
    </div>
  );
}

function RequestPath({ row, site }: { row?: Observation; site: string }) {
  return (
    <div className="requestPath">
      <b>{site}</b>
      <p>
        HEAD {row?.detail.hostname}{" "}
        {row?.detail.status ? `· HTTP ${row.detail.status}` : ""} ·{" "}
        {row?.remote_ip || "No address recorded"} ·{" "}
        {row?.adapter || "Unknown connection"}
      </p>
      {row?.detail.follow_up?.steps?.map((s, i) => (
        <p key={i}>
          → {s.method} {s.hostname} ·{" "}
          {s.status ? "HTTP " + s.status : s.reason?.replaceAll("_", " ")} ·{" "}
          {s.ip} · {s.adapter || "Unknown connection"}
        </p>
      ))}
    </div>
  );
}

export function Reference({ report }: { report: Report }) {
  const rows = report.observation;
  const recent = [...rows].reverse();
  const dns =
    recent.find((o) => o.method === "dns_retry") ||
    recent.find((o) => o.method === "dns");
  const refDns = recent.find((o) => o.method === "reference_dns");
  return (
    <>
      {report.reference_comparison?.map((pair) => {
        const target = rows.find((o) => o.id === pair.target_id);
        const reference = rows.find((o) => o.id === pair.reference_id);
        const a = target?.detail,
          b = reference?.detail;
        const direct = pair.label === "Direct replies";
        const good = direct || pair.label === "Follow-up complete";
        const changed = a?.follow_up || b?.follow_up;
        const finalA = pair.target_final,
          finalB = pair.reference_final;
        const successes = [finalA, finalB].filter(
          (r) => r.text === "Success",
        ).length;
        const finalNote =
          !finalA.status || !finalB.status
            ? "A final result is missing."
            : successes === 2
              ? changed
                ? "Both checks succeeded."
                : "Both requests succeeded."
              : successes === 1
                ? finalA.text === "Success"
                  ? "Only the target succeeded."
                  : "Only the reference succeeded."
                : "Neither check succeeded.";
        const Icon = good ? CheckCircle2 : Info;
        const control = report.network?.paths.find(
          (p) => p.side === "Reference" && p.ip === reference?.remote_ip,
        )?.ping;
        const pings = report.icmp_summary?.find(
          (p) => p.ip === target?.remote_ip,
        );
        const times = [
          {
            name: "Find the address",
            hint: "DNS lookup",
            icon: Globe2,
            a: dns?.outcome === "observed" ? dns.duration_us : null,
            b: refDns?.outcome === "observed" ? refDns.duration_us : null,
          },
          {
            name: "TCP connection",
            hint: "Time to connect",
            icon: RadioTower,
            a: a?.tcp_ready_us,
            b: b?.tcp_ready_us,
          },
          {
            name: "Set up encryption",
            hint: "TLS handshake",
            icon: ShieldCheck,
            a: a?.tls_us,
            b: b?.tls_us,
          },
          {
            name: "Time to first reply",
            hint: "First byte (TTFB)",
            icon: Timer,
            a: a?.ttfb_us,
            b: b?.ttfb_us,
          },
        ];
        return (
          <section className="refPanel" key={pair.family || 0}>
            <div className="row between">
              <h2>
                Reference comparison{" "}
                {pair.family && <small>IPv{pair.family}</small>}
              </h2>
              <span
                className={"resultTag " + (good ? "answered" : "attention")}
              >
                {pair.label}
              </span>
            </div>
            <div className={"refVerdict " + (good ? "answered" : "attention")}>
              <Icon />
              <div>
                <b>{pair.title}</b>
                <p>{pair.advice}</p>
              </div>
            </div>
            <div
              className="compareGrid"
              role="table"
              aria-label="Site comparison"
            >
              <div role="row" className="compareRow headerRow">
                <div role="columnheader">What we checked</div>
                <div role="columnheader">
                  <small>
                    <i />
                    Target site
                  </small>
                  <b>{report.hostname}</b>
                </div>
                <div role="columnheader">
                  <small>
                    <i />
                    Reference site
                  </small>
                  <b>{report.context.reference}</b>
                </div>
                <div role="columnheader">What it means</div>
              </div>
              <div role="row" className="compareRow">
                <div role="rowheader">
                  <ArrowRight />
                  Original response<small>First HEAD request</small>
                </div>
                <div role="cell">
                  <Answer
                    status={pair.target_original}
                    method="HEAD"
                    text={pair.target_response}
                  />
                </div>
                <div role="cell">
                  <Answer
                    status={pair.reference_original}
                    method="HEAD"
                    text={pair.reference_response}
                  />
                </div>
                <div role="cell">
                  {a?.status && b?.status
                    ? "Both sites were reachable."
                    : a?.status
                      ? "Only the target replied."
                      : b?.status
                        ? "Only the reference replied."
                        : "No HTTP replies recorded."}
                </div>
              </div>
              <div role="row" className="compareRow finalRow">
                <div role="rowheader">
                  {successes === 2 ? <CheckCircle2 /> : <Info />}Final response
                  <small>
                    {changed
                      ? "After automatic checks"
                      : "Last result recorded"}
                  </small>
                </div>
                <div role="cell">
                  <Answer {...finalA} />
                </div>
                <div role="cell">
                  <Answer {...finalB} />
                </div>
                <div role="cell">{finalNote}</div>
              </div>
              {times.map((t) => {
                const max = Math.max(t.a || 0, t.b || 0);
                return (
                  <div role="row" className="compareRow" key={t.name}>
                    <div role="rowheader">
                      <t.icon />
                      {t.name}
                      <small>{t.hint}</small>
                    </div>
                    <div role="cell">
                      <Timing value={t.a} max={direct ? max : 0} />
                    </div>
                    <div role="cell">
                      <Timing value={t.b} max={direct ? max : 0} />
                    </div>
                    <div role="cell">
                      {direct ? difference(t.a, t.b) : "Not comparable"}
                    </div>
                  </div>
                );
              })}
              <div role="row" className="compareRow">
                <div role="rowheader">
                  <RadioTower />
                  Ping replies<small>ICMP echo</small>
                </div>
                <div role="cell">
                  {pings && pings.replies + pings.missed > 0
                    ? pings.replies + " of " + (pings.replies + pings.missed)
                    : "No usable result"}
                </div>
                <div role="cell">
                  {control && control.replies + control.missed > 0
                    ? control.replies +
                      " of " +
                      (control.replies + control.missed)
                    : control
                      ? "No usable result"
                      : "Not tested"}
                </div>
                <div role="cell">
                  {control
                    ? "See Network path for delay and jitter."
                    : "No reference pings recorded."}
                </div>
              </div>
            </div>
            <p className="refHelp">
              {direct
                ? "Shorter bars mean less time."
                : "Raw timings shown without a speed ranking."}{" "}
              Times cover the initial requests. First byte includes connection
              setup. NetPulse does not load the full page.
              {pair.retry ? " The latest target attempt is shown." : ""}
            </p>
            <details className="refDetails">
              <summary>Connection details</summary>
              <RequestPath row={target} site="Target" />
              <RequestPath row={reference} site="Reference" />
            </details>
          </section>
        );
      })}
    </>
  );
}
