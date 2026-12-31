# Run time

Read by `/feature-workflow` from the end of B2 to `Final report`. The clock, rates and targets live only here.

## Clock

- Starts when `02-solution.md` has the user's pick (auto pilot: when it has `Status: done`; plan mode: when the user
  approves the plan, so B3 has no row). Stops just before `Final report`.
- Take times with `date '+%F %T'`, never from memory. Write them at once into `DIR/timing.md`:

  ```markdown
  Estimate: <n> min; target: <30 or 45> min

  | Step | Start | End | Waiting for the user |
  |---|---|---|---|
  | B3 | <time> | <time> | 0 min |
  ```

- One row per step and per B4 batch; the B6 fix round and each `Fix loop` round get their own row. B5 and the B6 review
  overlap, so the total is the last End before B7 minus the first Start, not the sum of rows.
- Under the table, write `Baseline: <s> s, <done, unfinished or skipped>` and one
  `Batch check <batch or B6>: <s> s, <n> fix rounds` line per check. The baseline runs beside the steps and never counts
  in the total. A batch check lies inside the rows above, so it does not count again.
- A question in the middle of the run: take the time when you ask and when the answer comes, and add the minutes to
  `Waiting for the user` of that row. Waiting does not count toward the target.
- Resumed run: add a row `resumed` and leave the gap since the last time in the file out of the total.
- A plan without an `Estimated size` line (an older plugin version made it): keep the clock, write
  `Estimate: none; target: none`, and give no late notice.
- B7 gets a row but does not count toward the target: it runs only on request and depends on the device.

## Estimate

`fw-3-plan` writes `Estimated size: <n> lines of code, <m> lines of docs` (added lines, tests included) into
`03-plan.md`. After B3, compute the minutes:

| Part | Minutes |
|---|---|
| B3 | 7 |
| B4, code | lines / 280 |
| B4, docs, prompts and skill files | lines / 70 |
| B5 and B6 with one fix round | 9 |

The rates are medians of `fw-4-implement` runs of December 2026 (11 runs on Rust code, 217-495 lines per minute; 19 on
skill files and their tests, 12-139). The number of rows or commits does not predict time: 26 rows took 60 minutes, 38
rows took 30. When `timing.md` files of later runs disagree, change the rates here.

## Target

- Estimate up to 30 minutes: target 30. Above: target 45.
- Estimate above 30: before B4, tell the user in one line the estimate and what makes it long. Above 45: also name the
  rows that could ship first as their own story. Do not wait for an answer; go on to B4.

## Late run

At each End in `timing.md`, add the time used so far (without waiting) and the estimate of the parts left. The first time
the sum passes the target, tell the user at once:
`Late: about <n> min, target <target>; <step> took <x> min, estimate <y>`.
Then go on to the end. Drop no check, finding or test to catch up.

## Report

`Final report` shows the table of `timing.md` with minutes per row, then the total without B7, the waiting time and the
target. For a late run, add the step that cost the most over its estimate.
