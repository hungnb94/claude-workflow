# Platforms

Registry read through `standards-lookup.md`
(next to this file) by `solution-brainstorm` Step 1 and `requirements-interview`.
Each `##` section is one platform.
To add a platform, add a section here; do not edit a caller.

Every section has a **Detect** line. A section is either:

- Self-described: **Standard architecture**, **Patterns**, **Anti-patterns**, **Outdated signals**.
- Pointer: **Standards** naming a standards skill as `skill <name>`,
  plus an optional **Outdated signals** line for what the standards skill does not cover.
  `standards-lookup.md` says how to find and read the skill.
  The skill is the single source of truth, so do not copy its content here.

## Android

- **Detect**: a Gradle build file that applies an Android application or library plugin;
  an Android manifest; `src/main` with `res/`.
- **Standards**: skill `android-standards`.
  Its `migration.md` holds the Java to Kotlin and value-based text field migration rules.
- **Outdated signals**: the Kotlin Android Extensions plugin (synthetics); `AsyncTask`; Support Library
  (`android.support.*`) instead of AndroidX; `kapt` where KSP is available; value-based `TextField`/`BasicTextField`
  (`value` + `onValueChange`) instead of `TextFieldState`; `VisualTransformation` instead of `OutputTransformation`.

## Kotlin Multiplatform

- **Detect**: the Kotlin multiplatform Gradle plugin in a build file; `commonMain/` and per-target source set folders.
  A project that also has the Android plugin is still Kotlin Multiplatform.
- **Standards**: skill `kmp-standards`.
- **Outdated signals**: `freeze()` calls or the legacy Kotlin/Native memory model;
  `kotlinx-coroutines` `-native-mt` artifacts;
  deprecated target shortcuts such as `ios()` instead of the default hierarchy template;
  versions declared outside `gradle/libs.versions.toml`; the Kotlin Android Extensions plugin.

## iOS

- **Detect**: an Xcode project or workspace; a Swift package manifest; `.swift` sources with an app target and `Info.plist`.
- **Standard architecture**: UI (Views) / presentation (ViewModels) / domain
  (use cases, optional) / data (repositories, services).
- **Patterns**: MVVM with SwiftUI and observable state; unidirectional data flow;
  repository over network and persistence; dependency injection by initializer or environment;
  structured concurrency (async/await, actors); coordinator or typed navigation path for flow;
  a protocol for a data source with a second source the task needs (fake, mock, demo, offline),
  the real or fake implementation picked at injection or by build configuration.
- **Anti-patterns**: massive view controller; business logic inside views; singletons as hidden dependencies;
  shared mutable state without actor isolation; force unwraps on external data; completion-handler pyramids in new code;
  a mock flag branching inside a repository or service; mock data hard-coded in the real API client.
- **Outdated signals**: Objective-C sources;
  UIKit-only screens with storyboards in a project that targets modern SwiftUI; completion handlers or Combine chains
  where async/await is available; `ObservableObject` where the Observation framework is available.

## Flutter

- **Detect**: `pubspec.yaml` with a `flutter:` key; `lib/main.dart`.
  A Flutter project often has an `android/` or `ios/` folder; it is still Flutter.
- **Standard architecture**: UI layer (views and view models) / data layer (repositories and services).
  A domain layer is optional for complex logic.
- **Patterns**: MVVM; repository as single source of truth; immutable state; unidirectional data flow;
  dependency injection with a provider-style package; feature-first folders; a typed router;
  an abstract class for a repository or service with a second source the task needs (fake, mock, demo, offline),
  the real or fake implementation picked at injection or by flavor.
- **Anti-patterns**: business logic in widgets; `setState` for state shared across screens;
  widgets calling network or storage directly; god view models; deep widget trees without extraction;
  unbounded `BuildContext` passing into logic;
  a mock flag branching inside a repository or service; mock data hard-coded in the real API client.
