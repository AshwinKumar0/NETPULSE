# NetPulse 1.5.5 • Windows release candidate

For Setup, close NetPulse, run the installer and open NetPulse from Start. Reinstalling preserves the data folder. Uninstalling also keeps local history in %LOCALAPPDATA%\Programs\NetPulse\data. Back up this folder before upgrades.

For portable use, extract the entire ZIP to a writable local folder. Start NetPulse.exe beside _internal. If WebView2 is missing, install the Evergreen Runtime from https://developer.microsoft.com/microsoft-edge/webview2/ and retry Setup. This unsigned preview requires Microsoft Edge WebView2 and Windows ping.exe, curl.exe and tracert.exe. No separate Python or Node.js installation is required.

## Command center

Select an endpoint, service or event to inspect the latest sample for that host. Run check starts Quick diagnostics without replacing monitored targets. New check accepts a URL for a one-time Quick, Standard or Deep check of the HTTPS host. Paths and query strings are ignored. Open View attempts for Ping evidence or save the report from Overview. Find prior results in Reports → Saved checks. Scroll the path map with the wheel, zoom with + and −, drag to pan or use arrow keys when focused. Fit restores the whole map. Diagnostics opens the full mode and reference controls. Incidents opens the incident timeline. Choose Find (Ctrl+K) to search all views. Press Alt+Left to return to the previous view. Settings opens appearance, monitoring, diagnostics, notifications and privacy. Pause or resume with the status control.

The logical diagram uses Windows route information and an offline destination ASN lookup. It does not infer intermediate hops or actual link traffic. A moving pulse marks new data for the selected site. For hop measurements use Deep. Drag panel dividers or focus one and press an arrow key. Small windows stack panels. Hover the response chart or use left and right arrows on it to inspect recent readings.

## Workspaces

Use Find to find the 50 screens. Select Diagnostics, then New check to enter a hostname. A saved check opens in Overview. Full evidence keeps the detailed report available from Diagnostics. Run check on the topology keeps monitored hosts unchanged. Click a service or event to select it, or double-click to open its history.

Reports includes Saved checks, Exports, ISP report and Management report. Open Saved checks to choose a different report. Older records can lack newer fields. Opening a saved report does not repeat any tests. The live status strip always describes monitoring. The check timestamp above diagnostic evidence identifies the saved run.

The settings gear changes appearance immediately. Theme, density, motion, panel sizes and workspace restoration use appearance.json in the local data folder. Online verification resets to off each session. The previous executable has its own data directory and does not receive new checks from this copy.

## Automatic monitoring

NetPulse starts with example.com and example.org. Command Center Run check and New check leave monitored sites unchanged. Submitting a replacement pair in Diagnostics changes the target and optional reference. The dashboard remembers them across restarts. Only monitor destinations you are permitted to check. Opening a saved report does not change the target. Pause or resume from any page. Pause persists across restarts. Closing NetPulse stops all monitoring. A manual check takes priority.

Open Targets in Find to add, remove or promote any site. The total limit defaults to six and can be set from 2 to 32. Two sites are checked at a time. Removing the primary promotes the reference first, otherwise the first remaining site alphabetically. Removing the final site leaves monitoring idle across restarts. One-time checks and saved reports remain available. Select a site to see one hour, 24 hours or seven days of history for the current target. Each minute NetPulse resolves the name, sends three pings and makes one direct HTTPS HEAD request to the first eligible address. It skips redirects and speed tests. One-hour charts show individual readings. Longer views show peaks in 8-minute or 56-minute intervals. The large number shows the last reading. A missing reply can reflect filtering. HTTP 4xx means the server responded, even if it denied the request.

Two consecutive matching failures confirm an in-app alert. Two clear readings confirm recovery. Timing alerts learn from at least eight comparable readings on the same adapter, address and HTTP status. Gaps over three minutes interrupt confirmation. Alerts apply only to the monitored endpoint. Review the most recent 30 events in the selected period. Monitoring samples stay in data/monitoring.sqlite for seven days, separately from manual reports. Cleanup runs at launch and with each sample.

## Health and management reports

The dashboard shows the last 24 hours. Health is the percentage of known checks with HTTP 2xx or 3xx and no detected issue. A site needs three known checks to score. Each scored site counts equally. Unknown samples and gaps are excluded. A 4xx can reflect access rules or a rejected HEAD request. The score describes checks from this PC and cannot establish contractual uptime. Review coverage counts and the incident timeline alongside it.

