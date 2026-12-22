---
name: android-standards
description: Android and Kotlin coding standards for coroutines, Flow, Clean Architecture, MVVM, Hilt, Compose, testing, and Java to Kotlin migration. Use when writing, reviewing, or planning Android code in Kotlin or Java, when the user asks for "chuẩn Android" or Android best practice, or when a workflow names it as platform standards. Do not use for shared KMP code (use kmp-standards) or non-Android code.
---

# Android/Kotlin standards

Chuẩn để viết, lên phương án và review code Android/Kotlin. Mọi ví dụ là minh hoạ generic, không gắn với
tên module, lớp hay pattern của một dự án cụ thể.

Quy ước **đã chốt** của dự án đang mở thắng (`AGENTS.md`, `CLAUDE.md`, `docs/adr/`, tài liệu kiến trúc),
rồi tới chuẩn này, rồi tới best practice chung. Khi mâu thuẫn thì theo dự án và nói rõ điều đó; không tự
đổi quy ước dự án. Dự án chưa chốt điểm nào thì dùng chuẩn này làm mặc định.

The output follows the user's language. Keep technical terms in English.

## Mandatory rules

- Chỉ áp cho code mới và code task đang chạm. Không sửa code không liên quan, không migrate hàng loạt
  code Java chưa đụng tới.
- Migrate Java -> Kotlin chỉ khi task sửa logic đáng kể trong file đó, và là commit riêng đứng trước
  commit đổi hành vi (`migration.md`).
- Test theo hành vi qua API công khai (mục Testing).
- Không thêm abstraction (Strategy, Hilt map multibinding, gateway) hay đưa component
  vào `:core:ui` hoặc module dùng chung khi chỉ có 1 consumer.
  Interface đếm theo implementation, không theo consumer (luật interface ở mục SOLID).
- Mỗi commit một thay đổi nhỏ; test không tính vào độ lớn thay đổi.

## Read when needed

| Task | Đọc |
|---|---|
| Chạm code Java, migrate Java -> Kotlin, nối Flow/coroutine với code Java, hoặc chạm text field value-based | `migration.md` |
| Cần nguồn của một luật (số `[n]` cuối dòng) | `references.md` |

## Kotlin Coroutine

- Inject `CoroutineDispatcher` qua constructor,
  không hardcode `Dispatchers.IO`/`Default` - để test bằng `TestDispatcher`. [1]
- Suspend function phải main-safe: tự `withContext` bên trong, caller không cần biết dispatcher nào. [1]
- Tạo coroutine gắn UI bằng `viewModelScope.launch`;
  việc cần sống lâu hơn 1 màn hình dùng `CoroutineScope` được inject riêng, không phải `viewModelScope`. [1]
- Không dùng `GlobalScope`. [1]
- Không nuốt `CancellationException` (luôn rethrow); bắt exception cụ thể (`IOException`...),
  không bắt tràn lan `Exception`/`Throwable`; dùng `ensureActive()` trong vòng lặp dài để cancel hợp tác. [1]

## Kotlin Flow

- Flow cold và lazy mặc định - nhiều collector sẽ chạy lại producer nhiều lần;
  dùng `stateIn`/`shareIn` khi cần chia sẻ 1 lần cho nhiều collector. [2]
- Bắt lỗi bằng operator `catch` giữa chuỗi, không bọc `try/catch` quanh `collect`; nhớ `flowOn` chỉ ảnh hưởng upstream,
  không ảnh hưởng `catch` phía downstream. [2]
- Emit từ callback/thread khác dùng `callbackFlow { ...; awaitClose { ... } }`,
  không dùng `flow {}` - đây là cầu nối phù hợp để bridge code Java callback-based sang Flow. [2]
- Ở UI, collect bằng `collectAsStateWithLifecycle()` (Compose) hoặc `repeatOnLifecycle` -
  tránh lãng phí tài nguyên khi collect ngoài lifecycle hiển thị. [2,12]
- Room DAO trả `Flow<List<T>>` cho dữ liệu cần tự động emit khi DB đổi. [2]
- Đặt tên hàm trả stream dạng `get{Model}Stream(): Flow<Model>`
  khi cần phân biệt rõ với hàm one-shot (`get{Model}(): Model`) cùng tên gốc. [11]

## SOLID (applied selectively)

