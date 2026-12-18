> **Live app** — Follow [the current development guide](../CONTRIBUTING.md). The notes below refer to the older demo only.

# NetPulse interactive prototype

Open NetPulse.html (archived) in a desktop browser. This file includes React, styles, icons and the Inter font. No server or internet connection is needed. The interface uses only fictional measurements, including its connection status. No probes run.

## Walkthrough

1. In Overview choose a latency range and hover over the chart. Select View results for the two degraded services.
2. Open YouTube to inspect the evidence and follow View network path.
3. Select Live diagnostics and Configure run. Choose a service or all 12. Quick, Standard and Deep change replay speed only. Stop an active replay to keep partial results.
4. Reopen the run from History or download JSON from Reports. The Overview always shows the fixed demonstration snapshot. History and appearance preferences use browser storage where available.
5. Switch theme in the top bar. Open Settings to change spacing.

## Development

In this folder run npm ci, npm run build and npm test with Node.js and Chrome installed. The test uses a temporary offline Chrome context, writes preview.png and checks desktop and small-screen widths. The build overwrites only the generated HTML.

The desktop host, real network adapters, SQLite, background scheduling, detachable panels and additional export formats are outside this prototype. Browser viewport checks do not establish multi-monitor or Windows DPI behavior.