- **Outdated signals**: no null safety; `scoped_model` or very old state packages;
  deprecated navigator-1 route tables in a project that uses a router package;
  widgets from deprecated APIs flagged by the analyzer.

## Web frontend

- **Detect**: a package manifest with a UI framework dependency; a bundler or framework config;
  `src/` with components, pages or routes.
- **Standard architecture**: components (presentational) / feature modules (containers, hooks or services) / data access
  (API client, query cache) / shared UI and utilities.
- **Patterns**: component composition; colocated feature folders; server state in a query cache,
  client state kept small; typed API client; accessibility by default; code splitting by route;
  error and loading boundaries; tests at the component and user-flow level;
  a typed interface for the API client with a second source the task needs (mock, demo, offline),
  the real or mock implementation picked at the composition root, by build mode, or by request mocking in tests.
- **Anti-patterns**: prop drilling through many levels; global store for server data;
  business logic in presentational components; fetching inside deeply nested components; untyped API responses;
  barrel files that break tree shaking;
  a mock flag branching inside the API client or a data hook; mock data hard-coded in the real API client.
- **Outdated signals**: AngularJS (1.x); class components and legacy lifecycle methods in a hooks-based codebase;
  Create React App tooling; jQuery-driven DOM updates;
  JavaScript without types in a project that already uses TypeScript elsewhere.

## Rust

- **Detect**: a `Cargo.toml`; `.rs` sources.
  When `## Backend` also matches, this section wins and Backend is secondary context.
  When the `Cargo.toml` sits inside an app of another platform,
  the section of the code the task changes wins.
- **Standards**: skill `rust-standards`.
- **Outdated signals**: `lazy_static` or `once_cell` where the MSRV has `std::sync::LazyLock` (1.80) or
  `OnceLock` (1.70); `extern crate` that the edition no longer needs; `static mut`; `async-std` (discontinued);
  `try!` instead of `?`.

## Backend

- **Detect**: a server framework dependency; controllers, routes or handlers; database migrations;
  a Dockerfile or deployment descriptor; no UI sources.
- **Standard architecture**: transport (controllers, handlers) / application (use cases) / domain
  (entities, rules) / infrastructure (persistence, messaging, external clients).
- **Patterns**: layered or hexagonal architecture; repository over persistence; DTOs at the boundary;
  input validation at the edge; idempotent writes and retries for external calls; transactions around one use case;
  structured logging, metrics and tracing; configuration from the environment; versioned APIs;
  migrations in version control;
  a port (interface) for an external client or repository with a second source the task needs
  (fake, stub, sandbox, offline), the adapter picked by dependency injection or configuration.
- **Anti-patterns**: business logic in controllers; domain entities leaked as API responses; N+1 queries;
  shared mutable state across requests; swallowed exceptions; secrets in code;
  chatty calls between services without timeouts;
  a mock flag branching inside a repository or external client; mock data hard-coded in the real client.
- **Outdated signals**: raw SQL string concatenation; unsupported runtime or framework versions;
  synchronous blocking calls in an async stack; hand-rolled auth or password hashing; schema changes applied by hand.

## Claude Code agent artifacts

- **Detect**: the task creates or changes a skill (`SKILL.md`),
  a hook (`hooks/hooks.json` or `hooks` in `.claude/settings.json`), a slash command (`.claude/commands/`),
  a subagent (`agents/*.md` or `.claude/agents/`), CLAUDE.md or AGENTS.md.
  A Claude Code plugin manifest (`.claude-plugin/plugin.json`) alone does not match;
  a task in a plugin repo that touches none of these files uses the section of the code it changes.
  When the task changes one of these files, this section wins over the app platform sections;
  keep the app platform as secondary context.
- **Standards**: skill `agent-authoring`.
- **Outdated signals**: a new `.claude/commands/` file where a skill folder fits;
  rules made stronger with IMPORTANT or capitals instead of a hook; a skill description that lists its steps;
  reference files nested more than one level below `SKILL.md`.