Windows notifications are enabled for confirmed incidents and recoveries. They include the hostname and can be disabled in the dashboard. Windows notification settings or Do Not Disturb can hide them. The timeline remains available. NetPulse updates data/NetPulse-management.html after each completed cycle. Use Management report to save a printable HTML copy. Review hostnames before sharing.

## Automatic investigations

Open Investigation in Find and select an incident to see the evidence at confirmation, confidence, suggested contact and next step. NetPulse compares the same monitoring cycle across sites, separates IP families and adapters, and uses the Windows resolver for DNS comparisons. For connection or timing incidents it can send two pings per eligible gateway, up to four gateways. No speed test or full Deep check runs automatically. A gateway that ignores ping may still forward traffic.

Repeated alerts lists conditions confirmed at least twice for the same site in seven days. A continuing problem can be confirmed again after a monitoring gap. The report includes these counts and the last 24 hours of investigations. The assessment is a troubleshooting lead. Check the evidence before assigning responsibility.

## Manual checks

The Target hostname field starts with example.com. Click Run check to use it or replace it with one hostname and press Enter. Enter only the hostname without protocol, path or port. If you clear the field and click Run check, NetPulse asks for a target and returns focus to the field. Manual diagnostics start when you submit. Use only where direct checks are permitted.

| Mode | Target pings per address | Additional checks | Run budget |
|---|---:|---|---:|
| Quick | 3 | System lookup, HTTPS and certificate checks | 20 s |
| Standard | 8 | Quick plus direct A and AAAA queries to one configured resolver | 35 s |
| Deep | 20 | Six DNS record types across up to two configured resolvers, encrypted DNS when supported, a separate TLS handshake, traceroute, offline ASN lookup and a bounded speed sample | 75 s |

Every mode checks the first eligible IPv4 and IPv6 address returned by Windows. Other DNS answers are shown as evidence only. HTTPS uses a direct HEAD request to the root path, with certificate validation and no proxy. Automatic HTTP follow-ups apply to every mode. Direct DNS can differ from Windows policy and caches. Select Quick to avoid direct resolver queries.

## Reading results

- Complete means collection finished. Individual methods can still fail. Stop saves partial observations.
- A missed echo is counted only when Windows reports a timeout. Tool errors and unrecognized or localized output are excluded. The percentage describes ICMP nonresponse, not application packet loss.
- RTT variation is the average absolute change between adjacent measured round trips. Missing replies break pairs. Values reported as under 1 ms have no exact timing. Short samples are descriptive only.
- An asterisk marks a missing trace reply. The map uses DB-IP Lite with IPtoASN as a fallback. Raw trace observations retain the original IPtoASN labels. No hop address is sent to an external ASN service. These estimates cannot establish the selected BGP upstream or assign blame. The route command emits results after completion. Cancelling it may leave no route rows.
- Findings use qualitative rules with follow-up suggestions. No learned baselines or numerical confidence scores are active.

## DNS and TLS

Choose a mode and click Run check. No resolver addresses, keys or trust settings are required. Earlier reports retain the evidence available when collected. Run a new check to see the new panels.

Quick uses Windows DNS. Standard checks the target's A and AAAA records through one configured resolver. Deep uses up to two and adds NS (name servers), SOA (zone information), CAA (certificate policy) and HTTPS (service options). Expand DNS records to see aliases, response codes and cache lifetime. NODATA means no answer of that type. NXDOMAIN means the resolver says the name does not exist. A timeout means there was no timely reply. A missing AAAA or CAA record alone is not a fault.

Deep also tries DNS over TLS and HTTPS for A records when a recognized Google, Cloudflare or Quad9 public resolver is already configured. There is no public fallback. The DNSSEC indicator reports the resolver's AD flag. NetPulse does not independently validate the chain of DNS signatures or directly contact authoritative name servers.

All modes use Windows curl certificate verification. Inspect requested hostnames, issuer, subject, SHA-256 fingerprint and dates when available. Some Windows curl versions or rejected handshakes may not provide certificates. The 30-day warning is separate from the trust result. Days remaining are frozen at check time. Compare issuer changes against earlier verified requests for the same hostname, address and adapter. Routine renewal can change an issuer.

Deep opens an additional verified TLS connection to each original target and reference address to record protocol, cipher and certificate agreement. This uses Python TLS and may produce different results. Neither check disables verification. A failure warrants checking the PC clock, name and site trust chain. Review DNS data and issuer names before sharing reports.

