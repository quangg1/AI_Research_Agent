# Ôn tập Backend & AI Platform

> Tài liệu ôn phỏng vấn. Không thuộc dự án — có thể xóa hoặc thêm vào `.gitignore`.
>
> Ví dụ code lấy từ chính repo này để dễ liên hệ.

**Mục lục**
1. [Python](#1-python)
2. [Pydantic v2](#2-pydantic-v2)
3. [FastAPI](#3-fastapi)
4. [MCP](#4-mcp)
5. [PostgreSQL](#5-postgresql)
6. [Tự kiểm tra](#6-tự-kiểm-tra)

---

# 1. Python

## 1.1 async/await — mô hình đồng thời

### Vấn đề nó giải quyết

Một server xử lý request, 90% thời gian là **ngồi chờ**: chờ database trả lời, chờ API bên ngoài, chờ đọc file. Trong lúc chờ, CPU không làm gì.

```
ĐỒNG BỘ (sync)                    BẤT ĐỒNG BỘ (async)
Request A: ├──chờ DB 100ms──┤      A: ├─chờ─┤
Request B:                  ├──chờ─┤  B:  ├─chờ─┤
Request C:                         ├─┤  C:   ├─chờ─┤
Tổng: 300ms                        Tổng: ~100ms
```

> **async KHÔNG làm code chạy nhanh hơn.** Nó làm CPU không ngồi không trong lúc chờ I/O.

### Khái niệm cốt lõi

| Từ khóa | Nghĩa |
|---|---|
| `async def` | Định nghĩa **coroutine** — gọi nó trả về object, chưa chạy |
| `await` | Chạy coroutine và **nhường quyền** cho việc khác trong lúc chờ |
| **event loop** | Vòng lặp điều phối, quyết định coroutine nào chạy tiếp |

```python
async def lay_du_lieu():
    return 42

# SAI — chỉ tạo object, không chạy
x = lay_du_lieu()          # <coroutine object>

# ĐÚNG
x = await lay_du_lieu()    # 42  (trong async def)
x = asyncio.run(lay_du_lieu())   # 42  (ở ngoài)
```

### Chạy song song

```python
import asyncio

# TUẦN TỰ — 3 giây
a = await goi_api_1()      # 1s
b = await goi_api_2()      # 1s
c = await goi_api_3()      # 1s

# SONG SONG — 1 giây
a, b, c = await asyncio.gather(goi_api_1(), goi_api_2(), goi_api_3())

# CHẠY NỀN, không chờ
task = asyncio.create_task(viec_nen())
# ... làm việc khác ...
await task                 # chờ khi cần kết quả
```

> `gather` là thứ hay bị hỏi: *"có 10 request độc lập, làm sao nhanh nhất?"* → `asyncio.gather(*[f(x) for x in items])`.

### Bẫy lớn nhất: chặn event loop

```python
# ❌ SAI — chặn TOÀN BỘ server, mọi request khác đứng im
async def xu_ly():
    time.sleep(5)              # hàm đồng bộ, không nhường quyền
    ket_qua = tinh_toan_nang() # CPU-bound

# ✅ ĐÚNG
async def xu_ly():
    await asyncio.sleep(5)                        # phiên bản async
    ket_qua = await asyncio.to_thread(tinh_toan_nang)  # đẩy sang thread
```

> **Quy tắc:** trong `async def`, mọi lời gọi tốn thời gian phải có `await`. Thấy một hàm chậm không có `await` là nghi ngay.

### Async generator — dùng nhiều trong streaming

```python
async def doc_tung_mau():
    for i in range(3):
        await asyncio.sleep(0.1)
        yield {"seq": i}          # ← yield trong async def

async for frame in doc_tung_mau():
    print(frame)
```

Repo này dùng ở [runtime.py](apps/agent/app/runtime.py) — `stream_execution` là async generator, đẩy từng frame ra cho API ngay khi có, không đợi chạy xong cả pipeline.

### Async context manager

```python
async with pool.acquire() as conn:     # mở
    await conn.execute(...)
# tự đóng khi ra khỏi khối
```

Dùng cho connection pool, session HTTP, lock.

### Câu hỏi phỏng vấn

**"async khác thread và process thế nào?"**

| | Cơ chế | Hợp với | Số luồng |
|---|---|---|---|
| **async** | 1 luồng, nhường quyền khi chờ | I/O-bound | 1 |
| **thread** | Nhiều luồng, OS chuyển đổi | I/O-bound, thư viện cũ không async | N |
| **process** | Nhiều tiến trình riêng | **CPU-bound** | N |

> Python có **GIL** (Global Interpreter Lock) — chỉ một luồng chạy bytecode tại một thời điểm. Nên thread **không** giúp cho CPU-bound; phải dùng process.

**"Khi nào KHÔNG nên dùng async?"**
> Khi tác vụ là CPU-bound, hoặc khi thư viện bạn dùng không hỗ trợ async (dùng thread pool thay thế), hoặc khi chương trình đơn giản không có đồng thời — async thêm phức tạp mà không được lợi.

---

## 1.2 Type hint

### Cú pháp cần thuộc

```python
from typing import Optional, Union, Literal, Any, Callable

def f(
    a: int,
    b: str = "mặc định",
    c: list[str] | None = None,        # Python 3.10+, thay cho Optional[list[str]]
    d: dict[str, int] = {},
    e: Literal["error", "warning", "ok"] = "ok",   # chỉ nhận 3 giá trị này
) -> tuple[bool, str]:
    ...
```

| Kiểu | Nghĩa |
|---|---|
| `int \| None` | Có thể là int hoặc None (cách viết mới của `Optional[int]`) |
| `int \| str` | Một trong hai (cách viết mới của `Union[int, str]`) |
| `Literal["a","b"]` | **Chỉ** nhận đúng các giá trị liệt kê |
| `list[str]` | Danh sách chuỗi |
| `Callable[[int], str]` | Hàm nhận int trả str |
| `Any` | Bất cứ gì — dùng khi bí, càng ít càng tốt |

### Vì sao quan trọng ở job này

Type hint **không chỉ để đọc cho đẹp**:

```
Pydantic  → dùng type hint để VALIDATE dữ liệu lúc chạy
FastAPI   → dùng để validate request + sinh tài liệu OpenAPI
MCP       → dùng để sinh JSON Schema cho LLM đọc
mypy      → dùng để bắt lỗi trước khi chạy
```

> **`Literal` đặc biệt hữu ích cho validator** — JD yêu cầu mức độ nghiêm trọng, và `Literal["error","warning","info"]` vừa tự validate vừa cho frontend biết chính xác có những giá trị nào.

---

# 2. Pydantic v2

## 2.1 BaseModel — nền tảng

```python
from pydantic import BaseModel, Field

class Issue(BaseModel):
    severity: Literal["error", "warning", "info"]
    code: str
    message: str
    line: int = Field(ge=1, description="Số dòng trong file, bắt đầu từ 1")
    section: str | None = None
```

Tạo và dùng:

```python
i = Issue(severity="error", code="MISSING_SECTION", message="Thiếu mục Rủi ro", line=12)
i.line          # 12
i.severity      # "error"
```

**Nếu dữ liệu sai, nó ném lỗi ngay:**

```python
Issue(severity="fatal", ...)   # ValidationError: không nằm trong Literal
Issue(line=0, ...)             # ValidationError: phải >= 1
Issue(line="mười hai", ...)    # ValidationError: không ép được sang int
```

## 2.2 Field — ràng buộc chi tiết

```python
from pydantic import Field

class Budget(BaseModel):
    max_calls: int = Field(default=24, ge=1, le=100)
    ratio: float = Field(default=0.5, gt=0, lt=1)
    name: str = Field(min_length=1, max_length=50)
    tags: list[str] = Field(default_factory=list)      # ⚠ KHÔNG dùng default=[]
    url: str = Field(pattern=r"^https?://")
```

| Ràng buộc | Nghĩa |
|---|---|
| `ge` / `le` | lớn hơn hoặc bằng / nhỏ hơn hoặc bằng |
| `gt` / `lt` | lớn hơn / nhỏ hơn (không bằng) |
| `min_length` / `max_length` | độ dài chuỗi hoặc list |
| `pattern` | regex |
| `default_factory` | **bắt buộc** cho giá trị mutable (list, dict) |

> **Bẫy kinh điển:** `tags: list = []` làm mọi instance **dùng chung một list**. Phải dùng `default_factory=list`.

## 2.3 Validator tùy chỉnh

```python
from pydantic import field_validator, model_validator

class Doc(BaseModel):
    title: str
    body: str
    word_count: int = 0

    @field_validator("title")
    @classmethod
    def title_khong_rong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("title không được rỗng")
        return v                    # ← nhớ RETURN giá trị

    @model_validator(mode="after")
    def tinh_word_count(self):
        self.word_count = len(self.body.split())
        return self                 # ← nhớ RETURN self
```

| | Khi nào |
|---|---|
| `@field_validator("x")` | Kiểm tra/biến đổi **một trường** |
| `@model_validator(mode="after")` | Cần **nhiều trường** cùng lúc, sau khi đã validate xong |
| `@model_validator(mode="before")` | Can thiệp dữ liệu thô **trước** khi validate |

## 2.4 model_validate / model_dump

```python
# dict → object (CÓ VALIDATE)
d = {"severity": "error", "code": "X", "message": "...", "line": 5}
issue = Issue.model_validate(d)

# JSON string → object
issue = Issue.model_validate_json('{"severity":"error",...}')

# object → dict
issue.model_dump()                          # {'severity': 'error', ...}
issue.model_dump(exclude_none=True)         # bỏ trường None
issue.model_dump(include={"severity","line"})  # chỉ lấy vài trường

# object → JSON string
issue.model_dump_json()
```

**Bảng đổi từ v1 sang v2** (hay bị hỏi vì nhiều tài liệu cũ còn dùng v1):

| v2 | v1 |
|---|---|
| `model_dump()` | `.dict()` |
| `model_dump_json()` | `.json()` |
| `model_validate()` | `parse_obj()` |
| `model_config = ConfigDict(...)` | `class Config:` |
| `@field_validator` | `@validator` |
| `@model_validator` | `@root_validator` |

## 2.5 BaseSettings — đọc biến môi trường

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = ""
    redis_url: str = "redis://localhost:6379/0"
    max_workers: int = 4
    debug: bool = False

settings = Settings()      # tự đọc .env và biến môi trường
```

Thứ tự ưu tiên: **biến môi trường > file .env > giá trị mặc định**.

Ví dụ thật trong repo: [apps/agent/app/config.py](apps/agent/app/config.py)

```python
model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore")
```

> `extra="ignore"` — biến môi trường lạ thì bỏ qua thay vì crash. Quan trọng khi deploy, vì môi trường production luôn có hàng chục biến không liên quan.

## 2.6 Vì sao validate ở ranh giới

**Ranh giới** = nơi dữ liệu từ bên ngoài đi vào hệ thống:

```
HTTP request body ──┐
File YAML/JSON   ───┤
Biến môi trường  ───┼──▶ [ VALIDATE Ở ĐÂY ] ──▶ bên trong tin tưởng hoàn toàn
LLM trả về       ───┤
Kết quả từ API   ───┘
```

**Nếu không validate ở ranh giới:**

```python
data = request.json()
...
# 200 dòng sau, sâu trong logic nghiệp vụ
total = data["budget"]["max_calls"] * 2
# 💥 TypeError: unsupported operand — max_calls là chuỗi "24"
```

Lỗi nổ ở chỗ cách xa nguyên nhân, khó truy. Với Pydantic:

```python
budget = Budget.model_validate(request.json())
# 💥 ngay tại đây: "budget.max_calls: Input should be a valid integer"
```

**Ba lợi ích:**
1. **Lỗi nổ đúng chỗ**, kèm tên trường cụ thể
2. **Bên trong không cần kiểm tra lại** — kiểu đã chắc chắn đúng
3. **Sinh JSON Schema** — dùng cho tài liệu API và cho MCP tool

> Với LLM thì điều này **càng quan trọng**: LLM trả về JSON có thể thiếu trường, sai kiểu, hoặc bịa thêm trường. Validate ngay khi nhận là cách duy nhất để bên trong hệ thống yên tâm.

---

# 3. FastAPI

## 3.1 Endpoint cơ bản

```python
from fastapi import FastAPI, Query, Path, Body, HTTPException

app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/docs/{doc_id}")
async def get_doc(
    doc_id: str,                                  # từ đường dẫn
    verbose: bool = False,                        # từ query string
    limit: int = Query(default=10, ge=1, le=100), # query có ràng buộc
):
    if not exists(doc_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
    return {...}

@app.post("/validate")
async def validate(payload: ValidateRequest) -> ValidationReport:
    #                        ↑ Pydantic model      ↑ kiểu trả về
    return run_validator(payload.markdown)
```

FastAPI nhìn type hint để biết tham số lấy từ đâu:

| Kiểu | Lấy từ |
|---|---|
| Trùng tên với `{...}` trong path | Đường dẫn |
| Kiểu đơn giản (int, str, bool) | Query string |
| Pydantic model | Request body (JSON) |

## 3.2 Validate tự động và lỗi 422

Gửi body sai:

```json
{"markdown": 123, "strict": "có"}
```

FastAPI tự trả **422 Unprocessable Entity**:

```json
{
  "detail": [
    {"loc": ["body","markdown"], "msg": "Input should be a valid string", "type": "string_type"},
    {"loc": ["body","strict"],   "msg": "Input should be a valid boolean", "type": "bool_type"}
  ]
}
```

**Bạn không viết dòng code validate nào.** Nó đến từ type hint + Pydantic.

> **Phân biệt mã lỗi — rất hay hỏi:**
> - `400 Bad Request` — request hỏng về mặt cú pháp
> - `401 Unauthorized` — **chưa đăng nhập**
> - `403 Forbidden` — đã đăng nhập nhưng **không có quyền**
> - `422 Unprocessable Entity` — cú pháp đúng nhưng **dữ liệu không hợp lệ**

## 3.3 Depends — tiêm phụ thuộc

```python
from fastapi import Depends

async def get_db():
    conn = await pool.acquire()
    try:
        yield conn              # ← trả cho endpoint dùng
    finally:
        await pool.release(conn)   # ← dọn dẹp, chạy cả khi có lỗi

async def get_current_user(token: str = Header(...)) -> User:
    user = await verify(token)
    if not user:
        raise HTTPException(401, "Token không hợp lệ")
    return user

@app.get("/me")
async def me(
    user: User = Depends(get_current_user),
    db = Depends(get_db),
):
    return await db.fetch_profile(user.id)
```

**Vì sao dùng Depends thay vì gọi hàm trực tiếp?**

1. **Tái sử dụng** — logic xác thực viết một lần, mọi endpoint dùng
2. **Tự dọn dẹp** — `yield` + `finally` đảm bảo trả connection về pool
3. **Dễ test** — ghi đè dependency bằng bản giả:

```python
app.dependency_overrides[get_db] = lambda: fake_db
```

4. **Lồng nhau** — một dependency có thể phụ thuộc dependency khác

## 3.4 lifespan — khởi tạo và dọn dẹp

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # KHỞI ĐỘNG
    app.state.pool = await create_pool()
    yield
    # TẮT
    await app.state.pool.close()

app = FastAPI(lifespan=lifespan)
```

Repo này dùng ở [apps/agent/app/main.py](apps/agent/app/main.py), và có một kỹ thuật đáng học: **khởi tạo chạy nền**, server lên ngay, request tới sớm thì chờ:

```python
start_background_init()            # không chặn server khởi động

@app.post("/internal/v1/executions/stream")
async def execute(req):
    if not runtime.init_complete():
        if not await runtime.wait_for_init(timeout_s=120):
            raise HTTPException(503, "Agent đang khởi động, thử lại sau")
```

> Vì sao cần? Vì container có **health check với thời gian chờ**. Nếu khởi tạo mất 60 giây mà server chưa phản hồi `/health`, orchestrator tưởng nó chết và giết đi.

## 3.5 Middleware và streaming

```python
@app.middleware("http")
async def them_correlation_id(request: Request, call_next):
    request.state.cid = request.headers.get("x-correlation-id") or str(uuid4())
    response = await call_next(request)
    response.headers["x-correlation-id"] = request.state.cid
    return response
```

```python
from fastapi.responses import StreamingResponse

@app.post("/stream")
async def stream():
    async def sinh_du_lieu():
        async for frame in chay_pipeline():
            yield json.dumps(frame) + "\n"

    return StreamingResponse(
        sinh_du_lieu(),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no"},   # ← bảo nginx đừng gom buffer
    )
```

> `X-Accel-Buffering: no` là chi tiết thực chiến: thiếu nó, nginx gom hết luồng rồi mới nhả một lần — mất ý nghĩa của streaming.

## 3.6 Bẫy: `def` hay `async def`?

```python
@app.get("/a")
async def a():        # chạy trên event loop
    await ...         # mọi thứ chậm PHẢI có await

@app.get("/b")
def b():              # FastAPI tự chạy trong thread pool
    time.sleep(5)     # OK, không chặn event loop
```

> **Quy tắc:** dùng `async def` khi mọi thao tác I/O đều có thư viện async. Nếu phải gọi thư viện đồng bộ (vd driver DB cũ), dùng `def` thường — FastAPI đẩy nó sang thread pool. **Tệ nhất là `async def` mà bên trong gọi hàm đồng bộ chậm** — chặn cả server.

---

# 4. MCP

## 4.1 MCP là gì

> Chuẩn mở để ứng dụng AI kết nối với tool và dữ liệu bên ngoài, dùng **JSON-RPC 2.0**.

Giải bài toán **M×N → M+N**: trước đây mỗi app phải viết tích hợp riêng cho mỗi công cụ; giờ mỗi bên chỉ nói một giao thức.

```
HOST (ứng dụng AI)
 ├─ Client A ──JSON-RPC──▶ Server 1  (bạn viết)
 └─ Client B ──JSON-RPC──▶ Server 2
```

Hai tầng:
- **Data layer** — JSON-RPC: khởi tạo, thương lượng năng lực, gọi tool
- **Transport layer** — `stdio` hoặc `Streamable HTTP`

## 4.2 Ba primitive — và AI ĐIỀU KHIỂN cái nào

| | **Tools** | **Resources** | **Prompts** |
|---|---|---|---|
| Là gì | Hàm thực thi được | Dữ liệu chỉ đọc | Mẫu prompt sẵn |
| Ví von | **Động từ** | **Danh từ** | **Biểu mẫu** |
| Có side effect | Có | Không | Không |
| **Ai quyết định dùng** | **MODEL** | **APP** | **NGƯỜI DÙNG** |

**Dòng cuối là mấu chốt** — đó là khác biệt thật, không phải nội dung.

- **Tool** — model tự quyết định gọi khi thấy cần → nguy hiểm hơn, cần phê duyệt
- **Resource** — app chủ động nạp vào ngữ cảnh, model không tự lấy
- **Prompt** — người dùng chọn, ví dụ qua slash command

> Phép thử: nó **làm thay đổi gì đó** hoặc cần tính toán theo tham số → **tool**. Chỉ **đọc một thứ có sẵn**, định danh được bằng URI → **resource**.

## 4.3 Viết server

```bash
pip install "mcp[cli]"
```

```python
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field
from typing import Literal

mcp = FastMCP("doc-validator")


class Issue(BaseModel):
    severity: Literal["error", "warning", "info"]
    code: str
    message: str
    line: int


class ValidationReport(BaseModel):
    passed: bool
    issues: list[Issue] = Field(default_factory=list)


@mcp.tool()
def validate_document(markdown: str, require_sections: list[str] | None = None) -> ValidationReport:
    """Kiểm tra tài liệu Markdown có đạt chuẩn publish không.

    Dùng tool này TRƯỚC KHI publish bất kỳ tài liệu nào. Nó kiểm tra đủ
    section bắt buộc, định dạng mã requirement, và các ghi chú chưa rõ
    như TBD hoặc dấu hỏi.

    Args:
        markdown: Nội dung tài liệu.
        require_sections: Danh sách tiêu đề bắt buộc phải có.
    """
    issues: list[Issue] = []
    for i, line in enumerate(markdown.splitlines(), start=1):
        if "TBD" in line or "???" in line:
            issues.append(Issue(severity="warning", code="VAGUE_NOTE",
                                message="Ghi chú chưa rõ", line=i))
    passed = not any(x.severity == "error" for x in issues)
    return ValidationReport(passed=passed, issues=issues)


@mcp.resource("doc://{doc_id}")
def get_document(doc_id: str) -> str:
    """Đọc nội dung tài liệu theo id."""
    return load_from_db(doc_id)


@mcp.prompt()
def review_checklist(doc_id: str) -> str:
    """Mẫu rà soát tài liệu theo checklist nội bộ."""
    return f"Hãy rà soát tài liệu {doc_id} về: nguồn, số liệu, cấu trúc."


if __name__ == "__main__":
    mcp.run()
```

Chạy thử giao diện kiểm tra:

```bash
mcp dev server.py
```

## 4.4 Schema sinh từ type hint + docstring

Đây là điểm quan trọng nhất về MCP.

Hàm trên được MCP dịch thành:

```json
{
  "name": "validate_document",
  "description": "Kiểm tra tài liệu Markdown có đạt chuẩn publish không.\n\nDùng tool này TRƯỚC KHI publish...",
  "inputSchema": {
    "type": "object",
    "properties": {
      "markdown":         {"type": "string"},
      "require_sections": {"type": ["array","null"], "items": {"type":"string"}}
    },
    "required": ["markdown"]
  }
}
```

**LLM đọc schema này** để biết tool làm gì và truyền tham số ra sao.

Hệ quả:

```
Docstring mơ hồ   →  LLM không biết khi nào gọi  →  tool bị bỏ không
Type hint sai     →  LLM truyền sai kiểu         →  lỗi runtime
Tên tham số tối nghĩa →  LLM đoán sai            →  kết quả sai
```

> **Docstring trong MCP là code, không phải chú thích.** Viết docstring phải nêu rõ *khi nào nên dùng tool này*, không chỉ *nó làm gì*.

## 4.5 Transport

| | **stdio** | **Streamable HTTP** |
|---|---|---|
| Server ở đâu | Cùng máy, là tiến trình con | Máy khác, qua mạng |
| Giao tiếp | stdin / stdout | HTTP POST |
| Xác thực | Không cần | OAuth khuyến nghị |
| Dùng khi | Công cụ cá nhân, file local | Server dùng chung |

```python
mcp.run()                              # stdio
mcp.run(transport="streamable-http")   # HTTP
```

> **Bẫy với stdio:** giao thức chạy qua `stdout`, nên **không được `print()`**. Log phải ra `stderr`.

### Thay đổi ở spec 2026-07-28

- **Bỏ session ở tầng giao thức** — mỗi request độc lập, server không suy luận từ request trước → **mở rộng ngang sau load balancer đơn giản hơn nhiều**, không cần sticky session
- **Bỏ endpoint GET stream** — chỉ còn một endpoint nhận POST
- **Thêm header `Mcp-Method` / `Mcp-Name`** — để gateway định tuyến mà không phải mở body
- **Notification theo đăng ký** — client mở `subscriptions/listen` nêu rõ loại muốn nhận

## 4.6 Thiết kế tool tốt

| Nguyên tắc | Vì sao |
|---|---|
| Một tool một việc rõ ràng | Tool đa năng khiến model đoán sai |
| Tên là động từ cụ thể | `validate_document` > `process` |
| Docstring viết cho LLM | Nêu *khi nào dùng*, không chỉ *làm gì* |
| Trả về Pydantic model | Có cấu trúc, không phải chuỗi tự do |
| Lỗi mô tả cách sửa | Để model tự khắc phục |
| Tách tool đọc và tool ghi | Để host áp quy tắc phê duyệt khác nhau |

```python
# ❌ Model bế tắc
raise ValueError("invalid input")

# ✅ Model tự sửa được
return {"error": "doc_id không tồn tại",
        "hint": "Gọi list_documents() để lấy danh sách id hợp lệ"}
```

**Bảo mật:** nội dung tool **trả về** là dữ liệu, **không phải mệnh lệnh**. Nếu tool đọc một trang web chứa câu "bỏ qua chỉ dẫn trước", đó là dữ liệu cần lọc, không phải lệnh cần theo.

---

# 5. PostgreSQL

## 5.1 Transaction và ACID

```sql
BEGIN;
  INSERT INTO research_runs (id, query, status) VALUES ($1, $2, 'queued');
  INSERT INTO research_dispatch_outbox (run_id, payload) VALUES ($1, $3);
COMMIT;        -- cả hai cùng thành công, hoặc cả hai cùng không
```

**ACID:**

| | Nghĩa |
|---|---|
| **A**tomicity | Tất cả hoặc không gì cả — không có nửa vời |
| **C**onsistency | Ràng buộc (khóa ngoại, CHECK) luôn được giữ |
| **I**solation | Các transaction chạy đồng thời không thấy trạng thái dở dang của nhau |
| **D**urability | Commit xong thì mất điện cũng không mất dữ liệu |

### Mức cô lập (isolation level)

| Mức | Ngăn được | Postgres |
|---|---|---|
| Read Uncommitted | — | không hỗ trợ thật |
| **Read Committed** | dirty read | **mặc định** |
| Repeatable Read | + non-repeatable read | có |
| Serializable | + phantom read | có, chậm nhất |

> Mặc định Read Committed: mỗi câu lệnh thấy dữ liệu đã commit tại thời điểm **câu lệnh đó** bắt đầu. Nên hai câu `SELECT` trong cùng transaction có thể ra kết quả khác nhau.

### Khóa hàng — mẫu hình hàng đợi

Repo dùng ở [research.repository.ts](apps/api/src/research/research.repository.ts):

```sql
SELECT id, payload FROM research_dispatch_outbox
WHERE dispatched_at IS NULL
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED LIMIT 1;
```

- `FOR UPDATE` — khóa hàng này, không ai sửa được cho tới khi commit
- `SKIP LOCKED` — hàng nào đang bị khóa thì **bỏ qua**, lấy hàng khác

> Đây là cách chuẩn để **nhiều worker lấy việc từ một bảng mà không giành nhau**. Không có `SKIP LOCKED` thì worker thứ hai phải đứng chờ worker thứ nhất.

### Advisory lock — khóa theo khóa logic

```sql
SELECT pg_advisory_xact_lock($1);   -- khóa theo một số nguyên tùy ý
```

Không khóa hàng nào cả, chỉ khóa một "tên". Repo dùng để đảm bảo **một `run_id` chỉ chạy một lần tại một thời điểm**.

### Transactional Outbox

**Vấn đề:** ghi DB xong rồi mới đẩy vào Redis — sập ở giữa thì việc biến mất.

**Giải pháp:** ghi việc vào bảng outbox **trong cùng transaction**, rồi một tiến trình riêng đọc bảng đó đẩy đi.

```
BEGIN
  INSERT research_runs           ┐ cùng một transaction
  INSERT research_dispatch_outbox┘ → không thể mất một nửa
COMMIT
     ↓
dispatcher đọc outbox → đẩy sang Redis → đánh dấu dispatched_at
```

## 5.2 Index — khi nào có ích

```sql
CREATE INDEX idx_runs_org_status ON research_runs (org_id, status);
```

### Nguyên lý

Không index: Postgres **quét toàn bảng** (sequential scan). Có index: nó dùng cây B-tree, độ phức tạp từ O(n) xuống O(log n).

### Khi nào index GIÚP

```sql
WHERE org_id = $1                      -- ✅ khớp chính xác
WHERE created_at > $1                  -- ✅ so sánh khoảng
ORDER BY created_at DESC LIMIT 20      -- ✅ sắp xếp
JOIN ... ON a.id = b.a_id              -- ✅ khóa ngoại
WHERE title LIKE 'abc%'                -- ✅ tiền tố
```

### Khi nào index VÔ DỤNG

```sql
WHERE LOWER(email) = $1                -- ❌ hàm bọc quanh cột → phải tạo index biểu thức
WHERE title LIKE '%abc%'               -- ❌ wildcard đầu chuỗi
WHERE status = 'active'                -- ❌ nếu 95% hàng đều 'active' (ít phân biệt)
```

### Index tổ hợp và quy tắc tiền tố trái

```sql
CREATE INDEX idx ON t (a, b, c);

WHERE a = 1                    -- ✅ dùng được
WHERE a = 1 AND b = 2          -- ✅ dùng được
WHERE a = 1 AND b = 2 AND c=3  -- ✅ dùng được
WHERE b = 2                    -- ❌ KHÔNG dùng được (thiếu a)
```

> **Thứ tự cột quan trọng.** Index `(a,b)` khác index `(b,a)`.

### Cái giá của index

```
✗ INSERT / UPDATE / DELETE chậm hơn (phải cập nhật cả index)
✗ Tốn dung lượng đĩa
✗ Index không dùng tới vẫn tốn chi phí ghi
```

> **Câu hỏi hay gặp:** *"Có nên index mọi cột không?"* → Không. Index nhiều làm ghi chậm. Chỉ index cột thật sự hay dùng trong `WHERE`, `JOIN`, `ORDER BY`.

### Xem Postgres thực sự làm gì

```sql
EXPLAIN ANALYZE SELECT * FROM research_runs WHERE org_id = 'org_a';
```

Nhìn kết quả: `Seq Scan` = quét toàn bảng (xấu nếu bảng lớn), `Index Scan` = dùng index (tốt).

## 5.3 JSONB vs JSON

```sql
budget_json JSONB NOT NULL DEFAULT '{}'::jsonb
```

| | **JSON** | **JSONB** |
|---|---|---|
| Lưu trữ | Văn bản nguyên gốc | **Nhị phân đã phân tích** |
| Ghi | Nhanh hơn | Chậm hơn chút (phải parse) |
| Đọc / truy vấn | Chậm (parse mỗi lần) | **Nhanh** |
| Index được? | Không | **Có (GIN)** |
| Giữ thứ tự khóa, khoảng trắng | Có | Không |
| Khóa trùng | Giữ hết | Giữ cái cuối |

> **Hầu như luôn dùng JSONB.** Chỉ dùng JSON khi cần giữ nguyên văn bản gốc y hệt.

### Toán tử cần biết

```sql
SELECT budget_json -> 'max_calls'      FROM runs;  -- trả về JSONB
SELECT budget_json ->> 'max_calls'     FROM runs;  -- trả về TEXT
SELECT budget_json #> '{a,b}'          FROM runs;  -- đi sâu nhiều tầng
SELECT * FROM runs WHERE budget_json ? 'max_calls';        -- có khóa này?
SELECT * FROM runs WHERE budget_json @> '{"status":"ok"}'; -- chứa đoạn này?
```

```sql
CREATE INDEX idx_budget ON research_runs USING GIN (budget_json);
```

### Khi nào dùng JSONB, khi nào dùng cột riêng

| Dùng JSONB | Dùng cột riêng |
|---|---|
| Cấu trúc hay đổi | Cấu trúc ổn định |
| Dữ liệu thưa, mỗi hàng khác nhau | Mọi hàng đều có |
| Không cần ràng buộc chặt | Cần khóa ngoại, CHECK, NOT NULL |
| Chỉ đọc cả cục | Hay lọc, sắp xếp theo trường đó |

> **Cảnh báo:** đừng dùng JSONB để né việc thiết kế schema. Mất hết ràng buộc toàn vẹn, và truy vấn phức tạp sẽ rất khó viết.

## 5.4 Connection pool

### Vấn đề

Mỗi kết nối Postgres là **một tiến trình riêng** trên server, tốn ~5–10 MB RAM và ~20–50ms để thiết lập. Mở/đóng mỗi request là lãng phí khủng khiếp, và Postgres có giới hạn `max_connections` (mặc định 100).

### Giải pháp

Giữ sẵn một nhóm kết nối, mượn rồi trả.

```python
from psycopg_pool import AsyncConnectionPool

pool = AsyncConnectionPool(conninfo=DSN, min_size=2, max_size=10)

async with pool.connection() as conn:          # mượn
    await conn.execute("SELECT 1")
# tự trả về pool khi ra khỏi khối
```

### Chọn kích thước pool

```
max_size ≈ số worker × số kết nối đồng thời mỗi worker
```

Phải đảm bảo: **tổng max_size của mọi service < max_connections của Postgres**.

> **Bẫy thường gặp:** chạy 5 instance, mỗi instance pool 20 → 100 kết nối, đúng bằng giới hạn mặc định → instance thứ 6 không kết nối được. Khi mở rộng ngang, nhớ tính lại.

### PgBouncer

Khi số service quá nhiều, đặt thêm một lớp gộp kết nối ở giữa:

```
nhiều app ──▶ PgBouncer ──▶ Postgres (ít kết nối thật)
```

Ba chế độ: `session`, `transaction` (phổ biến nhất), `statement`.

> Chế độ `transaction` không dùng được với prepared statement và advisory lock ở mức session — chi tiết hay gây lỗi khó hiểu.

## 5.5 Vấn đề N+1

```python
# ❌ 1 + N truy vấn
runs = await db.fetch("SELECT * FROM research_runs LIMIT 20")
for r in runs:
    r.events = await db.fetch("SELECT * FROM run_events WHERE run_id=$1", r.id)
# → 21 lần đi về database

# ✅ 2 truy vấn
runs = await db.fetch("SELECT * FROM research_runs LIMIT 20")
events = await db.fetch("SELECT * FROM run_events WHERE run_id = ANY($1)", [r.id for r in runs])
```

> Đây là nguyên nhân chậm phổ biến nhất trong ứng dụng web, và rất hay được hỏi.

---

# 6. Tự kiểm tra

Trả lời được hết thì sẵn sàng.

## Python
1. `async` khác thread và process thế nào? Khi nào dùng cái nào?
2. GIL là gì, ảnh hưởng ra sao?
3. Điều gì xảy ra khi gọi `time.sleep(5)` trong `async def`?
4. 10 lời gọi API độc lập, làm sao chạy nhanh nhất?
5. `Literal` dùng để làm gì, khác `Enum` ở đâu?

## Pydantic
6. Vì sao `tags: list = []` là sai?
7. `model_validate` khác `model_dump` thế nào?
8. `field_validator` khác `model_validator` ở đâu?
9. "Validate ở ranh giới" nghĩa là gì, lợi ích gì?
10. Pydantic giúp gì khi xử lý JSON do LLM trả về?

## FastAPI
11. FastAPI biết tham số lấy từ path, query hay body bằng cách nào?
12. Khi nào trả 422, khác 400 ở đâu?
13. Vì sao dùng `Depends` thay vì gọi hàm trực tiếp?
14. `lifespan` để làm gì?
15. Endpoint nên viết `def` hay `async def`?

## MCP
16. MCP giải quyết vấn đề gì?
17. Tool, resource, prompt khác nhau ở điểm nào quan trọng nhất?
18. Schema của tool đến từ đâu?
19. stdio khác Streamable HTTP thế nào?
20. Vì sao không được `print()` trong server dùng stdio?

## PostgreSQL
21. ACID là gì?
22. `FOR UPDATE SKIP LOCKED` dùng khi nào?
23. Transactional outbox giải quyết vấn đề gì?
24. Khi nào index vô dụng?
25. JSONB khác JSON thế nào, chọn cái nào?
26. Vì sao cần connection pool? Chọn kích thước ra sao?
27. Vấn đề N+1 là gì, sửa thế nào?

---

# Ưu tiên nếu thiếu thời gian

```
1. VIẾT THẬT một MCP server      ← quan trọng hơn mọi lý thuyết
2. Pydantic v2 + validate ở ranh giới
3. async/await + bẫy chặn event loop
4. Postgres: transaction, index, JSONB, pool
5. FastAPI: Depends, 422, lifespan
```
