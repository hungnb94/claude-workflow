# Performance

Read by `rust-standards` when a task has a hot path, writes SIMD or `unsafe` for speed, changes the allocator or a
data layout, or adds a performance crate.

## Measure

- Measure a release build, on the same machine with the same input, before and after, and record both numbers.
  [25,26]
- Measuring is required for SIMD, `unsafe`, and allocator changes. Drop the version that is not faster.
- If you cannot measure, say so. Do not claim that the code is faster.
- Profile to find the hot path before you optimize it, and keep a benchmark for it. [27]

## SIMD

- Try an approved crate before you write SIMD by hand, for example `memchr` for byte search. [33]
- Detect a CPU feature above the target's baseline at run time (`is_x86_feature_detected!`), and always keep a
  fallback for a CPU without it. [28]
- Do not build a release with `target-cpu=native`: it generates code for the processor of the build machine. [30]
- `std::simd` needs nightly Rust. [29]

## Allocator

- Set `#[global_allocator]` in a binary, not in a library: a program can have only one, across all its
  dependencies. [31]

## Data layout

- Keep data that is read together contiguous, and avoid nested heap indirection in hot types. [27]
- Make a type that is created or copied often smaller, for example by boxing a large, rare enum variant. [32]
- Use struct-of-arrays when a loop reads only a few fields of many records. [34]

## Approved crates

| Crate | Use when | Source |
|---|---|---|
| `memchr` | Searching for a byte or a substring | [33] |
| `aho-corasick` | Searching for many patterns at once | [35] |
| `rayon` | CPU-bound data parallelism | [15] |
| `rustc-hash` | Hashing short keys such as integers from trusted input (no HashDoS protection) | [36,37] |
| `smallvec` | A list on a hot path that is usually very short | [38] |
| `bumpalo` | Many small allocations that are freed together | [39] |
| `bytes` | Sharing network buffers without copying | [40] |
| `bytemuck` | Casting plain data types without writing `unsafe` | [41] |
| `itoa` | Formatting integers in a hot loop | [42] |
| `crossbeam-channel` | A multi-producer, multi-consumer channel between threads | [43] |
| `tokio` | The async runtime, when the project needs async | [44] |
| `mimalloc` | A global allocator for a binary that allocates a lot | [45,46] |
| `criterion` | Benchmarks (dev-dependency) | [47] |

For a crate that is not in this table and not already in the project, ask the user before you add it.
