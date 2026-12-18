# Before editing

Use [the branch workflow](CONTRIBUTING.md) and [status tracker](PROJECT-PLAN.md). Start from main on a new codex/ branch. Use synthetic data only. Keep real hostnames, reports, keys and installers out of Git. Avoid live diagnostics. Report observed results and remaining uncertainty. Never merge, publish or change permissions without owner approval.

# NETPULSE design workflow

Apply these steps in order to every NETPULSE UI, UX and frontend decision, including dashboards, reports, visualizations and small component changes. Keep the work proportional to the change. A small fix can use a short brief and an existing style tile. Carry out the steps without requiring the user to supply references or approve each step.

The workflow comes from Kevin Powell’s [How to make AI-built websites actually look good](https://www.youtube.com/watch?v=QgX6vq4cYV8). The product-specific guidance below follows [the NETPULSE visual design system](05-interface.md#netpulse-visual-design-system-q56).

1. **Write the brief and the content** ([01:06](https://www.youtube.com/watch?v=QgX6vq4cYV8&t=66s)). Identify the person, task, decision and success criterion. Write the actual labels, explanations and actions before arranging the screen. Design for experienced network engineers and IT operators. Lead with affected scope, measured changes, baseline, timestamp and confidence. Use precise DNS, TCP, TLS, HTTP and ICMP terminology. Include missing, partial, loading, failure and recovery states where relevant.
2. **Collect inspiration** ([02:49](https://www.youtube.com/watch?v=QgX6vq4cYV8&t=169s)). Inspect the current app and relevant project examples such as [Command Center](docs/command.png) and [diagnostic evidence](docs/diagnostics.png). For new directions, gather additional relevant examples. Identify specific ideas worth adapting, such as paired values on a common scale or a readable incident timeline. Keep the composition original.
3. **Make a style tile** ([07:00](https://www.youtube.com/watch?v=QgX6vq4cYV8&t=420s)). Before building a new visual treatment, create a compact visual sample with representative NETPULSE content. Show typography, spacing, colors, controls, focus and status states, plus a realistic chart or evidence row. Compare alternatives when exploring a new direction. Reuse established samples and [theme tokens](prototype/styles.css) for familiar patterns.
4. **Build the interface** ([11:20](https://www.youtube.com/watch?v=QgX6vq4cYV8&t=680s)). Implement the selected direction in the live frontend sources under `prototype/`. Keep measurements, units, timestamps, confidence and supporting evidence connected. Preserve the distinction between live monitoring and saved reports. Make essential actions accessible by keyboard. Adapt to available space without obscuring the result.
5. **Refine the rendered result in code** ([16:00](https://www.youtube.com/watch?v=QgX6vq4cYV8&t=960s)). Run the interface and inspect actual output at narrow laptop and wide desktop sizes in both themes. Exercise long hostnames, incomplete readings and realistic incidents. Check focus, contrast, wrapping, alignment, chart gaps and live updates. Adjust the CSS and components directly, rebuild and verify the changes. Report any visual checks that could not be completed.

## Preserve the identity

- Keep NETPULSE’s pulse mark, blue and cyan palette, dark navy surfaces, light theme, Inter typography and tabular digits. Reserve color for meaningful distinctions and pair it with words or icons.
- Let the diagnostic task determine the layout. Use aligned comparisons for differences, timelines for events and clear evidence tables for technical detail. Avoid generic card grids, decorative gradients, oversized headlines and repeated badges that compete with the data.
- Prioritize professional workflows and visible evidence. Use compact tables, aligned units, clear hierarchy and restrained technical diagrams. Avoid mascots, oversized headings, neon decoration and beginner tutorials. Distinguish measured facts from possible causes and leave missing measurements visibly missing.
