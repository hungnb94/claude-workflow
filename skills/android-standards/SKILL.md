---
name: android-standards
description: Android and Kotlin coding standards for coroutines, Flow, Clean Architecture, MVVM, Hilt, Compose, performance, testing, and Java to Kotlin migration. Use when writing, reviewing, or planning Android code in Kotlin or Java, when the user asks for Android best practice, or when a workflow names it as platform standards. Do not use for shared KMP code (use kmp-standards) or non-Android code.
---

# Android/Kotlin standards

Standards for writing, planning, and reviewing Android/Kotlin code. Examples are generic, tied to no real
project's module, class, or pattern.

Precedence: the open project's **settled** conventions (`AGENTS.md`, `CLAUDE.md`, `docs/adr/`, architecture
docs), then these standards, then general best practice. On a conflict, follow the project and say so; never
change a project convention yourself. Otherwise these standards are the default.

The output follows the user's language. Keep technical terms in English.

## Mandatory rules

- Apply only to new code and code the task touches. Do not edit unrelated code or bulk-migrate untouched Java.
- Migrate Java -> Kotlin only when the task changes significant logic in that file, in a separate commit before
  the behavior change (`migration.md`).
- Test behavior through public APIs (Testing section).
- No new abstraction or shared component for one consumer; interfaces count implementations (SOLID section).
- One small change per commit; tests do not count toward change size.

## Read when needed

| Task | Read |
|---|---|
| Touch Java code, migrate Java -> Kotlin, bridge Flow/coroutines to Java, or touch a value-based text field | `migration.md` |
| Touch startup, a composable that updates often, a list that can grow, main-thread work, or a benchmark | `performance.md` |
| Need the source of a rule (the `[n]` at the end of a line) | `references.md` |

## Kotlin Coroutine

- Inject `CoroutineDispatcher` through the constructor; do not hardcode `Dispatchers.IO`/`Default`, so tests can
  use a `TestDispatcher`. [1]
- Suspend functions must be main-safe: they call `withContext` themselves, so callers need not know it. [1]
- Start UI-bound coroutines with `viewModelScope.launch`; work that must outlive a screen uses a separately
  injected `CoroutineScope`, not `viewModelScope`. [1]
- Do not use `GlobalScope`. [1]
- Never swallow `CancellationException` (always rethrow). Catch specific exceptions (`IOException`...), not broad
  `Exception`/`Throwable`. Call `ensureActive()` in long loops for cooperative cancellation. [1]

## Kotlin Flow

- A Flow is cold and lazy by default, so each collector re-runs the producer; use `stateIn`/`shareIn` to share
  one run among collectors. [2]
- Handle errors with the `catch` operator, not `try/catch` around `collect`. `flowOn` affects only
  upstream, not a downstream `catch`. [2]
- Emit from a callback or another thread with `callbackFlow { ...; awaitClose { ... } }`, not `flow {}`; it is
  the bridge from callback-based Java to Flow. [2]
- In the UI, collect with `collectAsStateWithLifecycle()` (Compose) or `repeatOnLifecycle`, so nothing collects
  outside the visible lifecycle. [2,12]
- Room DAOs return `Flow<List<T>>` for data that must auto-emit on DB changes. [2]
- Name a stream function `get{Model}Stream(): Flow<Model>` when it must be told apart from a same-named one-shot
  `get{Model}(): Model`. [11]

## SOLID (applied selectively)

- Apply gradually and selectively, not all five principles on every class; start with the worst pain (an
  oversized interface, a hard-to-test dependency). [14]
- SRP: a ViewModel holds no data or network access logic; push it down to a Repository/UseCase. [3]
- SRP one-sentence test: describe the class in one sentence listing EVERY responsibility it has AFTER the change
  (no vague lumping like "handles broadcasts"). If the sentence needs "and", the class violates SRP: move the new
  responsibility to its own class and test its behavior through the public API. Example: adding `isEcsPass()` (ECS
  pass/fail business rule) to `FemomBroadcastSender` reads as "sends broadcasts AND decides ECS pass/fail", so
  extract `EcsPassPolicy` and test the ECS rule's behavior. [15]
- SRP YAGNI limit: do not extract a small private helper that uses the class's state, or split a class with only
  one reason to change; apply selectively, as above. [14]
- OCP: add new cases with `sealed interface`/`sealed class` + exhaustive `when`, or a map/dispatch table, not a
  longer `if-else`/`switch` chain of specific `==` checks. [14]
- DIP: ViewModel/UseCase depend on the Repository interface, bound with Hilt `@Binds`, not on a concrete class. [7]
- ISP: keep interfaces small, shaped to what the caller needs; do not merge many responsibilities into one. [14]
- Count implementations, not consumers (call sites), to decide on an interface. A second data source the task
  needs (fake, mock, stub, offline, demo, unfinished backend; chosen at build time, at runtime, or in tests) is a
  second implementation, even with one consumer. With one implementation and no need for a second source, create
  no interface (over-engineering). [6,11,14,28]
