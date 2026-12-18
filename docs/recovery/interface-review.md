# Recovery dashboard review

Scope: Flask, HTML, plain JavaScript and CSS in the recovery, activity and
point-in-time views. The project instructions are in README (1).md. The review
compared the previous dashboard at f1c5548 with the integrated recovery flow.

| Domain | Evidence | Result |
|---|---|---|
| Layout | frontend/style.css, Chrome at 320, 390, 640, 691, 821, 1024, 1101 and 1440 px | No page overflow. Tables stack on narrow screens. |
| Typography | frontend/style.css and recovery screenshots | Tabular numbers, wrapping identifiers and legible controls at 320 px. |
| Colors | Computed foreground and background of visible text on the verified recovery page | Lowest measured ratio 5.60 to 1 in light mode and 7.14 to 1 in dark mode in this state. |
| UI | Confirmation, cancel, restored and incident states | Only the selected action runs. The dialog identifies the affected copy. |
| Accessibility | Enter, Escape, label checks and retry after a simulated connection error | Partial keyboard verification. No full assistive technology audit. |
| Writing | Dedicated writing skill unavailable | Not reviewed independently. |
| Motion | Dedicated motion skill unavailable | Not reviewed independently. |

| Severity | Domain | Previous location | Before | After | Why |
|---|---|---|---|---|---|
| Medium | Layout | frontend/index.html, data verification | Wide tables scroll inside sections | Small screens show labeled field pairs | Both versions of each row stay visible. |
| Medium | UI | frontend/script.js, render | Missing copy and damaged copy both read as unverified | Distinct initial, verified and damaged states | The next recovery step depends on the condition. |
| Medium | UI | frontend/script.js, run | Confirmation names the operation but omits the exact SQL | Dialog displays the target and operation | The operator can check destructive changes before confirming. |

Verification in Chrome used a private MySQL server. Take a full backup, restore,
cancel a drop, then simulate each case and restore after each. Inspect the orders
definition, run PITR and export the activity CSV. All succeeded without JavaScript
errors. A separate check exercised the error and retry states. CSS zoom at 200%
and an RTL overflow check passed on all three views. Browser-native zoom,
translated layouts and screen reader behavior were not verified. The review
covered the implemented English desktop and mobile flows.

The follow-up Chrome test in testing/browser_demo.py uses the project's Flask
test client and a temporary MySQL 8.4 instance. It verified system appearance
changes, preference persistence after reload, the two explicit palettes, four
incident comparisons, PITR, all six filter options and reopening comparisons
after a reload. Width checks covered 320 to 1440 CSS pixels. A separate
keyboard check confirmed the arrow keys switch the active theme.

![Order total before and after recovery](compare-dark.png)

**Verdict: Approve** for the classroom demonstration.
