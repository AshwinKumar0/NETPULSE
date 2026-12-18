# Proposed diagnostic methodology

Applies to P02, P04–P06 and P09. Numeric thresholds and sampling budgets require pilot validation. Record rule versions and effective parameters with every run.

## Measurement sequence

1. **Local context.** Record adapter, link speed, address and prefix, gateway, DNS, active routes, VPN or proxy indicators, competing interfaces, CPU, memory and network load. Check gateway stability and investigate MTU or fragmentation when relevant. Flag possible interference.
2. **DNS.** Compare the system resolver with selected ISP, public and custom resolvers. Record timing, response codes, A and AAAA answers, TTLs and CNAME chains. Deep checks include authoritative responses, DNSSEC validation, DoH and DoT. Different CDN answers alone do not establish failure.
3. **Address families.** Detect usable connectivity and support forced IPv4, IPv6 or dual-stack checks. Compare addresses, CDN selection, routes and connection times independently. Measure actual fallback delay when observable. Mark unsupported families unavailable.
4. **Service checks.** Test reachability, TCP connect, TLS handshake, HTTP status, first byte and transfer time. Preserve hostname and TLS identity when comparing addresses. Use supported QUIC, HTTP/3 and UDP checks where applicable. Separate main sites from delivery endpoints.
5. **Path.** Use ICMP and supported TCP or UDP traceroutes. Repeat to examine path changes, possible loops and load balancing. Combine operator mappings, ASN data, public BGP context, reverse DNS and route history. Label estimated geography and uncertain ISP, exchange, transit and destination boundaries. Public routing data cannot confirm the local BGP decision.
6. **Throughput.** Use configured test endpoints only. Enforce aggregate rate, byte, duration and scheduling limits across concurrent tasks. Record actual bytes and elapsed time. Skip automatic transfers when the configured budget is unavailable or exhausted.

## Evaluation

- Quick gathers initial evidence. Standard adds confirmation and references. Deep expands path, resolver and transport analysis. All modes honor limits.
- Preserve ordered samples. Report sent, received and lost counts, longest consecutive loss, minimum, median, mean, maximum and standard deviation of successful RTTs. Report mean absolute consecutive RTT change for adjacent successful probes with no intervening loss. Keep this distinct from one-way delay variation. Report P95 and P99 only when the sampling policy supports them.
- Compare against fixed guides, application and geographic overrides, matched history and healthy references. Match probe, interface, address family, target and method. Show missing baseline data explicitly. Do not silently relax limits during prolonged degradation.
- Retest suspected anomalies within budget. Compare protocols and application impact. A silent intermediate hop with healthy downstream replies provides no evidence of forwarding loss by itself.
- Show Good, Warning, Bad or Inconclusive separately from run completion. Rank possible causes using supporting and contradictory observations. Use qualitative confidence until calibrated. Never assign provider responsibility solely from hop timing or ASN ownership.
- Confirm alerts across configured consecutive runs. Send one recovery after confirmed improvement. Missing or cancelled checks cannot count as recovery.

## Example finding

A delivery endpoint responds slowly on repeated HTTPS requests while DNS, the main page and reference downloads remain healthy. Report confirmed slow delivery from this probe. List endpoint load and path-specific congestion as unresolved possibilities. Recommend comparison with another delivery address and include timestamps, address family and timing breakdown in the escalation.

## Confirmed threshold policy (Q41)

Use relevant IETF RFCs and ITU-T recommendations, official application-provider guidance, industry practice and real ISP measurements. Distinguish a standardized requirement from a measurement definition, vendor recommendation, empirical observation or engineering assumption. A standard defining a metric does not by itself justify a pass/fail limit.

For each threshold, record the rule ID and version, applicable service and conditions, metric, units, cutoff, sample requirements, source category, exact reference or dataset, rationale, limitations, validation results and next review date. Mark unvalidated assumptions as provisional. Version-control rules and preserve the version used for each run. Review periodically and when guidance, measurements or false positives challenge a rule. Review cadence remains open.

## Confirmed confidence policy (Q42)

Assign High, Medium or Low confidence to each suspected cause separately from symptom severity. Rank plausible alternatives by evidence. Show which measurements support or weaken each explanation, lower confidence for missing, insufficient or conflicting observations, and recommend the next test that could distinguish the alternatives. If the evidence cannot support a cause, report it as inconclusive. Introduce numerical confidence scores only after statistical calibration and validation against independently confirmed real-world incidents.

## Incident feedback (Q43)

