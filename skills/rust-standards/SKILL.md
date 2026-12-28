---
name: rust-standards
description: Rust standards for ownership, errors, API design, parallelism, tests, Cargo, and performance. Use when writing, reviewing, or planning Rust code, when the user asks for Rust best practice, or when a workflow names it as platform standards. Do not use for code in another language or for embedded no_std, WASM, GPU, or macro-writing rules.
---

# Rust standards

Standards for writing, planning, and reviewing Rust code.

Precedence: the open project's **settled** conventions (`AGENTS.md`, `CLAUDE.md`, `docs/adr/`, architecture
docs), then these standards, then general best practice. On a conflict, follow the project and say so; never
change a project convention yourself.

The output follows the user's language. Keep technical terms in English.

## Mandatory rules

- Priority: correct result, then speed, then brevity. Memory safety is part of a correct result.
- Use the fast technique from the start, only in new code and code the task touches.
- Keep the project's edition and MSRV. Use stable Rust only, unless the project already runs nightly.
- Before you say done, run the three commands in `## 6. Cargo, lints, and checks`. Report the result of each one,
  and name any command that could not run.

## Read when needed

| Task | Read |
|---|---|
| Optimize a hot path, write SIMD or `unsafe` for speed, change the allocator or a data layout, or add a crate | `performance.md` |
| Write or review `unsafe` code, raw pointers, or FFI | `unsafe-ffi.md` |
| Write or review `async` code or code on a Tokio runtime | `async.md` |
| Need the source of a rule (the `[n]` at the end of a line) | `references.md` |

## 1. Ownership and allocation

- Take `&str` and `&[T]`, not `&String` or `&Vec<T>` (`clippy::ptr_arg`). [1]
- Take ownership only when the function needs to own the value; do not borrow and then clone inside. [11]
- On a hot path, remove a `clone` whose value is not used again (`clippy::redundant_clone`), or use `clone_from`
  to reuse the target's allocation. [1,2]
- Create a `Vec`, `String`, or map with `with_capacity` when the size is known or can be estimated. [2]
- Reuse one buffer across loop iterations instead of allocating one for each item. [2]
- Do not `collect` into a temporary only to iterate it again (`clippy::needless_collect`). Append with `extend`.
  [1,3]
- For many small reads or writes on a file or socket, use `BufReader` or `BufWriter`, and call `flush` so that a
  write error is not ignored. [4]
- Use `Cow` when a value usually needs no change and only sometimes an owned copy. [5]

## 2. Errors

- Return `Result` and propagate the error with `?`. [6]
- Do not `unwrap` or `expect` a failure that can happen at run time, such as bad input or I/O
  (`clippy::unwrap_used`). Tests may. [1,7]
- Panic only for a programming error, such as a broken contract. Document the panic of a public function. [7,12]
- A library returns its own structured error type that implements `std::error::Error`, `Send`, and `Sync`,
  never `()`. [8]

## 3. API and types

- Use a newtype to keep two meanings of the same primitive type apart. [9]
- Use an enum, not a `bool` flag, to say what an argument means (`clippy::fn_params_excessive_bools`). [1,9]
- Implement the common traits that fit the type (`Debug`, `Clone`, `Eq`, `Default`), and use `From`/`TryFrom`
  for conversions. [8]
- Keep struct fields private, so the representation can change without breaking callers. [10]
- Use generics for static dispatch. Use `dyn Trait` for a mixed collection or when code size matters. [11]

## 4. Parallelism

- For CPU-bound work over large data, use data parallelism, such as Rayon parallel iterators. [15]
- Work on chunks (`par_chunks`), not one job for each tiny item. [13]
- Keep small work sequential, or set `with_min_len` so that Rayon does not split below that length. [14]
- Combine partial results with `fold` or `reduce`, not with a shared lock taken inside the loop. [16]

## 5. Tests

- Test behavior through the public API; integration tests in `tests/` can use only that. [17]
- Cover empty input, boundaries, and error conditions. [19]
- Give public API a doc example that `cargo test` runs, and use `?` in it, not `unwrap`. [12,18]

## 6. Cargo, lints, and checks

Run these before you say done:

- `cargo fmt --check` [20]
- `cargo clippy --all-targets -- -D warnings` [21]
- `cargo test`, which runs unit, integration, and documentation tests. [22]

In a workspace, these can skip the edited crate. Add `--workspace` to clippy and test and `--all` to fmt, or
select the edited crate with `-p`. [20,21,22]

Add the templates below only when the user agrees. They change how the project builds and lints.

```toml
[lints.clippy]
undocumented_unsafe_blocks = "warn"
redundant_clone = "warn"
needless_collect = "warn"

[profile.release]
lto = "fat"
codegen-units = 1
```

- `[profile.release]` goes in the root `Cargo.toml`: Cargo ignores profiles in member manifests. [24,62]
- `[lints]` applies only to its own package. In a workspace, put `[workspace.lints.clippy]` in the root
  `Cargo.toml` and `[lints] workspace = true` in each member. [23,62]
- `lto` and `codegen-units = 1` can make the program faster at the cost of a longer build. [25]
- A library does not set `panic`: profile settings in a dependency are ignored, so the final binary decides.
  [24]

## Report

Tell the user the commands you ran and their results, any measurement, and what you did not check.
