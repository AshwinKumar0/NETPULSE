# NetPulse requirements review

Initial review following Q68. Explicit selections take priority over defaults. The original project remains untouched.

| Finding | Resolution or next validation |
|---|---|
| One probe can observe symptoms but cannot establish ISP-wide impact. | Scope all summaries to tested targets, interface and time. Keep operator attribution provisional when the active upstream is unverified. |
| Intermittent manual runs can leave empty seasonal groups. | Use fixed fallback and show missing coverage. Do not fill gaps with a different interface or family. |
| Filtering unhealthy data can hide persistent declines. | Separate healthy training history from the full trend series and compare against a stable reference. |
| Retention may remove evidence used for a verdict. | Save versioned summaries and flag expired source data. Never silently recalculate past verdicts. |
| Scheduled checks, updates and alert recovery depend on application lifetime. | Stop them at exit. Treat gaps as unobserved intervals. |
| Full offline use and small portable size compete. | Test pywebview with and without installed WebView2, then compare Qt if needed. Validate mixed display scaling and clean shutdown. |
| A complete product and a usable first release have different scope. | First deliver a one-host manual check with real timings, SQLite history, dashboard and JSON export. Keep automation, advanced inference and commercial packaging phased. |
| Unrestricted app access and local storage do not imply consent to external sharing. | Retain explicit privacy choices, local-only storage by default and redacted exports. |

## Outstanding evidence

Research metric definitions and application guidance before assigning numerical thresholds. Calibrate baseline coverage, retries and bandwidth budgets on representative workloads. Validate host startup and resource use on clean Windows installations. No prototype or field measurements are claimed in this review.