- With only one consumer, use no Strategy, Hilt map multibinding, or gateway; with only one use, put no component
  in `:core:ui` or another shared module. Wait for the second use (rule of three). [14,17]

## Clean Architecture mapped to UI -> Domain -> Data

- Use only the dependency rule **principle** (lower layers do not know upper ones; dependencies point inward
  through abstractions), mapped onto the existing three layers UI -> Domain -> Data. Introduce no new layer or
  architecture concept names (no classic four concentric circles, no MVI/Redux). [3]
- The domain layer is **optional**: create a UseCase only when logic is reused by >= 2 ViewModels or a ViewModel
  has grown too complex. [3]
- UI/ViewModel never call a DataSource directly; always go through a Repository (one Single Source of Truth per
  data type). [3]

## Structure that shows the product

A newcomer should learn what the app does from the folder tree and the class names. For new code:

- Group code by feature first; a feature folder is named after what the user does (`appointment`, `heartrate`), not
  after a technique. Follow the module layout the project already has. [11,40]
- Name a class for its business purpose, and its file after the class. Avoid words that say nothing, such as `Util`,
  `Manager`, or `Wrapper`. [41]
- Give each class and module one job, and expose only what callers need: `internal` or `private` by default, a
  repository as the public API of a data module. [40]
- Keep the reading order the same as the data flow: UI -> ViewModel -> (UseCase) -> Repository -> DataSource, with
  state coming back the other way. Add no new layer for looks. [3]

## Performance

- Priority: correct, then fast, then readable. `../solution-brainstorm/performance-policy.md` says what a hot path is
  and what to do when speed costs readability.
- Do no blocking or heavy work on the main thread. [1,37]
- Show data that can grow in a lazy layout, with a stable `key` per item. [31,32]
- For the full rules, read `performance.md`.

## MVVM and unidirectional data flow (UDF)

- Each screen has exactly one immutable `val uiState: StateFlow<T>` (data class/sealed class). Sole exception:
  read-only `TextFieldState` properties held by the ViewModel for text input (text input rules below). [3,4]
- Build `uiState` by input type. Only events/one-shots (user actions, text changes, request results): private
  `MutableStateFlow` + `update { it.copy(...) }` + `asStateFlow()`. Only data streams (repository): `combine` +
  `stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), initial)`. Both: `combine` the private
  `MutableStateFlow` with the streams, then `stateIn`. A form does not `combine` its own inputs; `combine` is only
  for real data streams. [19]
- Do not expose mutable types (`MutableStateFlow`) outside the ViewModel; expose only immutable
  `StateFlow`/`Flow`. Sole exception: the `TextFieldState` above. [1]
- Unidirectional Data Flow: state flows down to the UI, events/actions flow up through public ViewModel
  functions. Sole exception: typed text goes up through the ViewModel-held `TextFieldState`. [3,4]
- A ViewModel holds no `Activity`/`Context`/`View` reference. [3]
- One-shot events: model them as state where possible; use a separate event mechanism only when truly needed and
  the project has explicitly decided so for that case. [4]
- New Compose text input uses `TextFieldState`; new code does not build `TextField(value, onValueChange)` from a
  `StateFlow`. Text stays out of `UiState` (no parallel `String`, no `TextFieldState` in the data class);
  `UiState` holds only what derives from the text (validation errors, submit enabled, results). Write text only
  via `edit`, `setTextAndPlaceCursorAtEnd`, or `clearText`. [21,22]
- Placement: when the ViewModel reads or writes the text, by default it holds one `val <field>: TextFieldState`
  per field, next to `uiState`. When it belongs in the UI: Compose state hoisting. [21]
- Pick how text reaches `uiState` by the build's Compose Foundation version (`libs.versions.toml` or BOM): >= 1.14
  uses the `onTextChanged` path (`TextFieldState(onTextChanged = ...)` updates `_uiState` synchronously); older
  uses the `snapshotFlow` path (collect `snapshotFlow { state.text }`, then `update`). Other rules use these two
  path names. [22,23]
- `onTextChanged` must not modify that same state (throws `IllegalStateException`) or do async work. Async work
  on text (search, remote validation) uses `snapshotFlow { state.text }` + `debounce` + `collectLatest`. [20,22]
- Do not start a `snapshotFlow` collector (for the `snapshotFlow` path or async work) in the ViewModel's `init`:
  Google disallows launching async work in `init`/constructor (leaks a not fully constructed object), and in a
  ViewModel holding Compose/snapshot state such as `TextFieldState`, a coroutine started in `init` that reads or
  writes it can throw `IllegalStateException`. Start it from the UI, e.g. a suspend function called in
  `LaunchedEffect`. This is an exception to the `viewModelScope.launch` rule in Kotlin Coroutine: the collector
  runs in the `LaunchedEffect` scope, not `viewModelScope.launch` in `init`. [19]