- Áp dụng tăng dần, có chọn lọc - không áp cứng cả 5 nguyên tắc lên mọi class;
  bắt đầu từ chỗ đau nhất (một interface quá lớn, một phụ thuộc khó test). [14]
- SRP: ViewModel không chứa logic truy cập dữ liệu/network; đẩy xuống Repository/UseCase. [3]
- SRP - phép thử 1 câu: mô tả class trong 1 câu, liệt kê MỌI trách nhiệm của class SAU thay đổi
  (không gom chung chung kiểu "xử lý broadcast"); nếu câu phải dùng "và/and" thì class vi phạm
  SRP -> tách trách nhiệm mới ra class riêng, test hành vi qua API công khai. Ví dụ: thêm `isEcsPass()`
  (luật nghiệp vụ ECS pass/fail) vào `FemomBroadcastSender` -> mô tả thành "gửi broadcast VÀ quyết
  định ECS pass/fail" -> tách `EcsPassPolicy`, test hành vi của luật ECS. [15]
- SRP - ranh giới YAGNI: không tách helper private nhỏ dùng state của class;
  không tách khi class chỉ có 1 lý do thay đổi; áp dụng chọn lọc như đầu mục. [14]
- OCP: thêm trường hợp mới bằng `sealed interface`/`sealed class` + `when` exhaustive hoặc bảng map/dispatch,
  không nối dài chuỗi `if-else`/`switch` kiểm tra `==` cụ thể. [14]
- DIP: ViewModel/UseCase phụ thuộc interface của Repository, bind bằng Hilt `@Binds`, không phụ thuộc class cụ thể. [7]
- ISP: interface nhỏ theo đúng nhu cầu của caller; không gộp nhiều trách nhiệm vào 1 interface lớn. [14]
- Interface đếm theo implementation, không theo consumer (nơi gọi). Nguồn dữ liệu thứ 2 mà task cần
  (fake, mock, stub, offline, demo, backend chưa xong; chọn lúc build, runtime hay trong test) là implementation thứ 2,
  kể cả khi chỉ có 1 consumer. Chỉ 1 implementation và task không cần nguồn thứ 2 thì không tạo interface -
  tránh over-engineering. [6,11,14,28]
- Không dùng Strategy/Hilt map multibinding/gateway khi chỉ có 1 consumer; không đưa component vào `:core:ui`
  (hay module dùng chung khác) khi chỉ có 1 nơi dùng - chờ nơi dùng thứ 2 (rule of three). [14,17]

## Clean Architecture ánh xạ vào UI -> Domain -> Data

- Chỉ dùng **nguyên tắc** dependency rule (lớp dưới không biết lớp trên; phụ thuộc qua abstraction hướng vào trong),
  ánh xạ vào đúng 3 lớp UI -> Domain -> Data đã có -
  không đặt tên lớp/khái niệm kiến trúc mới (không thêm 4 vòng đồng tâm kinh điển, không MVI/Redux). [3]
- Domain layer là **optional**: chỉ tạo UseCase khi logic dùng lại ở >= 2 ViewModel
  hoặc một ViewModel đã quá phức tạp. [3]
- UI/ViewModel không gọi thẳng DataSource -
  luôn qua Repository (1 nguồn dữ liệu/Single Source of Truth cho mỗi loại dữ liệu). [3]

## MVVM và luồng dữ liệu một chiều (UDF)

- Mỗi màn hình có đúng 1 `val uiState: StateFlow<T>` bất biến (data class/sealed class).
  Ngoại lệ duy nhất: property `TextFieldState` chỉ đọc do ViewModel giữ cho text input (luật text input bên dưới). [3,4]
- Dựng `uiState` theo loại đầu vào: chỉ sự kiện/one-shot (hành động người dùng, text đổi, kết quả request) ->
  `MutableStateFlow` private + `update { it.copy(...) }` + `asStateFlow()`; chỉ stream dữ liệu (repository) ->
  `combine` + `stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), initial)`;
  cả hai -> `MutableStateFlow` private `combine` với stream rồi `stateIn`.
  Form không `combine` các input của chính nó; `combine` chỉ dành cho stream dữ liệu thật. [19]
- Không expose kiểu mutable (`MutableStateFlow`) ra ngoài ViewModel - chỉ expose `StateFlow`/`Flow` immutable;
  ngoại lệ duy nhất là `TextFieldState` nói ở trên. [1]