Show why past cases match and where they differ. Treat past fixes as suggestions. Distinguish inferred providers from confirmed ones when grouping incidents. Report correct, partially correct and incorrect counts separately by rule version, alongside the number reviewed and the size of the eligible population. Exclude unreviewed findings from accuracy calculations. Proposed changes require human approval and the Q41 release checks before activation.

## Offline evidence (Q44)

Record live failures and unavailable checks separately. Cached DNS answers and paths provide historical context only. Never use them to mark a live check successful, confirm recovery or assert the current upstream. Show lookup source and snapshot age for offline ownership estimates. If no cache exists, report missing context and continue available measurements.

## Proposed interface handling (Q45)

Resolve the effective route per destination and address family. Record the requested adapter and source separately from the observed ones. If an explicit selection is unavailable or unsupported, explain the limitation and do not silently substitute another interface. Detect changes during collection, flag affected samples and keep measurements from different interfaces separate in comparisons. Selecting an interface does not establish which BGP upstream carried the traffic.

## Overall health interpretation (Q58)

Keep observed destination percentages distinct from a composite health score. Proposed reporting rule — use all selected destinations as the denominator, counting each once. Identify untested destinations within the inconclusive group. When none were selected, show no percentages. If evidence cannot support an overall status, say so. Missing observations alone establish neither health nor an outage. Define and validate aggregation rules before assigning severity levels. Any future numerical health score requires documented assumptions, weighting, missing-data handling and validation against independently reviewed incidents.

## Multi-endpoint application health (Q59)

Classify each endpoint as Critical, Essential, Supporting or Optional within its application profile. Evaluate functions such as authentication, homepage access, APIs and content delivery separately. Apply application-specific rules to combine endpoint importance, observed impact and available alternatives. Preserve healthy, affected and inconclusive results. Distinguish partial degradation from a complete outage within the tested scope. A single failing endpoint alone does not establish that every function is unavailable. Document dependencies and evidence requirements for each application.

## Endpoint discovery and CDN changes (Q60)

Keep evidence of endpoint discovery separate from confirmation of its role in the application. A changed address for a known domain does not by itself establish a different CDN. Compare assignment and performance history for the same probe, resolver, address family and application function when available. Report coincident changes as associations and explain missing or ambiguous evidence. See Q61 for candidate verification.

## Endpoint verification (Q61)

Automatically assess candidates using multiple independent sources of evidence. Classify endpoints as Verified, Probable, Unverified or Obsolete. Repeated observations from one source establish frequency, not independent corroboration. Allow engineers to approve or reject candidates. Flag inactive or obsolete endpoints for review. Only verified, non-rejected endpoints may influence application health. If verified coverage is insufficient, report the gap. Evidence criteria and inactivity thresholds require validation under Q41.

## Conflicting protocol results (Q62)

Evaluate each protocol independently. For a service verdict, give priority to direct measurements of the relevant application function. Compare the destination address, address family, interface and time window before treating results as contradictory. Preserve all observations and automatically run targeted confirmation checks within the configured limits. Consider filtering, rate limiting and firewall restrictions as possible explanations only. Separate measurement limitations from service degradation. Lower confidence in conclusions that depend on unresolved conflicts.

For example, successful HTTPS with no ICMP replies establishes that the tested HTTPS request succeeded. Report ICMP nonresponse separately. Neither the cause of the missing replies nor the health of other application functions is established by that request.

## Network, server and CDN differentiation (Q63)

Analyze DNS resolution, TCP connection, TLS handshake, time to first byte (TTFB) and content transfer separately where applicable. Record timing origins and account for overlapping phases, connection reuse and redirects. Examine HTTP status codes and available server timing information. Compare resolved addresses and CDN endpoints, healthy references, unrelated destinations during the same window and matched historical baselines.

Rank possible network congestion, server-side delay and CDN-specific issues using corroborating and contradictory evidence. Report inconclusive attribution when evidence is insufficient. A slow first byte alone cannot isolate server processing time. Give each hypothesis a confidence level and recommend a test that could distinguish it from alternatives.

## HTTP response interpretation (Q64)

Report three findings separately for each tested endpoint. Did a responder answer? Could the request access the intended resource? Did the tested function behave as expected under its application profile? Assess DNS, TCP and TLS from their own observations. An HTTP error alone cannot establish a network failure.

Classify 3xx redirection, 4xx client errors and 5xx server errors. Compare actual status codes and redirect destinations with the expected behavior for the request. Examine relevant headers and the redirect chain. Consider authentication, rate limiting, geographic restrictions or automated-request blocking when evidence supports them. A 403 establishes refusal of that request but does not identify the reason or prove the origin server received it.

## TLS and certificate diagnostics (Q65)

