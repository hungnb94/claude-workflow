# Nguồn tham chiếu

Read by `android-standards` khi cần nguồn của một luật. Số thứ tự khớp với `[n]` trong `SKILL.md` và `migration.md`.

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
    loạt bài coroutines/Flow trên Android Developers Medium.
    Accessed 2026-09-25
13. Marcin Moskała - *Effective Kotlin* (kt.academy) - "Item 1: Limit mutability".
    Accessed 2026-09-25
14. droidcon - "SOLID principles in practice: the clean architecture" (droidcon.com).
    Org: droidcon. Accessed 2026-09-25
15. Robert C. Martin - *Clean Code* (2008), ch.10 "Classes" - mô tả class ngắn gọn không dùng "and/or/if/but"; SRP.
    Accessed 2026-10-09
16. Kent Beck - *Test-Driven Development: By Example* (2002) - Red/Green/Refactor.
    Accessed 2026-10-09
17. Sandi Metz - "The Wrong Abstraction" (2016); Martin Fowler - *Refactoring* - rule of three.
    Accessed 2026-10-18
18. Ian Cooper - "TDD, Where Did It All Go Wrong" (NDC/DevTernity) - test hành vi qua API công khai, không test từng class.
    Accessed 2026-10-18
19. UI state production - sự kiện dùng `MutableStateFlow` + `update`, stream dùng `combine` + `stateIn`,
    không launch coroutine cập nhật Compose state trong `init` -
    [developer.android.com/topic/architecture/ui-layer/state-production](https://developer.android.com/topic/architecture/ui-layer/state-production)
    Accessed 2026-12-01
20. Orbit MVI - Compose TextField (submit đọc thẳng `TextFieldState`, `debounce` + `collectLatest`) - [github.com/orbit-mvi/orbit-mvi/blob/main/website/docs/Compose/index.md](https://github.com/orbit-mvi/orbit-mvi/blob/main/website/docs/Compose/index.md)
    Library: org.orbit-mvi:orbit-compose, Version 12.0.1. Accessed 2026-12-01
21. Migrate to state-based text fields - [developer.android.com/develop/ui/compose/text/migrate-state-based](https://developer.android.com/develop/ui/compose/text/migrate-state-based)
    Accessed 2026-12-01
22. `TextFieldState` API reference (`onTextChanged`, `Saver`) - [developer.android.com/reference/kotlin/androidx/compose/foundation/text/input/TextFieldState](https://developer.android.com/reference/kotlin/androidx/compose/foundation/text/input/TextFieldState)
    Library: androidx.compose.foundation:foundation, Version 1.13.0. Accessed 2026-12-01
23. Compose Foundation release notes
    (1.13.0-alpha03 deprecate text field value-based, 1.14.0-alpha01 thêm `onTextChanged`) -
    [developer.android.com/jetpack/androidx/releases/compose-foundation](https://developer.android.com/jetpack/androidx/releases/compose-foundation)
    Library: androidx.compose.foundation:foundation, Version 1.13.0. Accessed 2026-12-01
24. Saved State module for ViewModel -
    [developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate);
    `SavedStateHandle.saveable` (`@SavedStateHandleSaveableApi`, `lifecycle-viewmodel-compose`) -
    [developer.android.com/reference/kotlin/androidx/lifecycle/viewmodel/compose/package-summary](https://developer.android.com/reference/kotlin/androidx/lifecycle/viewmodel/compose/package-summary);
    Lifecycle release notes, Lifecycle 2.11.1 (stable, 2026-11-18) -
    [developer.android.com/jetpack/androidx/releases/lifecycle](https://developer.android.com/jetpack/androidx/releases/lifecycle).
    Đối chiếu ngày 2026-12-01: `SavedStateHandle.saveable` vẫn mang `@SavedStateHandleSaveableApi`
    trong API reference của `lifecycle-viewmodel-compose`.
    Library: androidx.lifecycle:lifecycle-viewmodel-compose, Version 2.11.1. Accessed 2026-12-01
25. Molecule issue #63 - presenter dùng chung iOS/Android giữ text ở UI - [github.com/cashapp/molecule/issues/63](https://github.com/cashapp/molecule/issues/63)
    Library: app.cash.molecule:molecule-runtime, Version 2.2.0. Accessed 2026-12-01
26. Zach Klippenstein - "Introduction to the Compose Snapshot system" (2021) -
    Compose runtime gửi `sendApplyNotifications` trước mỗi frame -
    [blog.zachklipp.com/introduction-to-the-compose-snapshot-system](https://blog.zachklipp.com/introduction-to-the-compose-snapshot-system/)
    Accessed 2026-12-01
27. Hilt testing guide - thay binding bằng fake qua module `@TestInstallIn` + `@Binds` -
    [developer.android.com/training/dependency-injection/hilt-testing](https://developer.android.com/training/dependency-injection/hilt-testing)
    Org: Google. Accessed 2026-12-17
28. Martin Fowler (Pete Hodgson) - "Feature Toggles" - Inversion of Decision, Strategy thay cho rẽ nhánh điều kiện -
    [martinfowler.com/articles/feature-toggles.html](https://martinfowler.com/articles/feature-toggles.html)
    Org: Thoughtworks. Accessed 2026-12-17
29. Testing Kotlin coroutines on Android - [developer.android.com/kotlin/coroutines/test](https://developer.android.com/kotlin/coroutines/test)
    Org: Google. Accessed 2026-12-21
30. kotlinx-coroutines-test - [kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/)
    Org: JetBrains. Accessed 2026-12-21
