# NetPulse measurement standards review

First milestone • 16 December 2026 • Design evidence, pending implementation tests

## Scope and decision

For one hostname, report measured outcomes and timings separately. Distinguish an unsuccessful operation, an unavailable observation and a valid negative response. Where no validated performance limit exists, show the measurement and mark performance unrated. A completed connection can still be slow. A successful request to one resource cannot establish application-wide health.

The references below define metrics or protocol behavior. The display and storage decisions are NetPulse proposals. [ITU-T Y.1540](https://www.itu.int/rec/T-REC-Y.1540/en) covers IP transfer and availability parameters. A single workstation test does not establish compliance with an end-to-end service objective.

## DNS and address selection

[DNS negative responses, RFC 2308 §2](https://www.rfc-editor.org/rfc/rfc2308.html#section-2) and [resolution failures, RFC 9520 §2](https://www.rfc-editor.org/rfc/rfc9520.html#section-2) distinguish valid negative answers from resolver failure.

- Store query name, type, resolver or system lookup method, duration, observed response code, aliases and answers where available. A system lookup that exposes no response code must not be assigned a guessed one.
- A valid NODATA answer for AAAA and a usable A record mean that this query produced no IPv6 address. Continue IPv4. Do not infer a broken IPv6 path.
- Keep NXDOMAIN, SERVFAIL, timeout and local errors distinct. Check aliases and referrals before classifying an empty response. Retain whether the timing reflects system resolution or a direct resolver test.
- [Happy Eyeballs v2, RFC 8305](https://www.rfc-editor.org/rfc/rfc8305.html) describes overlapping address-family activity. Keep forced-family measurements separate from the user-facing connection attempt. Never add isolated test durations to claim an observed fallback delay.

## ICMP and timing statistics

[Round-trip delay, RFC 2681 §4](https://www.rfc-editor.org/rfc/rfc2681.html#section-4) accounts for undefined observations in percentile calculations. NetPulse will label statistics computed only on replies as conditional on success. They are a different summary.

- Record sent, received, unmatched, timed-out and locally failed attempts separately. Count a matched reply once. Report timed-out probes as ICMP nonresponse, with timeout and denominator. Exclude unsent probes. Mark interrupted trials separately.
- With zero replies, RTT statistics are unavailable. With zero eligible probes, the nonresponse percentage is unavailable. Never substitute zero milliseconds for a missing reply.
- [IP packet delay variation, RFC 3393](https://www.rfc-editor.org/rfc/rfc3393.html) uses one-way delay. Label the local metric mean absolute consecutive RTT change. Use only adjacent successful probes, without bridging a missing sample. Do not label this as standards-based one-way jitter.

## HTTPS identity and phases

[Service identity, RFC 9525 §6](https://www.rfc-editor.org/rfc/rfc9525.html#section-6) governs endpoint identity checks. For a hostname request pinned to a resolved IP, preserve the intended hostname for TLS identity verification and HTTP authority. Keep certificate failure, connection failure and HTTP refusal distinct.

[HTTP semantics, RFC 9110 §15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4) defines 403 refusal. A responder can be an intermediary. Report the response independently of whether the requested resource was accessible.

Timing example for a fresh, direct, single-hop HTTPS connection over TCP. The [libcurl TLS completion](https://curl.se/libcurl/c/CURLINFO_APPCONNECT_TIME_T.html) and [first-byte](https://curl.se/libcurl/c/CURLINFO_STARTTRANSFER_TIME_T.html) counters both start at the operation origin. These are examples of API semantics, not a library selection.

| Event | Illustrative elapsed time | Interpretation |
|---|---:|---|
| Resolution complete | 20 ms | Lookup completed |
| TCP ready | 70 ms | 50 ms after lookup |
| TLS ready | 110 ms | 40 ms after TCP |
| First response byte | 260 ms | 150 ms after TLS, including request transfer and network delay |
| Transfer complete | 310 ms | 50 ms after first byte |

The elapsed total is 310 ms. Do not sum cumulative counters or claim 150 ms of server processing. Preserve timing origin and per-hop observations. Do not apply the simple subtraction model across redirects, reused connections, proxies or overlapping operations. Mark unobserved phases unavailable.

## Vendor guidance and rating limits

[YouTube viewing requirements](https://support.google.com/youtube/answer/78358?hl=en) give recommended sustained speeds of 5 Mbps for 1080p and 20 Mbps for 4K. These apply to video delivery. They cannot rate a homepage request, an ICMP response or an unrelated speed test. Keep them out of first-milestone health verdicts.

Before activating a numeric rule, register its scope, source, sample eligibility, cutoff, exclusions, pilot outcomes and review date under Q41. Test against matched healthy and impaired runs. No general latency, jitter or availability thresholds were approved by this review.

## Deterministic acceptance examples

| Fixture | Expected interpretation |
|---|---|
| A succeeds, AAAA returns NODATA | IPv4 available for testing. No IPv6 path verdict. |
| Completed ICMP attempts in ms: 20, 24, timeout, 40 | 1 of 3 unanswered. Reply-only median 24 ms. Mean absolute consecutive RTT change 4 ms from one eligible pair. |
| No ICMP responses, HTTPS 200 | Successful resource request, ICMP nonresponse, cause unresolved. |
| Certificate mismatch | Preserve the TLS error. No HTTP status inferred. |
| Valid TLS and HTTP 403 | Responder reached, access refused. No cause inferred from the status alone. |
| Reused connection with no new handshake | No new TLS duration. Never substitute a measured zero. |