## Local connection

All three modes check the local connection automatically. Read the three cards from left to right.

1. This PC shows the selected adapter, average CPU use and memory use at the end of the measurement. An adapter name describes the connection Windows selected or HTTPS used.
2. Router gateway shows replies to up to three separate pings per distinct next hop on the target routes. A direct or tunnel route may have no gateway. If target DNS fails, NetPulse tries a unique preferred default for each available address family. Unusable attempts are excluded from the reply fraction.
3. Target website shows whether an HTTP response arrived. A router can forward traffic while ignoring pings. If both the router and site are silent, try another website and check the cable or Wi-Fi. Repeat on the same connection before escalating.

Open Adapters, gateway samples and DNS to inspect individual attempts, addresses, DNS servers, local traffic, link speed and MTU. Link speed describes the connection to the local network. The traffic rates include all applications during the check. Neither value measures maximum Internet speed.

A connection change warning means the before and after snapshots differ or the observed HTTPS adapter disagrees with the Windows route. Repeat on a stable connection. Such runs are excluded from historical timing comparisons. Very brief switches between snapshots may be missed. VPN and virtual adapter labels are estimates. NetPulse reads proxy indicators only and uses direct HTTPS.

Earlier checks have no local panel. Run a fresh check for this evidence. JSON exports include local IPs, DNS servers, route details and device counters. The ISP text report includes the gateway reply summary without the local address list. Review either file before sharing.

## Network path and location

Every check includes offline ASN and approximate location lookups. Select a target or reference card to view that destination. Country flags, city, region and time zone describe an estimated location. Select a map pin for its details. Zoom with + and - and drag the map to pan. Reset returns to the world view. Open All recorded addresses for additional DNS answers and follow-up addresses. Private and reserved addresses stay local and have no geographic coordinates.

Deep includes a speed sample by default. Clear Test speed and stability before running on a metered connection. It uses speed.cloudflare.com, which sees your public IP. NetPulse requests two 4 MiB downloads and sends two 2 MiB generated zero buffers. Protocol overhead is extra. The test uses a single stream with a nominal 67.11 Mbps rate limit. It runs after the main checks if at least 21 seconds remain. Times include request and response delays after connection setup. Blocked ping, older curl versions or quick transfers can leave loaded latency unavailable. Larger delays during transfers can suggest queueing. Repeat when the network is otherwise quiet before drawing conclusions. Quick and Standard skip transfers.

Choose Deep for traceroutes to the target and optional reference, separately for IPv4 and IPv6 when available. Compare the ping results and hop bars for each family. Select a hop to see its details. A rise of at least 20 ms is flagged for review. A later drop of more than half the rise suggests a temporary spike. The assessment recommends next steps without assigning fault to a router. History compares visible hop positions on the same adapter to the same IP. The first visible public network may be an ISP, a VPN or a transit network. A next visible network is only a possible peer or upstream. An ASN identifies a network, and multiple addresses can share it.

The map connects consecutive replies with known coordinates. These lines do not establish a physical route. Domestic and international estimates use the visible countries, starting at the first public hop. Distance is a straight line from that hop to the destination estimate. Cloud and CDN providers may serve the same IP from many cities using Anycast. Database locations can be far from the server that replied. A radius is shown only if supplied by the data provider. Low and Approximate are qualitative labels. Network type is inferred from operator names or known ASNs.

Read hop times from left to right in the table. Each value measures a round trip from your PC. A jump that persists to the final destination deserves another test. A slow intermediate reply followed by fast replies is insufficient evidence of congestion. Compare a repeat run and try another connection. Use ISP report to save a text summary for review before sending. NetPulse never sends the report for you.

The app compares up to 30 prior completed summaries for the same target, mode, site role and IP version. Route sequences require completed traces to the same address over the same adapter. Gaps and updated database mappings can change a visible path. Reports from older versions gain a local map on opening. They have no original location snapshot.

### Hybrid data and privacy

The Windows folder includes the databases, flags and map. No account or API key is required. After a completed check, if a database month is old, the app attempts an HTTPS refresh from DB-IP in the background. A refresh may transfer tens of megabytes. No measured addresses are sent for database updates. The last working database stays available if an update fails. Leave the app open to allow updates to finish.

Verify online with RIPEstat is optional and off by default. Enabling it applies to subsequent runs in this session. It sends the public target and reference destination IPs and derived prefixes and ASNs to RIPEstat after measurements. The provider can also see your connection IP. NetPulse does not submit private addresses, hostnames or intermediate hops. Online verification adds up to 24 seconds. Opening History does not trigger online checks.