- Unidirectional Data Flow: state chảy xuống UI, event/hành động chảy lên qua hàm public của ViewModel;
  ngoại lệ duy nhất là text người dùng gõ, đi lên qua `TextFieldState` do ViewModel giữ (ngoại lệ ở luật `uiState`);
  lỗi biểu diễn như 1 trường trong `uiState` (message/flag), không throw ra UI. [3,4]
- ViewModel không giữ tham chiếu `Activity`/`Context`/`View`. [3]
- Sự kiện one-shot: ưu tiên mô hình hoá thành state khi có thể;
  chỉ dùng cơ chế event riêng khi thật sự cần thiết và dự án đã có quyết định rõ cho trường hợp đó. [4]
- Text input Compose mới dùng `TextFieldState`; code mới không dựng `TextField(value, onValueChange)` từ `StateFlow`.
  Text không nằm trong `UiState` (không `String` song song, không đặt `TextFieldState` vào data class);
  `UiState` chỉ giữ thứ suy ra từ text (lỗi validate, nút submit bật, kết quả).
  Ghi text chỉ qua `edit`, `setTextAndPlaceCursorAtEnd` hoặc `clearText`. [21,22]
- Nơi đặt: khi ViewModel đọc hoặc ghi text,
  mặc định ViewModel giữ một `val <field>: TextFieldState` cho mỗi field, cạnh `uiState`.
  Khi nào đặt ở UI: mục Compose state hoisting. [21]
- Đường đưa text vào `uiState` chọn theo version Compose Foundation trong build (`libs.versions.toml`
  hoặc BOM): >= 1.14 dùng đường `onTextChanged` (`TextFieldState(onTextChanged = ...)` cập nhật `_uiState` đồng bộ);
  thấp hơn dùng đường `snapshotFlow` (collect `snapshotFlow { state.text }` rồi `update`).
  Các luật khác chỉ gọi tên hai đường này. [22,23]
- `onTextChanged` không sửa chính state đó (ném `IllegalStateException`) và không làm việc async.
  Việc async theo text (search, validate remote)
  dùng `snapshotFlow { state.text }` + `debounce` + `collectLatest`. [20,22]
- Không start collector `snapshotFlow` (của đường `snapshotFlow` hay của việc async) trong `init` của ViewModel:
  Google không cho launch việc async trong `init`/constructor (rò object chưa khởi tạo xong),
  và với ViewModel giữ Compose/snapshot state như `TextFieldState`,
  coroutine start trong `init` đọc hoặc ghi state đó có thể ném `IllegalStateException`.
  Start từ UI, ví dụ hàm suspend gọi trong `LaunchedEffect`;
  đây là ngoại lệ của luật `viewModelScope.launch` ở mục Kotlin Coroutine:
  collector chạy trong scope của `LaunchedEffect`, không phải `viewModelScope.launch` trong `init`. [19]
- Process death: `TextFieldState` trong ViewModel không tự lưu.
  Field đáng khôi phục lưu qua `SavedStateHandle.saveable` với `TextFieldState.Saver`
  (cần opt-in `@SavedStateHandleSaveableApi`, artifact `lifecycle-viewmodel-compose`) hoặc `setSavedStateProvider`.
  State restore bằng `Saver` mất `onTextChanged`;
  đường `onTextChanged` restore bằng `TextFieldState.Saver(onTextChanged)` như API reference hướng dẫn.
  Không lưu mật khẩu. [21,22,24]
- Field value-based cũ (`TextField`/`BasicTextField` nhận `value` + `onValueChange`,
  deprecated từ Compose Foundation 1.13.0-alpha03): cập nhật state đồng bộ trên main thread,
  không gọi hàm suspend trước khi cập nhật; chuyển sang `TextFieldState` theo `migration.md`. [21,23]
- Submit form đọc thẳng `textFieldState.text.toString()`, không đọc `uiState.value`,
  ở mọi màn hình kể cả màn hình dựng bằng `stateIn` (khi chưa có collector, giá trị đó có thể cũ). [20]

## Best practice bổ sung

### Xử lý lỗi

