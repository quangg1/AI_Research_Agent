# Kiln — Nghiên cứu ra quyết định có dẫn chứng cho các hệ thống LLM

[![CI](https://github.com/quangg1/AI_Research_Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/quangg1/AI_Research_Agent/actions/workflows/ci.yml)
&nbsp;![Python](https://img.shields.io/badge/agent-Python%203.12%20%C2%B7%20LangGraph-blue)
&nbsp;![NestJS](https://img.shields.io/badge/api-NestJS%20%C2%B7%20BullMQ-e0234e)
&nbsp;![React](https://img.shields.io/badge/web-React%20%C2%B7%20Vite%20%C2%B7%20TS-61dafb)
&nbsp;![Tests](https://img.shields.io/badge/tests-549%20passing-brightgreen)

> Bản tiếng Việt của [README.md](README.md).

**Kiln** biến một câu hỏi khó về hệ thống LLM — "chọn vLLM hay TensorRT-LLM cho tải này?", "ở đây RAG có thực sự cần vector DB không?" — thành một **bản ghi nhớ quyết định có trích dẫn**: các luận điểm, trích dẫn nguyên văn, các mâu thuẫn tìm thấy, và một điểm tin cậy rõ ràng. Nếu không đủ bằng chứng, nó trả lời thẳng **"không đủ dữ liệu"** thay vì đoán bừa một cách tự tin.

Đây không phải một lớp bọc quanh chatbot. Nó là một **máy trạng thái LangGraph có hạn mức chi tiêu**: một bộ phản biện (critic) chặn dựa trên độ phủ đo được — chứ không dựa vào lời tự đánh giá "có vẻ xong rồi" của mô hình; một quy trình kiểm tra tính toàn vẹn của trích dẫn, đối chiếu từng con số với chính nguồn được cho là đã đo ra nó; và các chốt phê duyệt của con người trước khi bất cứ thứ gì được công bố. Phần kỹ thuật thú vị nằm gần như trọn vẹn ở việc bắt một quy trình LLM vốn không xác định phải hành xử như một hệ thống có bảo đảm — chi phí có trần, không lặp vô hạn, không bịa trích dẫn, không nói nhảm một cách tự tin.

---

## Xem nó chạy thật

Một lần chạy thật của quy trình này (`docker compose up`, một lời gọi API, không chỉnh tay) với câu hỏi *"So sánh vLLM, TensorRT-LLM và SGLang cho inference serving ở production: throughput, độ trễ, hiệu quả KV-cache, và mức độ đầy đủ tính năng"*:

> **Phát hiện chính**
> 1. TensorRT-LLM đạt mức tăng tốc tới 5 lần về Time-to-First-Token (TTFT) nhờ tái sử dụng sớm KV-cache của system prompt, mức tăng tốc lên tới 14–28 lần khi độ trùng lặp tiền tố cao và nhiều request đồng thời **[2 primary]**.
> 2. Khả năng kiểm soát chi tiết việc cấp phát bộ nhớ KV-cache trong TensorRT-LLM cho phép tinh chỉnh kích thước block từ 64 token xuống còn 2 token, giảm phân mảnh bộ nhớ và tăng sức chứa batch động **[2 primary]**.
>
> | Chỉ số | Giá trị | Điều kiện | Nguồn |
> |---|---|---|---|
> | Tăng tốc TTFT (tái dùng sớm) | 5x | System prompt dùng chung giữa các request đồng thời | [2 primary] |
> | Băng thông NVLink (H100/H200) | 900 GB/s | Liên kết 8× GPU | [7 primary] |
>
> — Độ tin cậy 93/100 (deep) · 11 nguồn · mọi `[n]` đều trỏ tới một tài liệu tham chiếu có thật, đã được tải về

Mọi `[n]` đều là trích dẫn thật mà quy trình đã truy xuất và kiểm tra lại — không phải một ảo giác trông có vẻ hợp lý. Chính cái bảo đảm đó mới là phần khó; xem bên dưới.

---

## Vì sao việc này khó (phần kỹ thuật thực sự)

Ai cũng có thể prompt một LLM viết báo cáo kèm trích dẫn kiểu `[1]`. Nhưng để các trích dẫn đó *đúng sự thật*, để vòng lặp *biết dừng*, và để bản ghi nhớ *thừa nhận những gì nó không biết* — đó là bài toán hoàn toàn khác. Vài ví dụ về những gì được cưỡng chế bằng code, chứ không phải chỉ nhờ cậy vào prompt:

- **Trích dẫn được kiểm chứng, không được tin tưởng mặc định.** `domain/quantitative_verify.py` đối chiếu mọi con số trong bản ghi nhớ với văn bản thật của nguồn mà nó được gán cho — một con số không tìm thấy đoạn tương ứng trong nguồn được trích sẽ bị gắn cờ và hiển thị cho người đọc (`"Unverified attribution: ... cited to [n], but the cited source text does not contain the figure"`), thay vì âm thầm cho qua.

- **Một regex chất lượng viết cứng suýt phá hỏng mọi truy vấn không liên quan.** Một phép kiểm tra phạm vi vốn dành cho câu hỏi kiểu "so sánh VRAM của LoRA/QLoRA" lại khớp với cụm từ trần trụi *"memory footprint"* — khiến một truy vấn về bố cục bộ nhớ của vector index bị âm thầm ép phải trích dẫn hai bài báo fine-tuning mà nó chẳng có lý do gì để tham chiếu, làm nhiễm bẩn một phần ba bản ghi nhớ bằng nội dung lạc đề trước cả khi cổng kiểm duyệt kịp cho phép công bố. Đã truy ra nguyên nhân gốc và sửa bằng cách thu hẹp điều kiện kích hoạt theo đúng chủ đề thật, chứ không theo từ khóa; một regression test ghim chặt bản sửa này.

- **Vòng lặp nghiên cứu có trí nhớ, nên không thể quẫy đạp mãi.** Các phiên bản đầu cứ phát đi *đúng cùng một* truy vấn bổ sung sau khi nó đã thất bại trong việc cải thiện độ phủ — đốt ngân sách và thời gian để đuổi theo một ngõ cụt. Giờ đây critic theo dõi những khoảng trống cụ thể nào đã thử mà không cải thiện được gì, và loại chúng ra khỏi vòng kế tiếp thay vì lặp lại (`graph/nodes/critic.py`, `_unproductive_gap_ids`).

- **Hai lỗi độc lập kiểu "cổng kiểm duyệt tự chẩn đoán chính mình".** Một bộ phát hiện trì trệ đã đếm trùng lịch sử chất lượng của chính nó (`after_critic` nối thêm đúng cái snapshot mà `critic_node` đã ghi, làm 2 vòng lặp thật trông như 3 vòng trì trệ); tách biệt với đó, một lượt quét lại tính toàn vẹn trích dẫn đã chạy trên chính mục `## Limitations` của bản ghi nhớ, phát hiện lại các cảnh báo nó đã công bố trước đó như thể là các luận điểm "chưa kiểm chứng" mới, rồi dồn tích chúng qua các lần tái tạo báo cáo. Cả hai được sửa bằng cách cho các lượt kiểm toán một góc nhìn bất biến (idempotent) về chính đầu ra trước đó của chúng.

- **Độ dài thích ứng, không độn chữ.** Độ dài bản ghi nhớ co giãn theo chất lượng bằng chứng thu được (`report/adaptive_depth.py`: `evidence_items × 80 words × coverage_multiplier`, giới hạn 800–7000 từ) thay vì chạy theo một chỉ tiêu cố định — bằng chứng mỏng thì nhận một bản ghi nhớ ngắn và trung thực, thay vì để LLM độn chữ cho đủ số từ.

- **Ngân sách được chia và giữ chỗ, không chỉ áp trần.** Truy xuất và làm giàu toàn văn là hai quỹ riêng (`RETRIEVAL_POOL` / `ENRICH_POOL`), trong đó phần chi của vòng lặp đầu tiên được giữ chỗ tường minh để các vòng bổ sung về sau không bị bỏ đói (`graph/nodes/planner.py::_reserve_calls`) — một bộ đếm ngân sách đơn lẻ ngây thơ đã để vòng 1 tiêu sạch trước cả khi vòng lặp critic kịp có lượt thực sự.

Không có gì ở trên là prompt engineering. Đó là trạng thái được theo dõi xuyên suốt một LangGraph checkpoint, các cổng kiểm duyệt Python tất định trong `domain/`, và khoảng 30 regression test ghim chính xác chế độ hỏng hóc mà mỗi bản sửa nhắm tới — bởi vì chế độ hỏng hóc đó đã được *tái hiện* trên dữ liệu chạy thật trước khi được coi là đã sửa xong.

---

## Kiến trúc

### Cấu trúc hệ thống

```mermaid
flowchart LR
  subgraph Client
    Web["Web<br/>React + Vite :5173"]
  end
  subgraph ControlPlane
    API["API<br/>NestJS + BullMQ :3000"]
    Redis[(Redis<br/>job queue)]
  end
  subgraph ResearchPlane
    Agent["Agent<br/>FastAPI + LangGraph :8000"]
    PG[(Postgres 16<br/>runs · evidence · checkpoints)]
    QD[(Qdrant<br/>corpus vectors)]
  end
  Web -->|REST / SSE| API
  API --> Redis
  API -->|enqueue + shared key| Agent
  Agent --> PG
  Agent --> QD
  API --> PG
```

| Tầng | Công nghệ | Vai trò |
|-------|------|------|
| **Web** | React, Vite, TypeScript | Giao diện nghiên cứu, workspace, corpus, kịch bản |
| **API** | NestJS, BullMQ, SSE | Xác thực, phân tách theo tổ chức, hàng đợi công việc, luồng tiến độ, vòng đời một lần chạy |
| **Agent** | Python 3.12, FastAPI, LangGraph | Đồ thị nghiên cứu có hạn mức + bộ soạn ghi nhớ + các cổng chất lượng |
| **Postgres** | 16 | Các lần chạy, sự kiện, checkpoint của LangGraph, bằng chứng, cache tri thức |
| **Redis** | 7 | Hàng đợi công việc (BullMQ) |
| **Qdrant** | 1.13 | Embedding của corpus, phân tách theo tổ chức |

Bố cục repo: `apps/agent` (bộ máy nghiên cứu) · `apps/api` (tầng điều khiển) · `apps/web` (giao diện) · `packages/contracts` (kiểu dữ liệu dùng chung) · `infra/` (migration SQL) · `docs/`

### Quy trình nghiên cứu

```mermaid
flowchart TD
  Q[Research question] --> Brief[Briefing]
  Brief -->|OOD / cancel| Memo
  Brief --> Plan[Planner]
  Plan --> PG[Plan gate · HITL]
  PG --> Retrieve
  subgraph Retrieve["Multi-source retrieval"]
    Search[Web search]
    Scholar[Papers / Scholar]
    Docs[Corpus / docs]
  end
  Retrieve --> Collect[Collector + extract]
  Collect --> Critic[Critic · coverage · depth]
  Critic -->|targeted follow-ups + budget left| Enrich[Enrich / re-retrieve]
  Enrich --> Critic
  Critic -->|sufficient or budget exhausted| HITL[HITL review]
  HITL --> Report[Report writer]
  Report --> MQ[Memo gate · integrity + quality]
  MQ --> Memo[Cited decision memo]
```

Việc truy xuất diễn ra trên **ba nguồn** (web, bài báo khoa học, corpus của tổ chức). Chính critic — chứ không phải lời tự đánh giá của mô hình — nắm quyền quyết định về độ phủ: các khe `must_answer`, việc phát hiện mâu thuẫn, và các cổng kiểm tra độ phủ thực thể được nêu tên đều nằm trong Python thuần (`domain/coverage.py`, `domain/coverage_gate.py`) nên có thể unit-test mà không cần gọi LLM thật. Brief, plan và memo là các checkpoint `interrupt()` của LangGraph dành cho phê duyệt của con người; các lần chạy eval/showcase tự động xác nhận chúng.

---

## Mức độ chặt chẽ về kiểm thử và chất lượng

| | |
|---|---|
| **549 test** | 508 pytest (logic nghiệp vụ của agent, định tuyến đồ thị, các cổng toàn vẹn) · 23 Jest (repository/service của API) · 18 Vitest (web) |
| **CI chạy mỗi lần push** | pytest kèm một bài eval định tuyến, build/test/typecheck cho NestJS, build/test/typecheck cho Vite — xem [`ci.yml`](.github/workflows/ci.yml) |
| **Bộ regression theo golden set** | `apps/agent/app/eval/regression_check.py` đưa các truy vấn thật qua đồ thị thật và chấm điểm cấu trúc, độ phủ, chất lượng trích dẫn so với một bộ test cố định — không mock, nên một thay đổi âm thầm làm giảm chất lượng ghi nhớ sẽ khiến phép kiểm tra thất bại |
| **Kỷ luật truy nguyên nhân gốc** | Gần như mọi bản sửa nêu trên đều đi kèm một test tái hiện lỗi *ban đầu* trên đúng dữ liệu đã phơi bày nó, chứ không chỉ kiểm tra hành vi sau khi vá — xem `tests/test_report_integrity.py`, `tests/test_coverage.py`, `tests/test_research_contract.py` |

```bash
cd apps/agent && pytest -q          # 508 test, ~15 giây, không cần gọi LLM thật
cd apps/api && npm test             # 23 test
cd apps/web && npm test             # 18 test
```

---

## Các cổng chất lượng của bản ghi nhớ

Trước khi một bản ghi nhớ được coi là đủ điều kiện công bố, nhiều lớp kiểm tra chạy trong `apps/agent/app/domain/`:

| Cổng | Mục đích |
|------|---------|
| **ResearchContract** | Biên dịch truy vấn + brief thành phạm vi cưỡng chế được: `must_cover`, các miền bị loại trừ, chính sách về độ tin cậy nguồn (ưu tiên bài báo gốc / repo chính thức hơn blog) |
| **Nguồn bắt buộc** | Giới hạn theo chủ đề: ví dụ câu hỏi về VRAM của LoRA/QLoRA buộc phải trích dẫn đúng bài báo của Hu/Dettmers, nếu không lần chạy bị chặn cứng — và điều kiện kích hoạt bám theo chủ đề thật, không theo khớp từ khóa |
| **Xuất xứ của con số** | Mọi con số mang tính quyết định đều được đối chiếu với văn bản thật của nguồn được trích; con số chưa kiểm chứng được nêu rõ, không được ngầm tin |
| **Mức độ tập trung nguồn** | Gắn cờ khi một nguồn cấp thấp, không được nguồn khác xác nhận, lại đang gánh các luận điểm trung tâm của bản ghi nhớ |
| **Độ phủ và cấu trúc** | Các khe bắt buộc phải trả lời, giới hạn việc xếp chồng trích dẫn, gắn nhãn cho ví dụ tổng hợp, dọn trích dẫn mồ côi (một `[6]` không có tài liệu tham chiếu tương ứng sẽ bị gỡ, chứ không để người đọc tự đi tìm) |
| **Cổng chủ thể được nêu tên** | Một framework mà câu hỏi nêu đích danh nhưng bằng chứng lại không hề đề cập sẽ được công bố trong mục Limitations, chứ không bị âm thầm bỏ qua |

Đây là các cổng **được lập trình** — Python tất định, chạy bất kể mô hình có muốn tuân theo prompt hay không — chứ không phải những kỳ vọng chỉ nằm trong prompt.

---

## Giới hạn (đọc trước khi dùng cho production)

- **Toàn bộ stack cần Docker** (Compose). Có một CLI chỉ chạy agent cho các thử nghiệm nhẹ, nhưng đó không phải trải nghiệm sản phẩm.
- **Bắt buộc có khóa LLM và khóa tìm kiếm** — thiếu khóa nhà cung cấp (và tốt nhất là cả `TAVILY_API_KEY`), các lần chạy sẽ suy giảm hoặc chỉ dừng ở mức demo sơ sài.
- **Lưu ý về bằng chứng đo được** — bản ghi nhớ trích dẫn và kiểm duyệt trên chính bằng chứng nó thu được; nó không thay thế cho benchmark của riêng bạn. Các ước lượng ghép từ nhiều nguồn đều được gắn nhãn; hãy thận trọng với những con số chưa kiểm chứng đúng như bản ghi nhớ đã tự cảnh báo.
- **Trọng tâm lĩnh vực** — mạnh nhất ở mảng hệ thống LLM (serving, RAG, agent, eval). Chủ đề ngoài phạm vi sẽ được định tuyến trả lời ngắn, chứ không bị "ép nghiên cứu".
- **Chưa công bố LICENSE** — các API bên thứ ba (Clerk, Stripe, Tavily, các nhà cung cấp LLM) vẫn theo điều khoản riêng của họ.

---

## Bắt đầu nhanh

**Yêu cầu:** Docker Desktop (Engine + Compose v2).

### Một dòng lệnh (clone nông có quản lý)

macOS / Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/quangg1/AI_Research_Agent/main/scripts/quickstart.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/quangg1/AI_Research_Agent/main/scripts/quickstart.ps1 | iex
```

Đường dẫn cài đặt mặc định là `~/.kiln/AI_Research_Agent` (đặt `KILN_HOME` để đổi). Nhánh mặc định là **`main`** (đặt `KILN_REF` để ghim nhánh/tag khác).

| Dịch vụ | URL |
|---------|-----|
| **Web UI** | http://localhost:5173 |
| API health | http://localhost:3000/health |
| Agent health | http://localhost:8000/health |

Lần chạy đầu sẽ build image (mất vài phút). Nếu [publish-ghcr](.github/workflows/publish-ghcr.yml) đã publish package, quickstart sẽ ưu tiên pull `ghcr.io/quangg1/kiln-*`.

### Khóa API để nghiên cứu thật

Sửa `.env` trong thư mục cài đặt (`GOOGLE_API_KEY` / `OPENAI_API_KEY` / `XAI_API_KEY`, tốt nhất là có cả `TAVILY_API_KEY`), rồi tạo lại agent và API:

```bash
cd ~/.kiln/AI_Research_Agent
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --force-recreate agent api
```

Mở http://localhost:5173 → đặt một câu hỏi nghiên cứu → xác nhận các cổng brief/plan → chờ bản ghi nhớ có trích dẫn.

### Clone đầy đủ về máy

```bash
git clone https://github.com/quangg1/AI_Research_Agent.git
cd AI_Research_Agent
cp .env.example .env   # đặt khóa LLM + khóa tìm kiếm
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

Các lệnh Make: `make up` · `make down` · `make logs` · `make test` · `make eval`.

Chạy thử nhanh chỉ với agent (không cần cả stack):

```bash
cd apps/agent && pip install -e ".[dev]" && pytest -q
python -m app.cli "Does RAG always require a vector database?"
```

---

## Cấu hình (rút gọn)

Danh sách đầy đủ: **[`.env.example`](.env.example)**. Quickstart sao chép file này kèm các giá trị mặc định an toàn cho môi trường cục bộ (`AUTH_MODE=dev`).

| Biến | Mục đích |
|----------|---------|
| `AUTH_MODE` / `VITE_AUTH_MODE` | `dev` / `clerk` / `disabled` |
| `GOOGLE_API_KEY` / `OPENAI_API_KEY` / `XAI_API_KEY` | Nhà cung cấp LLM |
| `TAVILY_API_KEY` | Tìm kiếm web (khuyến nghị) |
| `S2_API_KEY` | Nới giới hạn tần suất của Semantic Scholar |
| `DATABASE_URL` / `REDIS_URL` / `QDRANT_URL` | Hạ tầng (Compose ghi đè host khi chạy trong container) |
| `CLERK_*` / `STRIPE_*` | Xác thực / thanh toán cho production |

Không commit file `.env` đã điền khóa.

**Cổng:** Web `5173` · API `3000` · Agent `8000` · Postgres `5432` · Redis `6379` · Qdrant `6333` (lớp phủ dev mở cổng API/agent để health check từ máy host).

**Image dựng sẵn (tùy chọn):** [`docker-compose.ghcr.yml`](docker-compose.ghcr.yml) → `ghcr.io/quangg1/kiln-{agent,api,web}`.

---

## Tài liệu thêm

- [docs/agent-research-system.md](docs/agent-research-system.md) — cấu trúc quy trình đầy đủ, các quỹ ngân sách, các tham số điều khiển bộ soạn thảo
- [docs/ops.md](docs/ops.md) — vận hành
- [docs/deploy-render.md](docs/deploy-render.md) · [docs/deploy-oracle.md](docs/deploy-oracle.md) — triển khai
- [docs/regression-testing.md](docs/regression-testing.md) — bộ regression về chất lượng

---

## Nguyên tắc thiết kế

1. **Quy trình có hạn mức** — tách riêng quỹ truy xuất và quỹ làm giàu; critic tôn trọng số vòng lặp còn lại và dừng khi thật sự trì trệ, chứ không phải vì đếm token cạn giữa chừng.
2. **Luật nằm ngoài đồ thị** — logic nghiệp vụ ở `domain/`; các node chỉ điều phối. Mọi cổng đều là một hàm thuần có thể unit-test mà không cần FastAPI hay LLM thật.
3. **Critic có quyền quyết định** — các khe độ phủ và phép kiểm tra trích dẫn ghi đè lên lời tự nhận "có vẻ đủ rồi" của mô hình.
4. **Truy xuất ba nguồn** — web, bài báo khoa học, corpus của tổ chức, gom về một collector.
5. **Các chốt của con người** — checkpoint ở brief, plan và memo trước khi bất cứ thứ gì được công bố.
6. **Tri thức phân tách theo tổ chức** — corpus và câu trả lời đã cache được cô lập theo tenant ngay từ thiết kế, không phải theo quy ước.

---

## Giới thiệu

Được xây dựng và gỡ lỗi liên tục bởi một người — mục "Vì sao việc này khó" ở trên ghi lại những lỗi có thật, tìm ra bằng cách sinh các bản ghi nhớ, đọc chúng một cách phê phán, rồi lần ngược thất bại về tận nguyên nhân gốc trong quy trình, chứ không phải một danh sách tính năng viết sẵn từ trước. GitHub: [@quangg1](https://github.com/quangg1).

## Giấy phép

Chưa công bố file `LICENSE`. Các API bên thứ ba yêu cầu khóa tài khoản và điều khoản riêng của chúng.