Measure TLS handshake duration when a handshake occurs. Record available certificate details, validity dates, requested hostname, hostname match, trust chain validation using the operating system trust store, negotiated TLS version and cipher suite. Preserve available evidence and failure details even when negotiation fails. Mark unavailable fields explicitly.

Distinguish transport failures, TLS negotiation failures and certificate validation errors. Apply configurable expiration warnings separately from current validity. Compare issuers with available history or configured expectations. An unexpected issuer warrants investigation. Consider routine certificate rotation and managed inspection alongside other explanations. Report possible interception only with supporting evidence and state uncertainty.

## Apparent unreachability (Q66)

Automatically investigate an apparent failure within configured attempt, interval, timeout and total run limits. Stop on cancellation. Check DNS outcomes, alternative resolved addresses and available address families within the selected mode. Evaluate ICMP, TCP, TLS and application results separately. Mark dependent checks that could not run as untested. Compare observable route progress, healthy references and prior successful runs for changes.

Limit conclusions to the tested probe, destination, address family, service and time window. Distinguish observed unreachability from suspected filtering, unavailable measurements and inconclusive evidence. A last responding hop does not establish the fault location. If IPv4 succeeds while IPv6 fails, report the family-specific failure and preserve the successful result.

## Reference selection (Q67)

Maintain predefined and engineer-configured groups for DNS, cloud, CDN, streaming and general connectivity. Select geographically distributed domestic and international references across independent operators and ASNs, using historical reliability to guide selection. Where identifiable, include references sharing the affected CDN or upstream for comparison. Label shared dependencies separately from independent references.

Automatically exclude unhealthy references from healthy baseline calculations. Retain their observations and exclusion reasons for diagnosing wider failures. If too few independent healthy references remain, mark the comparison inconclusive and identify the missing coverage. Define reliability windows, eligibility thresholds and minimum coverage under Q41.

## Adaptive baseline policy (Q68)

