# NetPulse desktop framework evaluation

Q54 • 16 December 2026 • Recommendation pending prototype validation

## Recommendation

Prototype pywebview with Edge Chromium first. Keep PySide6 with Qt WebEngine as the fallback if the Windows runtime requirement makes portable deployment unreliable. Keep the FastAPI contract and bundled React assets identical across hosts. This evaluates the desktop window only. The Python diagnostic engine, FastAPI, React, TypeScript and SQLite decisions stand.

## Decision criteria

Both editions must run offline without a user installing Python, Node.js or a browser. The portable edition should run from an extracted folder as a standard user without installing shared components. Both must remain responsive during probes and stop the local backend and all checks when closed. Prioritize these requirements over archive size.

| Candidate | Packaging and offline use | Maintenance and runtime considerations | Commercial distribution |
|---|---|---|---|
| pywebview | Shares installed WebView2 or uses a bundled fixed runtime. Requires compatible .NET Framework. Specify Edge Chromium and reject legacy fallback. | Python owns the window and can manage FastAPI directly. Keep the GUI thread free. Using installed WebView2 saves shipping a browser but still launches renderer processes. | BSD-3-Clause wrapper. Preserve notices and check Microsoft redistribution terms. |
| PySide6 + Qt WebEngine | Ships Qt, Chromium components, helper executable and resources. Independent of system WebView2. | Python owns the host. Useful for extensive native widgets. Additional Qt packaging and browser updates for a mostly React interface. | Check precise Qt modules, LGPL obligations or commercial terms, plus Chromium notices. |
| Electron | Ships Chromium and Node.js plus the packaged Python backend. Predictable offline rendering without WebView2. | Coordinate Electron and a separate Python process. Maintain packaged Chromium, Node and Python dependencies. Good fit if Electron integrations become important. | MIT framework. Retain license and review third-party notices. |
| Tauri | Uses WebView2 on Windows. Supports offline installers and fixed runtimes. Include the packaged Python API as a sidecar. | Adds Rust tooling and sidecar lifecycle management. Its small host alone does not represent the full NetPulse package. | MIT or Apache-2.0 framework. Review plugins, sidecar dependencies and runtime redistribution. |

## Deployment and performance

For the installed edition, detect WebView2 and support offline Evergreen installation. For a fully portable pywebview build, test a fixed runtime using WEBVIEW2_RUNTIME_PATH without installing anything. Keep that runtime patched with app releases. Microsoft lists over 250 MB for fixed runtime binaries. That figure is separate from compressed installer size, the Python environment and React assets.

Sharing WebView2 can reduce download and disk size. It does not establish lower RAM use or faster launch. Qt and Electron ship their own rendering components. All four execute the same network checks through Python. No comparative NetPulse binaries have been built or timed. No numerical memory or speed ranking is justified.

## Phase 0 verification

1. Build a release-mode dashboard and the same Python API for each candidate measured. Use a minimal isolated Python environment. Exclude unused GUI dependencies.
2. Test clean Windows machines offline with and without WebView2, including standard-user portable launch. Check prerequisites, first-run messages, UI rendering and startup after moving the folder.
3. Measure compressed distribution and extracted bytes separately, including any required runtime. Record OS build, CPU, RAM and runtime versions. Time launch to a usable dashboard with the API ready. Separate cold and warm starts.
4. Replay identical observations, chart updates and report loads. Sample total private memory and CPU across the entire process tree at idle and under load. Record UI response delays and repeat runs before comparing medians and ranges.
5. Close during a diagnostic and verify cancellation, preserved partial results, no orphan processes and no listening API. Verify the desktop API rejects unrelated sessions.
6. Advance pywebview if both editions pass. Compare Qt if offline portability or lifecycle tests fail. Reconsider Electron or Tauri if their integration advantages justify the extra runtime or tooling. Review the complete dependency inventory and distribution terms before shipping.

## Primary references

- pywebview [renderers](https://pywebview.flowrl.com/guide/web_engine), [runtime path](https://pywebview.flowrl.com/api/), [packaging](https://pywebview.flowrl.com/guide/freezing) and [license](https://github.com/r0x0r/pywebview).
- Microsoft [WebView2 distribution options and fixed runtime size](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution).
- Qt [WebEngine deployment](https://doc.qt.io/qt-6/qtwebengine-deploying.html), [WebEngine licensing](https://doc.qt.io/qt-6/qtwebengine-licensing.html) and [LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations).
- Electron [runtime](https://www.electronjs.org/docs/latest/) and [license](https://github.com/electron/electron/blob/main/LICENSE).
- Tauri [Windows deployment](https://v2.tauri.app/distribute/windows-installer/), [Python sidecars](https://v2.tauri.app/develop/sidecar/) and [license](https://github.com/tauri-apps/tauri).