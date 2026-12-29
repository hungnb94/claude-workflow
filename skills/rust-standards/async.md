# Async Rust

Read by `rust-standards` when a task writes or reviews `async` code or code on a Tokio runtime.

## CPU-bound work

- Do not use async for work that is only CPU-bound; use threads or Rayon. [61]
- Do not run CPU-bound or blocking work on an async worker: it stops other tasks from running. Use
  `spawn_blocking`, or a `rayon` job that sends its result back through a `oneshot` channel. [44,53]
- A `spawn_blocking` task cannot be aborted after it starts, so a long one needs its own way to stop. [53]

## Bounds

- Limit how much work runs at the same time, for example with a semaphore or a bounded channel. Unbounded
  queues and unlimited spawning let load grow without limit. [53,54,55]

## Locks

- Do not hold a `std` lock guard across `.await` (`clippy::await_holding_lock`). A `std::sync::Mutex` is fine for
  a short, rarely contended critical section; use the Tokio mutex only when the guard must live across
  `.await`. [1,56]

## Failures, timeouts, and shutdown

- Handle the `JoinError` of an awaited task: the task may have panicked or been cancelled. [57]
- Put a `timeout` on I/O with an external system. [58]
- In `select!`, check that each branch is cancellation safe, because the other branches are dropped when one
  completes. [59]
- Shut down gracefully: detect the signal, tell the tasks to stop, and wait for them to finish. [60]
