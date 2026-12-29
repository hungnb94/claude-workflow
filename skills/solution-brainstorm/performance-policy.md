# Performance policy

Single source of the speed rules that hold on every platform.
Read by `/solution-brainstorm` (Step 5 and the implement step right after), `/feature-workflow` (B4 and B6),
agent `fw-4-implement` and agent `fw-6-review`.
The platform standards name the fast techniques; this file says when to use them and what to do when they cost
readability. Change rules here; do not copy them into a skill or agent.

## Priority

Correct result, then speed, then readability.
Speed never buys a wrong result, a security hole, or a deleted or loosened test.
Written project rules (CLAUDE.md, AGENTS.md, docs/adr) still win.

## Hot path

Code is on a hot path when it runs:

- during startup, or before a screen or response is ready;
- on every frame: scrolling, animation, drawing, composition;
- once per item of data that can grow large, or inside a loop over it;
- on every request, message, or sensor sample.

## Default

In new and touched code, use the proven fast technique from the start when it reads as well as the slow one:
the data structure that fits the lookup, no repeated work inside a loop, no blocking work on a UI thread or event
loop, one batched I/O call instead of one per item, and only the data the user sees now.
Do not rewrite untouched code for speed; record it as follow-up work.

## Trade-off

- When speed and readability conflict, choose speed. Put the hard part behind a well-named function or class, so the
  caller still reads plainly, and pin its result with a test.
- Off a hot path a gain nobody can notice is not a conflict: keep the readable version.

## Measure

Measure an optimization that makes code harder to read, before and after, on the same machine or device with the same
input and a release build. Use the `Measure command` of the requirements, or else a benchmark the project has.
Do not add a benchmark tool to a project unless the task asks for one.

Write one line in the body of the commit that holds the optimization:

- Measured: `measured: <metric> <before> -> <after>`.
- No way to measure, or the command fails: keep the fast version and write `not measured: <reason>`.
- Not faster: drop the optimization and keep the readable version.

Never say code is faster without a measurement.
A technique that costs no readability needs no measurement.

## Review severity

| Severity | When |
|---|---|
| Major | Slow work on a hot path, with file:line and the scenario: how much data, or how often it runs |
| Major | An optimization that makes code harder to read with no `measured:` or `not measured:` line, or a claim of speed with no numbers |
| Minor | Slow work off a hot path; hard-to-read fast code that is not behind a well-named function or class |