1. Match the probe, application or destination, function, protocol, measurement method, interface, connection type, IP family and metric. Match local time of day and day of week using the recorded probe time zone. Never silently pool incompatible history.
2. Use only prior observations. Exclude outages, abnormal values and invalid measurements from healthy training data. Preserve exclusion reasons and keep valid degraded observations in the trend view. Evaluate the current run before considering it for future training.
3. Calculate the rolling median, eligible percentiles and MAD. MAD is the median of absolute distances from the sample median. See [NIST measures of scale](https://www.itl.nist.gov/div898/handbook/eda/section3/eda356.htm). The statistic is documented there. NetPulse eligibility and alert rules are engineering choices.
4. Require adequate independent runs, time coverage and freshness for each metric. Use predefined thresholds when history is insufficient, stale or reset. Do not divide by zero when MAD is zero. Explain the active rule and fallback reason.
5. Compare recent observations including degraded periods with a stable healthy reference as well as rolling history. Flag persistent drift for review before allowing it to change expectations. A frozen baseline stops learning while measurements continue. Reset starts a new revision without deleting evidence or changing past verdicts.

Sample minimums, seasonal windows, percentile eligibility, drift criteria and alert cutoffs require pilot validation under Q41. Do not ship unvalidated dynamic rules as active defaults.

## Local connection measurements · v0.5.0

For each selected IP read the Windows [best route](https://learn.microsoft.com/en-us/windows/win32/api/netioapi/nf-netioapi-getbestroute2) and source address. Keep target and reference routes distinct. Read [adapter information](https://learn.microsoft.com/en-us/windows/win32/api/iptypes/ns-iptypes-ip_adapter_addresses_lh) and [default routes](https://learn.microsoft.com/en-us/windows/win32/api/netioapi/nf-netioapi-getipforwardtable2) at both boundaries. Use route plus interface metric within each IP version to choose an unambiguous fallback when target resolution fails.

Collect three bounded ICMP attempts per distinct target gateway independently of website pings. Exclude tool errors and incomplete attempts. Compare the observed HTTPS adapter with the selected route. Interface, default route and proxy changes limit comparisons. Calculate adapter rates from nonnegative byte counter deltas and elapsed monotonic time. Negative deltas or a missing counter give no rate. A local proxy preference or tunnel-like name is a hint only. No numerical performance verdicts are assigned.


Version 0.6.0 implements the DNS and TLS measurements described in QUICKSTART.md (P04, P06, Q65). It preserves resolver assertions separately from local HTTPS trust. DNSSEC chain validation and authoritative queries remain future work.

## Windows preview 0.7.0 · Deep path comparisons

Deep adds 20 pings per eligible reference address within the existing run budget. The desktop suggests example.org, switching to example.com when the target is example.org. Clearing the field disables reference traffic. Estimates use the stable Windows route when the HTTPS adapter is missing. Compare only distinct endpoints on a matching adapter in one IP family. A responding reference establishes reachability for that endpoint only.

Compare exact hop medians at consecutive positions. A rise of 20 ms or more is a review prompt. A later reading below half the increase above the previous median indicates recovery. A sustained increase requires downstream timing and an observed timed destination. Missing hops never count as proven forwarding loss. The chart reports unanswered destination pings separately and uses mean absolute differences between consecutive timed replies for jitter.

History compares visible IP replies at matching hop positions for completed traces with the same destination IP, family, host, role, adapter, mode and probe. Different replies can reflect load balancing. ISP exports include advice and hop notes, withholding local hop addresses. Older stored reports keep their original evidence.

## Windows preview 0.8.0 · Speed and stability

Deep reserves up to 20 seconds from the 75-second budget for sequential transfers to [Cloudflare Speed Test](https://github.com/cloudflare/speedtest). Skip when disabled or less than 21 seconds remain. Use a public address from the system resolver, pin it for HTTPS and ping, verify TLS, disable redirects and proxies, and submit generated zero bytes only. Two pairs of 4 MiB downloads and 2 MiB uploads share a nominal 8 MiB/s curl rate limit. Traffic overhead is additional. No periodic testing is enabled.

Calculate decimal Mbps from total successful bytes divided by total time after connection setup per direction. Include only 2xx transfers with matching byte counts and successful curl exit. Save partial results separately. Use up to five idle pings and timed replies contained in the estimated transfer window. Require three numeric replies per median. Exclude bounded readings. Estimate loaded delay as busy median minus idle median, and report the busy range. A positive change warrants a repeat check. It cannot prove bufferbloat. Short or rate-limited samples can miss congestion. Older curl versions may lack upload completion timing.

## Windows preview 0.9.0 · Automatic monitoring

One scheduled task monitors the last submitted target while the desktop is open. Start with example.com. Manual work interrupts an active sample. Skip overlap and missed ticks. Resume after manual work. Limit each sample to 12 seconds. Only use the first eligible address, system resolver, three echo requests and one pinned HEAD request. A failed sample is scoped to this endpoint. HTTP 5xx, DNS failure, connection and certificate failures are separate alert categories. An unavailable tool gives incomplete evidence.

For each timing metric, consider the last 30 comparable clean readings among 240 recent samples for that host, matching IP, adapter and HTTP status. Require at least eight timed values. Flag a reading above the median plus the largest of the median, six median absolute deviations and the metric floor (DNS 50 ms, HTTPS 150 ms, ping 30 ms). Flag at least two missed pings out of three after eight fully answering samples. These are starting heuristics. Suppress repeated alerts until a change or recovery. Require two adjacent matching samples within three minutes. An unknown reading breaks confirmation. Changing timing scope retires the old alert without declaring recovery.

## Windows preview 1.0.0 · Operations dashboard

The local probe groups sites into pairs and schedules up to six per cycle, with at most two concurrent site checks. Aggregate the last 24 hours of monitoring by host. A known outcome means a recorded HTTP response or a classified failure. A clean outcome requires status 200 through 399 and no detected anomaly. Show the percentage of clean outcomes only from three known samples onwards. Average eligible site scores with equal weight so that a more frequently sampled site cannot dominate. Display known, excluded and scored counts. Retain the actual site state alongside the score. No inference of continuous availability, user experience or ISP quality follows from this ratio.

Group active observations into incidents, closing on recorded recovery, a change in condition or an observation gap over three minutes. Label incidents already in progress at the start of the window. Native Windows notifications use the same confirmed transitions as the dashboard.

## Windows preview 1.1.0 · Incident investigations

Start with a single-site assessment on confirmation. Enrich it at the end of the same monitoring round. Compare observations up to 45 seconds apart on the same Windows adapter and IP family with different IPs. DNS checks share the Windows resolution context. Require an active alert and matching current evidence to count a second affected site. Treat handshake negotiation separately from other connection failures. For timing comparisons require a measured value and an established history on the peer. Timing evidence breaks the first response into TCP setup, TLS negotiation and waiting after TLS. A long phase is descriptive and cannot prove a cause.

For network-related incidents, use the Windows best route and send two echo requests per eligible gateway, at most four gateways and two concurrent probes with four seconds per gateway. Skip link-local and invalid addresses. Missing replies never identify a faulty operator. Save the initial explanation if interrupted. The seven-day recurrence list counts confirmed openings grouped by site and condition. Repeated samples and recoveries do not count. Monitoring gaps may separate confirmations of one underlying problem.