- Lỗi hiển thị cho người dùng là 1 trường trong `uiState` (message/flag), không phải exception ném ra ngoài UI. [4]
- Dùng `runCatching`/`Result` built-in của Kotlin chỉ ở ranh giới cụ thể (vd. Repository) khi cần phân biệt loại lỗi -
  không tạo wrapper `Result<Success, Error>` generic phủ toàn bộ data layer. [1,4]
- `runCatching` quanh code có suspend phải rethrow `CancellationException`, không nuốt. [1]

### Null-safety và bất biến

- Hạn chế dùng `!!`; ưu tiên `?:`, smart-cast, `val` thay vì `var`. [10]
- Ưu tiên data class bất biến, dùng `copy()` thay vì mutate; tách rõ collection mutable/read-only. [13]
- Khi Java gọi/được gọi từ Kotlin,
  khai báo rõ nullability (`@Nullable`/`@NonNull` phía Java) để tránh platform type rò rỉ vào code Kotlin. [8,10]

### Testing

- TDD Red -> Green -> Refactor: viết test fail trước, code tối thiểu cho pass, rồi refactor. [16]
- Hàm/class mới có logic (rẽ nhánh, vòng lặp, tính toán) phải có test nằm cùng commit của task;
  miễn trừ chỉ cho hàm ủy quyền thuần, getter, wiring. [6,16]
- Test theo hành vi qua API công khai (ViewModel `uiState`, UseCase, Repository),
  không bắt buộc 1 file test cho mỗi class; bỏ test cho class chỉ chứa dữ liệu, serializer/mapper đơn giản.
  Test không tính vào độ lớn thay đổi. [6,18]
- Ưu tiên fake hơn mock - fake nhẹ, không cần framework mock, dễ đọc;
  mock chỉ dùng khi cần verify tương tác (gọi bao nhiêu lần, tham số gì) mà fake không diễn đạt được. [6]
- Test coroutine/Flow bằng `runTest`,
  inject `TestDispatcher` (`StandardTestDispatcher`/`UnconfinedTestDispatcher`) thay vì dispatcher thật;
  mọi `TestDispatcher` trong một test dùng chung một `TestCoroutineScheduler` (truyền `testScheduler` của `runTest`). [1,6,29,30]
- Test ViewModel qua `uiState` quan sát được, test Repository qua fake data source. [6]
- Đường `snapshotFlow`: unit test không có Compose runtime nên `snapshotFlow` không emit sau khi sửa `TextFieldState`;
  gọi `Snapshot.sendApplyNotifications()` (rồi `runCurrent()`) sau mỗi edit,
  hoặc đưa bước này vào một test rule dùng chung.
  Đường `onTextChanged` không cần bước này. [22,26]

### Dependency Injection với Hilt

- Constructor injection (`@Inject constructor`) là cách chính; dùng `@Binds` cho interface thay vì `@Provides`. [7]
- Tránh anti-pattern: inject `ViewModel` vào `Repository`; inject `Context` tràn lan; lạm dụng `@Singleton`;
  trộn Service Locator thủ công với Hilt; nhét business logic vào Module DI. [7]
- Anti-pattern: `if (useMock)` hay cờ `BuildConfig` chọn nguồn dữ liệu bên trong Repository hoặc DataSource;
  mock data viết cứng trong API client hoặc interceptor thật.
  Chọn implementation ở module DI: `@Binds` theo flavor hoặc build variant, `@TestInstallIn` trong test. [11,27,28]

### Compose state hoisting

- Hoist state lên tới common parent thấp nhất của mọi composable cần đọc state đó. [5]
- Ưu tiên truyền tham số (property drilling) hơn tạo wrapper class chỉ để gom state. [5]
- State UI thuần tuý (vd. dropdown mở/đóng) giữ tại composable (`remember`/`rememberSaveable`);
  chỉ đẩy lên ViewModel khi có business logic thật sự cần đọc/ghi state đó. [5]
- Dùng `rememberTextFieldState` ở UI thay cho `TextFieldState` trong ViewModel
  khi ViewModel/presenter không được phụ thuộc Compose (ví dụ presenter dùng chung với iOS) hoặc khi chỉ UI cần text;
  gửi text lên ViewModel khi submit. [21,25]
- Biến đổi input (lọc, giới hạn độ dài) dùng `InputTransformation`, biến đổi hiển thị
  (mask, định dạng) dùng `OutputTransformation`; không dùng `onValueChange` hay `VisualTransformation`. [21]