- Process death: a `TextFieldState` in a ViewModel is not saved automatically. Save a field worth restoring with
  `SavedStateHandle.saveable` and `TextFieldState.Saver` (needs opt-in `@SavedStateHandleSaveableApi`, artifact
  `lifecycle-viewmodel-compose`) or with `setSavedStateProvider`. State restored by `Saver` loses `onTextChanged`;
  on the `onTextChanged` path restore with `TextFieldState.Saver(onTextChanged)`, as the API reference shows.
  Never save passwords. [21,22,24]
- Legacy value-based fields (`TextField`/`BasicTextField` taking `value` + `onValueChange`, deprecated since
  Compose Foundation 1.13.0-alpha03): update state synchronously on the main thread, with no suspend call before
  the update; move to `TextFieldState` per `migration.md`. [21,23]
- On submit read `textFieldState.text.toString()`, not `uiState.value`, on every screen, even `stateIn`-built
  ones (with no collector yet that value may be stale). [20]

## Additional best practices

### Error handling

- A user-facing error is a field in `uiState` (message/flag), never an exception thrown to the UI. [3,4]
- Use Kotlin's built-in `runCatching`/`Result` only at specific boundaries (e.g. Repository) that must tell error
  types apart; no generic `Result<Success, Error>` wrapper across the whole data layer. [1,4]
- `runCatching` around suspending code must rethrow `CancellationException`, not swallow it. [1]

### Null safety and immutability

- Limit `!!`; prefer `?:`, smart casts, and `val` over `var`. [10]
- Prefer immutable data classes and `copy()` over mutation; keep mutable and read-only collections distinct. [13]
- Across Java-Kotlin calls, declare nullability (`@Nullable`/`@NonNull` on the Java side) so platform
  types do not leak into Kotlin. [8,10]

### Testing

- TDD Red -> Green -> Refactor: failing test first, minimal code to pass, then refactor. [16]
- A new function or class with logic (branches, loops, computation) needs a test in the task's same commit; only
  pure delegation, getters, and wiring are exempt. [6,16]
- Test behavior through public APIs (ViewModel `uiState`, UseCase, Repository), not necessarily one test file per
  class; skip tests for pure data classes and simple serializers/mappers. [6,18]
- Prefer fakes to mocks (light, no framework, readable); use a mock only to verify interactions (call count,
  arguments) a fake cannot express. [6]
- Test coroutines/Flow with `runTest` and an injected `TestDispatcher`
  (`StandardTestDispatcher`/`UnconfinedTestDispatcher`), not a real one; all `TestDispatcher`s in a test share one
  `TestCoroutineScheduler` (pass `runTest`'s `testScheduler`). [1,6,29,30]
- Test ViewModels via observable `uiState`, Repositories via a fake data source. [6]
- `snapshotFlow` path: unit tests have no Compose runtime, so `snapshotFlow` does not emit after a
  `TextFieldState` edit. Call `Snapshot.sendApplyNotifications()` (then `runCurrent()`) after each edit, or put
  that in a shared test rule. The `onTextChanged` path needs neither. [22,26]

### Dependency injection with Hilt

- Prefer constructor injection (`@Inject constructor`); bind interfaces with `@Binds`, not `@Provides`. [7]
- Anti-patterns: injecting a `ViewModel` into a `Repository`; injecting `Context` everywhere; overusing
  `@Singleton`; mixing a manual Service Locator with Hilt; business logic in DI modules. [7]
- Anti-pattern: `if (useMock)` or a `BuildConfig` flag choosing the data source inside a Repository or
  DataSource; mock data hardcoded in the real API client or interceptor. Choose the implementation in the DI
  module: `@Binds` per flavor or build variant, `@TestInstallIn` in tests. [11,27,28]

### Compose state hoisting

- Hoist state to the lowest common parent of all composables that read it. [5]
- Prefer passing parameters (property drilling) over a wrapper class made only to bundle state. [5]
- Keep pure UI state (e.g. dropdown open) in the composable (`remember`/`rememberSaveable`); move it to the
  ViewModel only when business logic really needs to read or write it. [5]
- Use `rememberTextFieldState` in the UI instead of a ViewModel `TextFieldState` when the ViewModel/presenter may
  not depend on Compose (e.g. a presenter shared with iOS) or only the UI needs the text; send it to the
  ViewModel on submit. [21,25]
- Transform input (filtering, length limits) with `InputTransformation` and display (masks, formatting) with
  `OutputTransformation`; not `onValueChange` or `VisualTransformation`. [21]
