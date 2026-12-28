# Unsafe code and FFI

Read by `rust-standards` when a task writes or reviews `unsafe` code, raw pointers, or FFI.

## Conditions for every `unsafe`

Every `unsafe` block or function meets all four:

1. A `// SAFETY:` comment above the block says why the operation is sound
   (`clippy::undocumented_unsafe_blocks`). [1]
2. It is wrapped in a safe function, so that no safe caller can cause undefined behavior [48]. A public
   `unsafe fn` has a `# Safety` section that states what the caller must uphold
   (`clippy::missing_safety_doc`). [1,12]
3. A test compares its result with a simple version written in safe code, including length 0, boundary lengths,
   and misaligned start addresses. For an FFI call with no safe equivalent, test the wrapper's behavior and say
   that there is no comparison version.
4. Run `cargo +nightly miri test`, after the check in `## When Miri cannot run`. [50]

The soundness of an `unsafe` block also depends on the safe code around it, so review the whole module when you
change either. [48]

## When Miri cannot run

- Miri needs a nightly toolchain, and has no access to most platform APIs or FFI. [50]
- It supports only some SIMD intrinsics, and checks only the code paths that the tests run. [50]
- `cargo +nightly` can make rustup download a missing nightly toolchain, and `cargo miri` can add a missing
  `rust-src` component. [63,64]
- Before the Miri command, run `rustup toolchain list`; only when it lists `nightly`, run
  `rustup component list --toolchain nightly --installed` and look for `miri` and `rust-src`.
- If one of the three is missing, do not run the Miri command. Write "Miri not run" with the reason. Do not install
  anything yourself.
- If Miri cannot run for another reason, write "Miri not run" with that reason.
- The tests still check the fallback path, even when Miri cannot run the SIMD path.

## FFI

- Give every struct and enum that crosses the boundary `repr(C)`. [49]
- At the boundary, check pointers for null and check lengths before you build a slice; `from_raw_parts` also
  needs an aligned pointer and initialized elements. [51]
- State which side frees each allocation. Memory from `CString::into_raw` goes back through `CString::from_raw`,
  never C `free`. [52]
- Do not let a panic cross a C boundary. With a non-unwinding ABI such as `extern "C"` a panic aborts the process,
  so use `catch_unwind` and return an error value. [49]
- Wrap a foreign function in a safe Rust API, and release foreign resources in `Drop`. [49]
