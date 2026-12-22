# Incremental migration (Java -> Kotlin, value-based text fields)

Read by `android-standards` when a task touches Java code, migrates Java -> Kotlin, bridges Flow/coroutines to
Java, or touches a screen with a value-based text field (last section).

- Migrate a file only when the task changes significant logic in it (not for a 1-2 line change). Commit it
  separately before the behavior change; make a large migration its own task.
- Strangler/boy-scout: migrate only what the task touches, no new old-pattern code, no big-bang rewrite. [9]
- Migrate by file/class/package, not a whole module at once. [8,9]
- Write or keep tests before converting, with existing tests as the safety net. Each conversion step builds and
  passes tests before the next; commit the automatic (J2K) conversion and manual edits separately for review. [9]
- Suggested order without other constraints: leaf model/utility -> data source/repository -> ViewModel -> UI. [9]
- Keep the Java callers' API with `@JvmStatic`, `@JvmOverloads`, `@file:JvmName`, `@Throws` as
  needed; enable Android Studio's Kotlin Interoperability lint check to catch friction early. [8]

## Bridge Flow/coroutines to Java code

1. **Java callback/listener -> Flow**: wrap the listener in `callbackFlow { ...; awaitClose { unregister() } }`.
2. **Kotlin suspend/Flow -> Java caller** (remaining Java Activity/Fragment): provide a Kotlin adapter
   function/class taking a `LifecycleOwner` + a Java callback interface, using `lifecycleScope.launch` +
   `repeatOnLifecycle` inside so it stops with the lifecycle. If an ADR in the open project defines this bridge
   pattern, follow it instead of rewriting.
3. **Blocking bridge**: use `runBlocking` only in tests or an entrypoint sure not to run on the main thread, never
   call it on the main thread; prefer the two patterns above.
4. Java UI still on LiveData: bridge temporarily with `flow.asLiveData()`; remove it once the UI is Kotlin/Compose.

Pattern 1 example:

```kotlin
fun locationUpdates(source: JavaLocationSource): Flow<Location> = callbackFlow {
    val listener = JavaLocationSource.Listener { trySend(it) }
    source.registerListener(listener)
    awaitClose { source.unregisterListener(listener) }
}
```

Pattern 2 example:

```kotlin
fun collectForJava(owner: LifecycleOwner, flow: Flow<Data>, callback: JavaCallback<Data>) {
    owner.lifecycleScope.launch {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            flow.collect { callback.onData(it) }
        }
    }
}
```

## Value-based text field -> `TextFieldState`

- Convert a value-based `TextField`/`BasicTextField` (`value` + `onValueChange`) to `TextFieldState` only on the
  screen the task changes, not other screens; until then keep state updates synchronous, with no suspending. [21]
