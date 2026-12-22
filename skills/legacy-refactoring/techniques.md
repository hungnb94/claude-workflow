# Legacy refactoring techniques

Catalog of `legacy-refactoring`; rules in `SKILL.md`.

## Contents

- Sprout Method, Sprout Class, Wrap Method, Wrap Class, Parameterize Constructor, Extract Interface,
  Extract and Override Call, Branch by Abstraction, Strangler Fig, Mikado Method

## Techniques

### Sprout Method

- Rung: 1
- Hat: feature
- Use when: independent new behavior, and the old class can be built in a test.
- Climb when: existing logic must change, or the old class cannot be built (go to Sprout Class).
- Steps: failing test for the new method (happy/edge/error); write it with a lookup table, not branches;
  insert ONE unconditional call in the old method.
- Required tests: unit tests happy/edge/error for the method; characterization test for the call site
  if harnessable.
- Remaining debt: old code stays untested.

Example (pseudo-Python), no `if type ==` in the old method:

```python
RATE_BY_REGION = {"eu": 0.2, "us": 0.07}

def tax_for(region, amount):
    return amount * RATE_BY_REGION[region]

def legacy_invoice(order):
    ...
    order.tax = tax_for(order.region, order.amount)
```

Tests: `test_tax_for_known_region`, `test_tax_for_zero_amount`, `test_tax_for_unknown_region_raises`.

### Sprout Class

- Rung: 1
- Hat: feature
- Use when: the old class cannot enter the harness; new class is concrete, no interface.
- Climb when: old logic must be edited, or a part with ≥2 implementations or ≥2 consumers must
  be replaced.
- Steps: failing test for the new class; write it; insert ONE unconditional call in the old code.
- Required tests: unit tests happy/edge/error for the class; untested debt for the call site if not harnessable.
- Remaining debt: old code stays untested.

### Wrap Method

- Rung: 1
- Hat: feature
- Use when: new behavior must run right before/after every call to the old method.
- Climb when: it must go inside the old logic.
- Steps: rename the old method; add one with the old name calling the new behavior (test-first) and the renamed one.
- Required tests: unit tests happy/edge/error for the new behavior; check call order.
- Remaining debt: old code stays untested; the method name can mislead.

### Wrap Class

- Rung: 1
- Hat: feature
- Use when: like Wrap Method without growing the old class, or many callers need one wrapper (decorator).
- Climb when: the wrapper forces a new interface with only 1 implementation, or old logic must change.
- Steps: failing test for the wrapper; reuse the old class's type; construct the wrapper instead.
- Required tests: unit tests happy/edge/error for the wrapper; untested debt for the old class.
- Remaining debt: old code stays untested.

### Parameterize Constructor

- Rung: 2
- Hat: any
- Use when: the constructor creates a hard dependency, blocking construction in tests.
- Climb when: the dependency has ≥2 implementations or ≥2 consumers to replace in parallel.
- Steps: make the dependency a constructor parameter; the old constructor passes the default;
  write a characterization test.
- Required tests: characterization test pinning behavior before the edit.
- Remaining debt: old constructor kept for compatibility.

### Extract Interface

- Rung: 2
- Hat: any
- Use when: a dependency needs a test fake, or the task needs a second data source (second implementation).
- Climb when: old and new paths must coexist over many commits while consumers move over.
- Steps: extract an interface of only the used methods; old class implements it; tests pass a fake.
- Required tests: characterization test using the fake; the fake is a second implementation, so the seam is not a
  1-implementation abstraction.
- Remaining debt: an interface with only a test fake is a seam, remove when unneeded;
  one whose second implementation the task needs at build or runtime is not debt.

### Extract and Override Call

- Rung: 2
- Hat: any
- Use when: an external call (I/O, time) blocks testing the method.
- Climb when: many external calls need replacing, or a test subclass is not enough.
- Steps: extract the call into a method; override it in a test subclass; write a characterization test.
- Required tests: characterization test on the test subclass.
- Remaining debt: test subclass and extracted method remain.

### Branch by Abstraction

- Rung: 3
- Hat: any
- Use when: replacing a part with ≥2 implementations or ≥2 consumers, both paths coexisting over many commits.
  Small variant: Parallel Change (expand, migrate, contract).
- Climb when: replacing a whole subsystem across an external boundary (go to Strangler Fig).
- Steps: abstract the old path; move each consumer over; add the new path behind it; switch, delete the old.
- Required tests: characterization tests (old path); unit tests happy/edge/error (new); green at each step.
- Remaining debt: both paths exist until the delete step.

### Strangler Fig

- Rung: 4
- Hat: any
- Use when: replacing a subsystem across an external boundary, one function at a time.
- Climb when: none - propose splitting the story.
- Steps: route at the boundary; move each function to the new system; remove old ones once
  they get no traffic.
- Required tests: characterization tests at the boundary (both paths); unit tests happy/edge/error (new parts).
- Remaining debt: old system runs alongside until removed.

### Mikado Method

- Rung: overlay
- Hat: any
- Use when: one step breaks many places outside the expected area.
  Set the goal, try the naive change; if it breaks (unexpected red build/test), revert it all,
  record prerequisites as child nodes, repeat, work leaves to goal, each leaf green.
- Climb when: not applicable, Mikado goes with the chosen rung.
- Steps: record the graph as a nested checklist `- [ ] Goal` / `- [ ] Prereq` / `- [x] ... (green)`;
  undo as the workflow does; fw records the graph in `04-plan.md` section `### Mikado graph`;
  a graph found during execution goes in the impl output.
- Required tests: each leaf green before the next;
  review checks the diff for failed-attempt leftovers (half-migrated call sites, dead code, temporary TODOs).
- Remaining debt: none if every leaf is green.
