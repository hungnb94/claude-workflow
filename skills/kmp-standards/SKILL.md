---
name: kmp-standards
description: Kotlin Multiplatform (KMP) coding standards for source sets, expect/actual, Gradle, coroutines across targets, performance, and tests. Use when writing, reviewing, or planning code in a KMP project, when the user asks for KMP best practice, or when a workflow names it as platform standards. Do not use for an Android-only app without the multiplatform plugin (use android-standards).
---

# Kotlin Multiplatform standards

Standards for writing, planning, and reviewing KMP code. Examples (`Clock`, plugin and module
names...) are generic, tied to no real project's module, class, or target.

Precedence: the open project's **settled** KMP conventions (`AGENTS.md`, `CLAUDE.md`, `docs/adr/`, architecture
docs), then these standards, then Kotlin/JetBrains community best practice. On a conflict, follow the
project and say so; never change a project convention yourself. Otherwise these standards are the default.

The output follows the user's language. Keep technical terms in English.

## Mandatory rules

- Apply only to new and task-touched code. Do not bulk-restructure modules or source sets.
- Splitting the `shared` module from the app module (related to AGP 9) is only a suggestion for new projects; do
  not require projects with another settled structure to migrate.

## Read when needed

| Task | Read |
|---|---|
| Touch shared code on a hot path, a large collection, a fast stream, or a benchmark | `performance.md` |
| Need the source of a rule (the `[n]` at the end of a line) | `references.md` |

## 1. Source sets and shared code

- Use the "default hierarchy template": code for a group of targets (e.g. all Apple targets) goes in an
  intermediate source set (`appleMain`/`iosMain`), not repeated in each `iosArm64Main`/`iosSimulatorArm64Main`. [1]
- `commonMain` holds only pure Kotlin logic and multiplatform dependencies; no platform APIs (`android.*`,
  `platform.UIKit.*`, `java.*` beyond what the stdlib has). [2]
- One-way dependencies: platform source sets depend on `commonMain`, never the reverse; each platform's
  native UI consumes the shared module. [1]
- Share deliberately: prefer sharing domain/data/business logic; share UI only when the project has settled on
  Compose Multiplatform (project convention wins). [2]
- When adding a target to the `kotlin { }` block, check which intermediate source sets the default hierarchy
  template now creates, to place shared code right: not duplicated per `platformMain`, not leaving an
  intermediate source set empty. [1]

## 2. expect/actual and platform APIs

- Declare `expect` in `commonMain` and give each platform source set an `actual` in the same package; the compiler
  checks completeness. Suits small, stateless functions/properties. [3]
- For complex or test-needing logic, define an interface in `commonMain`, implement it in platform source sets, and
  inject it with the project's DI framework; do not mix two injection mechanisms. [4]
- Count implementations, not consumers (call sites), to decide on an interface. A second data source the task
  needs (fake, mock, stub, offline, demo, unfinished backend; chosen at build time, at runtime, or in tests) is a
  second implementation, even with one consumer. With one implementation and no need for a second source, create
  no interface (over-engineering). [4,7,18,19]
- Anti-pattern: `if (useMock)` or a build flag choosing the data source inside a repository or data source; mock
  data hardcoded in the real API client. Put the interface in `commonMain` and choose the real or fake
  implementation in DI (a DI framework module or the entry point). [4,7,19]
- Before writing platform code, check klibs.io for a multiplatform library covering the common need (network,
  logging...). [5]
- Organize `expect`/`actual` by clear package/domain, not many unrelated `expect`s in one big file: the compiler
  reports a missing `actual` per declaration, so splitting helps when adding a target. [3]

```kotlin
// commonMain
interface Clock {
    fun nowMillis(): Long
}

// androidMain / iosMain
class AndroidClock : Clock { override fun nowMillis() = System.currentTimeMillis() }
class IosClock : Clock { override fun nowMillis() = NSDate().timeIntervalSince1970.toLong() * 1000 }
```

## 3. Multiplatform Gradle

- Centralize versions/dependencies in `gradle/libs.versions.toml` and use `libs.*` in every module; the version
  catalog is required, not "nice to have". [6]
- Package shared build logic (target declarations, compiler options, Android library config) as convention
  plugins in `build-logic` (included build); consuming modules only need `plugins { id(...) }`. [6,7]
- Declare targets explicitly and keep only those you ship; drop `iosX64` from the XCFramework build set unless
  you need the iOS Simulator on Intel Macs. [8]
- Do not cross-configure via `allprojects`/`subprojects`. [6]
- Enable `org.gradle.caching`/`org.gradle.configuration-cache`/`org.gradle.parallel` for faster builds; the
  configuration cache is Gradle's preferred mode of execution since Gradle 9.0, and the Kotlin Gradle Plugin uses
  it automatically once enabled. Before enforcing it on CI, check that every plugin in the build is compatible
  (for example with the Android Studio Build Analyzer) on the exact Kotlin Gradle Plugin version in use; use
  `org.gradle.configuration-cache.problems=warn` only as a short-term step, not as the adoption path. [6,14,20,21]
