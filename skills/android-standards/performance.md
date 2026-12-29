# Performance

Read by `android-standards` when a task touches startup, a composable that updates often, a list that can grow,
work on the main thread, or a benchmark. `[n]` is a source in `references.md`.
When a fast technique costs readability, follow `../solution-brainstorm/performance-policy.md`.

## Startup

- Optimize for a cold start; warm and hot starts gain from the same work. [34]
- Keep `Application.onCreate` and the first Activity light: create only what the first screen needs, and the rest on
  first use (Hilt `Lazy`/`Provider`, or the App Startup library). [34]
- Call `reportFullyDrawn` once the real content is on screen (`ReportDrawnWhen` in Compose), so the measured time is
  the one users wait for. [34]
- Ship an app-specific Baseline Profile for the critical user journeys, plus a startup profile, and keep R8 on in
  release builds. [33,36]

## Recomposition

- Keep composables free of heavy work: compute in the ViewModel, or in `remember(key)` when it belongs to the UI. [31]
- Read fast-changing state (scroll, animation) as late as possible: pass a lambda, and use the lambda modifiers
  (`Modifier.offset { }`, `graphicsLayer { }`, `drawBehind { }`). [31]
- For a simple condition on fast-changing state, use `remember { computedStateOf { ... } }` with Compose Runtime 1.13
  or newer. Use `derivedStateOf` on older versions, or for an expensive result read several times. [31]
- Never write to state that the same composition has already read (backwards write). [31]
- Strong skipping (on by default since Kotlin 2.0.20) compares unstable parameters by instance, so do not build a
  new `List`, `Set`, or `Map` for a child on every recomposition. [39]
- Do not add `@Immutable` or `@Stable` to a class that can still change: it is a promise the compiler trusts. [39]

## Long lists

- Use a lazy layout for a list that can grow; `Column` with `forEach` is only for about 10 items or fewer. [31,32]
- Give every item a stable, unique `key` from the data, never the index or `hashCode()`. [31,32]
- Give `contentType` when the list mixes item types. [31]
- Do not search the list inside `items { }` (`indexOf`, `find`): it makes layout O(N²). Prepare the value before,
  or use `itemsIndexed`. [31]

## Main thread

- Run disk, network, database, parsing, and large computations off the main thread (main-safe suspend functions,
  Kotlin Coroutine section of `SKILL.md`). [1,37]
- A frame has 16 ms at 60 fps, 11 ms at 90 fps, and 8 ms at 120 fps; a frame over 700 ms counts as frozen. [38]
- `BroadcastReceiver.onReceive` does only short work; an input event unanswered for 5 seconds is an ANR. [37]

## Measure

- Measure startup, scrolling, and animation with Macrobenchmark; measure one small hot function with
  Microbenchmark. [35]
- Measure a non-debuggable, minified build on a real device. Debug builds and emulators give numbers users never
  see. [33,35]
