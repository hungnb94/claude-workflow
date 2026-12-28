# References

Read by `android-standards` for a rule's source. Numbers match `[n]` in `SKILL.md`, `migration.md`, and `performance.md`.

## Contents

- Sources: 1-30 language, architecture, UI state, text input, and testing; 31-39 performance; 40-41 structure

## Sources

1. Kotlin coroutines best practices - [developer.android.com/kotlin/coroutines/coroutines-best-practices](https://developer.android.com/kotlin/coroutines/coroutines-best-practices)
    Org: Google. Accessed 2026-12-21
2. Kotlin Flow on Android - [developer.android.com/kotlin/flow](https://developer.android.com/kotlin/flow)
    Accessed 2026-09-25
3. App architecture guide - [developer.android.com/topic/architecture](https://developer.android.com/topic/architecture)
    Accessed 2026-09-25
4. UI layer - [developer.android.com/topic/architecture/ui-layer](https://developer.android.com/topic/architecture/ui-layer)
    Accessed 2026-09-25
5. Compose - Where to hoist state - [developer.android.com/develop/ui/compose/state-hoisting](https://developer.android.com/develop/ui/compose/state-hoisting)
    Accessed 2026-09-25
6. Testing - Test doubles - [developer.android.com/training/testing/fundamentals/test-doubles](https://developer.android.com/training/testing/fundamentals/test-doubles)
    Org: Google. Accessed 2026-09-25
7. Dependency injection with Hilt - [developer.android.com/training/dependency-injection/hilt-android](https://developer.android.com/training/dependency-injection/hilt-android)
    Accessed 2026-09-25
8. Kotlin-Java interop - [developer.android.com/kotlin/interop](https://developer.android.com/kotlin/interop)
    Accessed 2026-09-25
9. Martin Fowler - Strangler Fig pattern for mobile apps - [martinfowler.com/articles/strangler-fig-mobile-apps.html](https://martinfowler.com/articles/strangler-fig-mobile-apps.html)
    Accessed 2026-09-25
10. Kotlin null safety - [kotlinlang.org/docs/null-safety.html](https://kotlinlang.org/docs/null-safety.html)
    Accessed 2026-09-25
11. Now in Android (Google reference app) - [github.com/android/nowinandroid](https://github.com/android/nowinandroid)
    Org: Google. Accessed 2026-09-25
12. Manuel Vivo (Android DevRel) - "A safer way to collect flows from Android UIs" -
    coroutines/Flow series on Android Developers Medium.
    Accessed 2026-09-25
13. Marcin Moskała - *Effective Kotlin* (kt.academy) - "Item 1: Limit mutability".
    Accessed 2026-09-25
14. droidcon - "SOLID principles in practice: the clean architecture" (droidcon.com).
    Org: droidcon. Accessed 2026-09-25
15. Robert C. Martin - *Clean Code* (2008), ch.10 "Classes" - a short class description without "and/or/if/but"; SRP.
    Accessed 2026-10-09
16. Kent Beck - *Test-Driven Development: By Example* (2002) - Red/Green/Refactor.
    Accessed 2026-10-09
17. Sandi Metz - "The Wrong Abstraction" (2016); Martin Fowler - *Refactoring* - rule of three.
    Accessed 2026-10-18
18. Ian Cooper - "TDD, Where Did It All Go Wrong" (NDC/DevTernity) - test behavior through public APIs, not each class.
    Accessed 2026-10-18
19. UI state production - events use `MutableStateFlow` + `update`, streams use `combine` + `stateIn`,
    launch no coroutine that updates Compose state in `init` -
    [developer.android.com/topic/architecture/ui-layer/state-production](https://developer.android.com/topic/architecture/ui-layer/state-production)
    Accessed 2026-12-01
20. Orbit MVI - Compose TextField (submit reads `TextFieldState` directly, `debounce` + `collectLatest`) - [github.com/orbit-mvi/orbit-mvi/blob/main/website/docs/Compose/index.md](https://github.com/orbit-mvi/orbit-mvi/blob/main/website/docs/Compose/index.md)
    Library: org.orbit-mvi:orbit-compose, Version 12.0.1. Accessed 2026-12-01
21. Migrate to state-based text fields - [developer.android.com/develop/ui/compose/text/migrate-state-based](https://developer.android.com/develop/ui/compose/text/migrate-state-based)
    Accessed 2026-12-01
22. `TextFieldState` API reference (`onTextChanged`, `Saver`) - [developer.android.com/reference/kotlin/androidx/compose/foundation/text/input/TextFieldState](https://developer.android.com/reference/kotlin/androidx/compose/foundation/text/input/TextFieldState)
    Library: androidx.compose.foundation:foundation, Version 1.13.0. Accessed 2026-12-01
23. Compose Foundation release notes
    (1.13.0-alpha03 deprecates value-based text fields, 1.14.0-alpha01 adds `onTextChanged`) -
    [developer.android.com/jetpack/androidx/releases/compose-foundation](https://developer.android.com/jetpack/androidx/releases/compose-foundation)
    Library: androidx.compose.foundation:foundation, Version 1.13.0. Accessed 2026-12-01
24. Saved State module for ViewModel -
    [developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate);
    `SavedStateHandle.saveable` (`@SavedStateHandleSaveableApi`, `lifecycle-viewmodel-compose`) -
    [developer.android.com/reference/kotlin/androidx/lifecycle/viewmodel/compose/package-summary](https://developer.android.com/reference/kotlin/androidx/lifecycle/viewmodel/compose/package-summary);
    Lifecycle release notes, Lifecycle 2.11.1 (stable, 2026-11-18) -
    [developer.android.com/jetpack/androidx/releases/lifecycle](https://developer.android.com/jetpack/androidx/releases/lifecycle).
    Checked on 2026-12-01: `SavedStateHandle.saveable` still carries `@SavedStateHandleSaveableApi`
    in the `lifecycle-viewmodel-compose` API reference.
    Library: androidx.lifecycle:lifecycle-viewmodel-compose, Version 2.11.1. Accessed 2026-12-01
25. Molecule issue #63 - presenter shared by iOS/Android keeps text in the UI - [github.com/cashapp/molecule/issues/63](https://github.com/cashapp/molecule/issues/63)
    Library: app.cash.molecule:molecule-runtime, Version 2.2.0. Accessed 2026-12-01
26. Zach Klippenstein - "Introduction to the Compose Snapshot system" (2021) -
    the Compose runtime sends `sendApplyNotifications` before each frame -
    [blog.zachklipp.com/introduction-to-the-compose-snapshot-system](https://blog.zachklipp.com/introduction-to-the-compose-snapshot-system/)
    Accessed 2026-12-01
27. Hilt testing guide - replace bindings with fakes via a module `@TestInstallIn` + `@Binds` -
    [developer.android.com/training/dependency-injection/hilt-testing](https://developer.android.com/training/dependency-injection/hilt-testing)
    Org: Google. Accessed 2026-12-17
28. Martin Fowler (Pete Hodgson) - "Feature Toggles" - Inversion of Decision, Strategy instead of
    conditional branching -
    [martinfowler.com/articles/feature-toggles.html](https://martinfowler.com/articles/feature-toggles.html)
    Org: Thoughtworks. Accessed 2026-12-17
29. Testing Kotlin coroutines on Android - [developer.android.com/kotlin/coroutines/test](https://developer.android.com/kotlin/coroutines/test)
    Org: Google. Accessed 2026-12-21
30. kotlinx-coroutines-test - [kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/)
    Org: JetBrains. Accessed 2026-12-21
31. Follow best practices (Compose performance) -
    [developer.android.com/develop/ui/compose/performance/bestpractices](https://developer.android.com/develop/ui/compose/performance/bestpractices)
    Org: Google. Accessed 2026-12-28
32. Lazy lists and lazy grids -
    [developer.android.com/develop/ui/compose/lists](https://developer.android.com/develop/ui/compose/lists)
    Org: Google. Accessed 2026-12-28
33. Jetpack Compose performance -
    [developer.android.com/develop/ui/compose/performance](https://developer.android.com/develop/ui/compose/performance)
    Org: Google. Accessed 2026-12-28
34. App startup time -
    [developer.android.com/topic/performance/vitals/launch-time](https://developer.android.com/topic/performance/vitals/launch-time)
    Org: Google. Accessed 2026-12-28
35. Macrobenchmark overview -
    [developer.android.com/topic/performance/benchmarking/macrobenchmark-overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview)
    Org: Google. Accessed 2026-12-28
36. Baseline Profiles overview -
    [developer.android.com/topic/performance/baselineprofiles/overview](https://developer.android.com/topic/performance/baselineprofiles/overview)
    Org: Google. Accessed 2026-12-28
37. ANRs -
    [developer.android.com/topic/performance/vitals/anr](https://developer.android.com/topic/performance/vitals/anr)
    Org: Google. Accessed 2026-12-28
38. Slow rendering -
    [developer.android.com/topic/performance/vitals/render](https://developer.android.com/topic/performance/vitals/render)
    Org: Google. Accessed 2026-12-28
39. Stability in Compose -
    [developer.android.com/develop/ui/compose/performance/stability](https://developer.android.com/develop/ui/compose/performance/stability)
    Org: Google. Accessed 2026-12-28
40. Common modularization patterns -
    [developer.android.com/topic/modularization/patterns](https://developer.android.com/topic/modularization/patterns)
    Org: Google. Accessed 2026-12-28
41. Kotlin coding conventions -
    [kotlinlang.org/docs/coding-conventions.html](https://kotlinlang.org/docs/coding-conventions.html)
    Org: JetBrains. Accessed 2026-12-28