- To ship a Kotlin/Native framework to an **already existing** (not new) iOS app via Swift Package
  Manager/CocoaPods, consider a packaging tool such as KMMBridge over manually copying the framework each build;
  optional reading, not part of the required baseline. [17]

## 4. Coroutines and Flow across targets

- Multiplatform `kotlinx-coroutines-core` is the baseline for every target (Android/iOS/JVM/Native); since
  Kotlin/Native's new memory manager, `freeze()` is no longer needed (deprecated, always a no-op). [9,10]
- Inject `CoroutineDispatcher` through the constructor in common code so a fake dispatcher can test it; do not
  hardcode a dispatcher in shared logic. [9]
- Returning `Flow`/`suspend` from the shared API is natural on the Kotlin side. On the Swift side, SKIE or
  KMP-NativeCoroutines are **optional advanced** choices to export `async/await`/`AsyncSequence`: not required,
  only when the team wants a more natural Swift experience. [11]
- When exposing coroutines/Flow to iOS, manage scope/cancellation explicitly, since the Swift side owns the
  lifecycle; do not leave cleanup to the GC. [9]
- Test coroutines/Flow in `commonTest` with `runTest` from `kotlinx-coroutines-test` and an injected
  `TestDispatcher`, for fast, deterministic tests on every target. [9]

## 5. Performance by target

Priority: correct, then fast, then readable. `../solution-brainstorm/performance-policy.md` says what a hot path is and
what to do when speed costs readability. Rules for shared Kotlin code are in `performance.md`.

### 5.1 Kotlin/Native memory manager (GC)

- By default Concurrent Mark & Sweep runs on its own thread, marking in parallel with application threads to
  reduce pause time. [12]
- Measure real GC pauses before tuning, not by guesswork (set `kotlin.native.binary.enableSafepointSignposts=true`
  and observe in Xcode Instruments on an Apple target). Use `kotlin.native.binary.gc=pmcs`/`noop` only for
  short-term experiments; never `noop` in production, since memory grows without bound. [12]

### 5.2 Binary size and iOS framework export

- Use XCFramework instead of a "universal (fat) framework", to skip stripping unused architectures before
  publishing; `export()` only dependencies that must be visible to Objective-C/Swift, not all. [8]
- Optional advanced, once size/memory is a measured bottleneck: `-Xbinary=smallBinary=true`, Latin-1 string
  encoding; do not enable by default for every project. [13,12]
- Choose static or dynamic framework deliberately: static, bundled into the app, is simpler for a new project;
  dynamic suits sharing among several app targets or extensions on one device. Neither is "always right"; decide
  from the project's real Xcode structure. [8]

### 5.3 Build performance

- Version catalog + convention plugins (section 3) are the base; add build cache/parallel execution to reuse task
  output between builds. [14]
- Configuration cache speeds up the configuration phase and is Gradle's preferred mode since Gradle 9.0, but verify
  plugin and Kotlin/Native task compatibility with the Kotlin Gradle Plugin version before enforcing it on CI. [6,14,20,21]

### 5.4 Interop overhead (Objective-C/Swift, cinterop)

- Avoid converting collections/strings twice when Swift reuses Kotlin types: for read-only use, cast explicitly
  to the native Objective-C type (`NSArray`/`NSDictionary`/`NSString`) instead of letting the bridge convert and
  Swift copy again. [15]
- Keep the exported API thin; limit calls across the Objective-C boundary in hot loops. [15]

## 6. Multiplatform testing

- Put shared tests in `commonTest` with `kotlin.test`; each target keeps its own test source set
  (`androidUnitTest`, `iosTest`...) for what cannot be shared. [16]
- Run all multiplatform tests with `./gradlew allTests`, or one target with `<target>Test` (e.g.
  `iosSimulatorArm64Test`) to iterate quickly on one platform. [16]
- Prefer fakes implementing the interface (matching section 2) over JVM-only mock frameworks, which do not run on
  Native targets, a direct consequence of interface + DI in section 2. [3,4]

## 7. Structure that shows the product

A newcomer should learn what the product does from the folder tree and the class names. For new code:

- Group shared code by feature first, with the package path as the folder path; name a feature after what the user does
  (`appointment`, `heartrate`), not after a technique. Follow the module layout the project already has. [7,29]
- Name a class for its business purpose, and its file after the class. Avoid words that say nothing, such as `Util`,
  `Manager`, or `Wrapper`. A platform file with top-level declarations ends with its source set
  (`Clock.android.kt`, `Clock.ios.kt`). [29]
- Give each class and module one job. Start with one shared module; split by feature when it grows, and export the
  features to iOS through one umbrella module. [30]
- Keep data flowing one way: the platform UI calls shared logic, shared logic calls repositories, and results come back
  as `Flow` or return values. Add no new layer for looks. [1,31]