Online results can include an independent MaxMind GeoLite country and city estimate, BGP origin and neighbours, route visibility, announcement and withdrawal counts for the available portion of the previous day, registry and abuse contacts. RPKI checks whether the single observed origin is authorized to announce a prefix. Missing or invalid information needs verification with the provider. These are snapshots on each enabled run, with no continuous monitoring between runs.

IP geolocation and ASN data by DB-IP (https://db-ip.com) under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Map data from Natural Earth. Online data by RIPEstat includes GeoLite data created by MaxMind, available from https://www.maxmind.com.

## Comparisons and confirmation

Standard and Deep offer an optional reference hostname. Leaving it blank sends no reference traffic. Enter a different hostname to check its system DNS and direct HTTPS HEAD request alongside your target. Only verified 2xx references on a matching adapter and IP family at a different IP qualify. Even different addresses may share infrastructure. Do not infer a provider fault from this comparison.

### How to read the comparison

1. Read the message at the top. The target is the site you are investigating. The reference is the second site you chose for comparison. History lists both names together.
2. Read Original response, then Final response. HEAD asks for headers only. An HTTP 301 or 302 points to another address. NetPulse follows it automatically. An HTTP 405 means the server rejected that method. NetPulse retries once with a lightweight GET and discards the body. A final HTTP 200 means the request succeeded. An unsuccessful final code still confirms the server replied.
3. Compare one row at a time. The bars measure the original requests. Extra requests are excluded. Shorter bars mean less time. DNS finds the address. TLS sets up encryption. Time to first reply includes connection setup and TLS, so adding these rows together would double-count time. NetPulse does not load the full page.
4. Deep pings and traces both sites. It suggests example.org (example.com if the target is example.org). Clear Compare with to skip the reference. Standard only pings the target and local gateways. Open Connection details for addresses and adapters, or Technical measurements for individual attempts.

### Automatic checks

NetPulse follows up to five redirects within an eight-second follow-up budget and the overall run deadline. It keeps HTTPS on port 443, checks certificates, blocks credentials in redirect addresses and stops at loops. A different hostname needs a public address in the original IP family. A GET requests the same address that refused HEAD and sets a 1 KiB body limit. If a server redirects that GET, NetPulse continues with GET. A second 405 ends the check.

Open Connection details to see individual steps. Export JSON includes response codes, hostnames, addresses and timing details. Redirect paths, query strings, headers and response bodies are not saved. If an older comparison has no final result, click Run comparison again to create a fresh report using the original sites and mode. Opening a saved report never contacts those sites.

### Retries and historical results

Standard and Deep automatically repeat one failed system lookup and retry a connection failure, transport timeout or TLS negotiation failure once per address within the existing run budget. Certificate rejections end that request. Automatic checks for 301, 302 and 405 are separate from transport retries. Both attempts are retained. Expand Evidence under a finding to inspect its observations. Confidence applies to that statement alone.

The historical baseline compares TCP readiness, TLS duration and time to first byte with up to 30 earlier matching checks over 30 days. Match requires the same probe, hostname, mode, IP address, address family, interface name, time zone and successful HTTP status. The comparison needs verified direct HTTPS HEAD responses. Incomplete runs and retried lookups are excluded. The first eligible check may have no history. An IP or adapter change may also leave the comparison empty.

MAD is the median absolute deviation from the median. A short history or a change in latency alone never triggers a fault verdict. No seasonal thresholds or learned alerts are active. Results store their original comparison snapshot, including prior sample times, timings and run IDs. Exported JSON may include these and the reference hostname.

## Local history

History reopens saved checks without new traffic. Reports are local and contain hostname, network addresses, DNS servers and adapter details. Review all files before sharing. JSON includes detailed network evidence. The ISP text withholds private intermediate hops but can include destination addresses, adapter labels and site names. Management HTML includes monitored sites and incident information. Protect the data folder beside the executable. No automatic expiry or synchronization is enabled.

Earlier versions remain separate. The portable ZIP starts with an empty history. To carry history over, close both versions, back up the previous release and copy its data folder to a fresh NetPulse folder before first launch. Do not overwrite existing history.

ASN data source — https://iptoasn.com/ under the Open Data Commons Public Domain Dedication and License v1.0. The local import date is shown in the path panel.
