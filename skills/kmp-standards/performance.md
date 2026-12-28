# Performance of shared code

Read by `kmp-standards` when a task touches shared Kotlin on a hot path, a large collection, a fast stream, or a
benchmark. Rules per target (GC, binary size, interop) stay in section 5 of `SKILL.md`. `[n]` is a source in
`references.md`.
When a fast technique costs readability, follow `../solution-brainstorm/performance-policy.md`.

## Allocation

- Store many numbers in a primitive array (`IntArray`, `FloatArray`), not `Array<Int>` or `List<Int>`: those box every
  value. Elsewhere prefer collections. [27]
- Wrap a primitive in a `value class` to give it a meaning without an allocation. It is boxed again when used as a
  generic, an interface, or a nullable type, so keep those out of hot loops. [23]
- Mark a small function that takes a lambda `inline` when a hot loop calls it. Do not inline large functions, or
  functions without a lambda or reified type parameter. [24]

## Collections

- Use `Sequence` for a large collection with several steps, or when only the first results are needed. For a small
  collection or a single step, keep the plain collection functions: the lazy overhead costs more. [22]

## Coroutines and Flow

- Move upstream work off the caller with `flowOn` (injected dispatcher). [26]
- When only the latest value matters (a live reading on screen), use `conflate`, or `collectLatest` to cancel work a
  new value makes useless. When every value matters (a recording), use `buffer` and never a dropping overflow. [26]
- Confine shared state to one context around the whole operation, not around each update: switching context per item
  is very slow. [28]

## Measure

- Benchmark shared code with `kotlinx-benchmark`, on every target where the speed matters: a JVM result says nothing
  sure about Native. Native benchmarks run only for the host target. [25]
