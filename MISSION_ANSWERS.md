# Day 14 Lab — Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns tìm thấy trong `01-localhost-vs-production/develop/app.py`

1. **Hardcode secrets trực tiếp trong source code (`develop/app.py` dòng 17–18):**
   - `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"` và `DATABASE_URL = "postgresql://admin:password123@localhost:5432/mydb"`.
   - Khi push lên Git, toàn bộ API key và mật khẩu DB bị lộ trong lịch sử commit.
   - *Cách `production` đã sửa:* Đọc toàn bộ từ biến môi trường qua `os.getenv(...)` trong `production/config.py` (dòng 17–35) và gọi `validate()` để fail-fast nếu thiếu `AGENT_API_KEY` ở môi trường `production` (dòng 37–46).
2. **In secret ra log bằng `print()` (`develop/app.py` dòng 33–38):**
   - Dùng `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")` (dòng 34) làm lộ API key vào stdout/log aggregator; log dạng text tự do khó lọc/truy vấn.
   - *Cách `production` đã sửa:* Dùng `logging` với định dạng JSON có cấu trúc (`production/app.py` dòng 28–32, 111–122) và tuyệt đối không log secret.
3. **Không có health check / readiness endpoint (`develop/app.py` dòng 42–43):**
   - Nền tảng cloud và load balancer không biết container còn sống hay đã sẵn sàng nhận traffic để restart hoặc ngắt route.
   - *Cách `production` đã sửa:* Bổ sung `GET /health` (liveness probe, dòng 135–149) và `GET /ready` (readiness probe trả `503` khi chưa sẵn sàng, dòng 152–161).
4. **Hardcode `host="localhost"`, `port=8000` và bật `reload=True` (`develop/app.py` dòng 49–54):**
   - Bind `localhost` khiến container không nhận được kết nối từ bên ngoài; cứng `port=8000` không tương thích biến `PORT` do Render/Railway inject; `reload=True` tốn tài nguyên và không ổn định trên production.
   - *Cách `production` đã sửa:* Đọc `settings.host` (mặc định `0.0.0.0`), `settings.port` (từ `PORT`), và chỉ bật `reload=settings.debug` khi `DEBUG=true` (`production/app.py` dòng 194–199).
5. **Không có graceful shutdown & lifecycle management (`develop/app.py`):**
   - Khi nhận `SIGTERM` (deploy bản mới/scale down), process tắt đột ngột làm cắt ngang request đang xử lý.
   - *Cách `production` đã sửa:* Dùng FastAPI `lifespan` (dòng 39–68) đặt `is_ready = False` trước khi tắt và đăng ký handler `signal.SIGTERM` (dòng 180–189).
6. **Không có cấu hình quản trị tập trung, validation input và CORS (`develop/app.py` dòng 21–22, 31):**
   - `DEBUG = True`, `MAX_TOKENS = 500` cứng trong code; nhận `question` qua query parameter thay vì JSON body có kiểm tra lỗi.
   - *Cách `production` đã sửa:* Tập trung cấu hình ở `production/config.py`, thêm `CORSMiddleware` giới hạn origins (`production/app.py` dòng 77–82), và kiểm tra `question` trong JSON body (thiếu → `422`, dòng 102–108).

---

### Exercise 1.2: Kết quả chạy bản `develop`

Khởi chạy `01-localhost-vs-production/develop/app.py` trên cổng `8000` và gọi bằng query parameter:

```bash
curl -sS -i -X POST "http://127.0.0.1:8000/ask?question=Hello"
```

Kết quả thực tế:

```http
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 07:41:13 GMT
server: uvicorn
content-length: 95
content-type: application/json

{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Kết quả chạy bản `production` (`01-localhost-vs-production/production/app.py`):

- `GET /health` → `200 OK`: `{"status":"ok","uptime_seconds":1.6,"version":"1.0.0","environment":"development","timestamp":"2026-11-26T07:41:32.644010+00:00"}`
- `GET /ready` → `200 OK`: `{"ready":true}`
- `POST /ask` với JSON `{"question":"Hello"}` → `200 OK`: `{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","model":"gpt-4o-mini"}`

---

### Exercise 1.3: Bảng so sánh Develop vs Production

| Feature | Develop (`develop/app.py`) | Production (`production/app.py` + `config.py`) | Tại sao quan trọng? |
| --- | --- | --- | --- |
| **Config & Secrets** | Hardcode `OPENAI_API_KEY`, `DATABASE_URL`, `DEBUG=True` trong code | Đọc từ biến môi trường qua `Settings` (`os.getenv`), `validate()` fail-fast khi thiếu secret ở production | Tránh lộ mật khẩu/API key trên Git và cho phép đổi cấu hình giữa dev/staging/prod mà không sửa code |
| **Logging** | `print("[DEBUG] ...")`, thậm chí in thẳng `OPENAI_API_KEY` | Structured JSON logging (`logging.basicConfig` + `json.dumps`), không log secret | Log aggregators (Loki, Datadog, CloudWatch) dễ parse, tìm kiếm, tạo cảnh báo và bảo mật thông tin nhạy cảm |
| **Health & Readiness** | Không có `/health` hay `/ready` | Có `GET /health` (liveness), `GET /ready` (readiness trả 503 khi chưa sẵn sàng) và `GET /metrics` | Orchestrator/cloud dùng `/health` để tự restart container lỗi và dùng `/ready` để chỉ đẩy traffic khi app đã khởi động xong |
| **Network & Runtime** | Cứng `host="localhost"`, `port=8000`, `reload=True` | `host="0.0.0.0"`, đọc `PORT` từ env, `reload` chỉ bật khi `DEBUG=true` | Container/cloud yêu cầu bind `0.0.0.0` và nghe đúng cổng platform cấp; tắt auto-reload giúp ổn định và tiết kiệm CPU/RAM |
| **Shutdown** | Tắt đột ngột, không xử lý `SIGTERM` | `lifespan` hạ `is_ready = False` + bắt `SIGTERM` cho in-flight request chạy xong | Đảm bảo zero-downtime deployment, không làm lỗi request của người dùng đang chờ phản hồi |
| **Input & CORS** | Nhận `question` qua query param, không cấu hình CORS | Nhận JSON body, validate trả `422` khi thiếu, cấu hình `CORSMiddleware` | Chuẩn hóa API contract, hạn chế request từ origin lạ và xử lý lỗi input rõ ràng |

---

## Part 2: Docker

### Exercise 2.1: Câu hỏi về `02-docker/develop/Dockerfile`

1. **Base image là gì?** `python:3.11` (bản đầy đủ Debian + Python + nhiều build tools, dung lượng gốc ~1 GB).
2. **Working directory là gì?** `/app` (`WORKDIR /app` — mọi lệnh `COPY`, `RUN`, `CMD` phía sau chạy trong thư mục này).
3. **Tại sao phải `COPY requirements.txt` trước `COPY app.py`?** Để tận dụng **Docker layer cache**: mỗi lệnh trong Dockerfile tạo một layer. Code (`app.py`) thay đổi thường xuyên hơn thư viện (`requirements.txt`). Nếu copy `requirements.txt` và `pip install` trước, khi sửa code thì Docker tái sử dụng cache của layer cài thư viện, build lại chỉ mất vài giây thay vì cài lại từ đầu.
4. **`CMD` khác `ENTRYPOINT` thế nào?**
   - `CMD` định nghĩa lệnh/tham số **mặc định** khi container chạy và **dễ bị ghi đè** khi truyền tham số vào `docker run <image> <cmd_mới>`.
   - `ENTRYPOINT` cố định **chương trình thực thi chính** của container; tham số truyền vào `docker run` sẽ được nối thêm vào sau `ENTRYPOINT` (thay vì thay thế hoàn toàn).

---

### Exercise 2.2: Build và test container `my-agent:develop`

Build từ thư mục gốc repo:

```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker run -d --name cp2-dev-test -p 8000:8000 my-agent:develop
curl -sS -i -X POST "http://127.0.0.1:8000/ask?question=What+is+Docker"
```

Kết quả thực tế:

```http
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:05:15 GMT
server: uvicorn
content-length: 103
content-type: application/json

{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

---

### Exercise 2.3: Multi-stage build & so sánh kích thước image

- **Stage 1 (`builder`, `python:3.11-slim`):** Cài build tools (`gcc`, `libpq-dev`) và cài Python packages bằng `pip install --no-cache-dir --user -r requirements.txt` vào `/root/.local`. Image stage này không dùng để chạy production.
- **Stage 2 (`runtime`, `python:3.11-slim`):** Tạo non-root user (`appuser`), chỉ `COPY --from=builder /root/.local /home/appuser/.local` cùng source code (`main.py`, `utils/mock_llm.py`), thêm `HEALTHCHECK` và chạy `uvicorn` với 2 workers.
- **Tại sao nhỏ hơn nhiều?** Dùng base `slim` thay vì full `python:3.11`, đồng thời loại bỏ hoàn toàn `gcc`, `libpq-dev`, apt cache và các file trung gian của bước build khỏi image cuối.

Kết quả đo thực tế bằng `docker images my-agent`:

| Image | Disk Usage | Content Size |
| --- | ---: | ---: |
| `my-agent:develop` (single-stage, `python:3.11`) | **1.67 GB (1670 MB)** | 426 MB |
| `my-agent:advanced` (multi-stage, `python:3.11-slim`) | **240 MB** | 57.4 MB |
| **Chênh lệch (giảm)** | **−1430 MB (−85.6%)** | **−368.6 MB (−86.5%)** |

---

### Exercise 2.4: Docker Compose stack (`02-docker/production/`)

Sơ đồ kiến trúc 4 service giao tiếp qua mạng nội bộ `internal` (chỉ Nginx mở cổng `80`/`443` ra ngoài):

```text
Client ──▶ Nginx (:80/:443) ──▶ agent (:8000, internal)
                                   ├──▶ redis (:6379, volume: redis_data)
                                   └──▶ qdrant (:6333, volume: qdrant_data)
```

- `agent` khai báo `depends_on` với điều kiện `service_healthy` cho cả `redis` (`redis-cli ping`) và `qdrant` (TCP check cổng `6333`), không expose cổng trực tiếp ra host mà nhận traffic qua `nginx`.

Chạy `touch .env.local && docker compose -p k5-day14-docker up -d --build`, cả 4 container lên `Up (healthy)` và test qua Nginx thành công:

- **`GET http://127.0.0.1/health`:**
  ```http
  HTTP/1.1 200 OK
  Server: nginx
  {"status":"ok","uptime_seconds":11.0,"version":"2.0.0","timestamp":"2026-11-26T08:06:08.021595"}
  ```
- **`POST http://127.0.0.1/ask` (`{"question":"Explain microservices"}`):**
  ```http
  HTTP/1.1 200 OK
  Server: nginx
  {"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
  ```
- Đã dọn stack bằng `docker compose -p k5-day14-docker down`.

---

## Part 3: Cloud Deployment

### Exercise 3.2: Deploy Agent Part 6 (`06-lab-complete/`) lên Render

- **Public URL:** https://k5-l3b-day14-ngominhcuong-2a202603954.onrender.com
- **Chi tiết triển khai & lệnh test:** xem [DEPLOYMENT.md](DEPLOYMENT.md)
- **Screenshots:** [dashboard.png](screenshots/dashboard.png), [running.png](screenshots/running.png), [test.png](screenshots/test.png)

### So sánh `railway.toml` vs `render.yaml`

| Tiêu chí | `railway.toml` (Railway) | `render.yaml` (Render Blueprint) |
| --- | --- | --- |
| **Định dạng & phạm vi** | File TOML cấu hình **một service** (`[build]`, `[deploy]`). Các add-on như Redis thường tạo riêng trên dashboard/CLI rồi nối biến. | File YAML theo chuẩn **Infrastructure as Code (Blueprint)**, khai báo được **cả stack nhiều service** (`web`, `keyvalue`/`redis`, `postgres`) trong cùng 1 file. |
| **Build & Start** | Khai báo `builder = "DOCKERFILE"` (hoặc `NIXPACKS`) và `startCommand = "uvicorn ... --port $PORT"`. | Khai báo `runtime: docker` (hoặc `python` kèm `buildCommand`/`startCommand`), hỗ trợ `rootDir` và `dockerfilePath` khi code nằm ở thư mục con. |
| **Health check & Restart** | `healthcheckPath = "/health"`, `healthcheckTimeout`, `restartPolicyType = "ON_FAILURE"`, `restartPolicyMaxRetries`. | `healthCheckPath: /health`, `autoDeploy: true`, chọn rõ `region` (vd `singapore`) và `plan` (`free`, `starter`…). |
| **Quản lý biến môi trường & Secret** | Không khai báo env vars trong `railway.toml`; đặt qua `railway variables set` hoặc Railway Dashboard. | Khai báo thẳng mục `envVars`: giá trị thường ghi `value`, secret dùng `generateValue: true` hoặc `sync: false`, và nối tự động sang Redis bằng `fromService`. |

*Lý do khác nhau:* Railway ưu tiên trải nghiệm tối giản (config nhẹ cho từng service, quản lý biến/add-on tập trung ở CLI/dashboard), trong khi Render hướng tới IaC khai báo trọn gói toàn bộ kiến trúc (`services` + `envVars` + `fromService`) để đồng bộ trực tiếp từ Git.

### Exercise 3.3: Mô tả CI/CD Pipeline GCP Cloud Run (`cloudbuild.yaml` & `service.yaml`)

Pipeline trong `03-cloud-deployment/production-cloud-run/cloudbuild.yaml` tự động chạy khi push lên nhánh `main` gồm **4 bước tuần tự** (`waitFor`): (1) **Test** chạy `pytest` trong container `python:3.11-slim`; (2) **Build** đóng gói Docker image gắn 2 tag (`$COMMIT_SHA` và `latest`) có tận dụng `--cache-from`; (3) **Push** đẩy image lên Container Registry (`gcr.io/$PROJECT_ID/ai-agent`); và (4) **Deploy** chạy `gcloud run deploy` lên region `asia-southeast1` với `min-instances=1` (tránh cold start), `max-instances=10`, giới hạn `1 CPU / 512Mi RAM`, và inject secret từ **Secret Manager** (`--set-secrets`) thay vì hardcode. File `service.yaml` định nghĩa cấu hình tương ứng dạng IaC (Knative `Service`) bổ sung `containerConcurrency: 80` cùng `livenessProbe` (`/health`) và `startupProbe` (`/ready`).

---

## Part 4: API Security

### Exercise 4.1: API Key Authentication (`04-api-gateway/develop/`)

- **API key được kiểm tra ở đâu?** Trong dependency `verify_api_key` (`04-api-gateway/develop/app.py` dòng 39–54) dùng `APIKeyHeader(name="X-API-Key", auto_error=False)`, gắn vào endpoint `POST /ask` qua `Depends(verify_api_key)`.
- **Khi thiếu / sai key:** Thiếu header trả `401 Unauthorized`; sai key trả `403 Forbidden`.
- **Cách rotate key:** Vì key đọc từ biến môi trường `AGENT_API_KEY`, khi cần xoay vòng chỉ cần cập nhật env var trên cloud/secret manager và restart/rolling deploy (ở hệ thống lớn hỗ trợ song song 2 key cũ/mới trong giai đoạn chuyển tiếp để không downtime).

Kết quả chạy thực tế (`AGENT_API_KEY=secret-key-123`):

1. **Không có API key → `401 Unauthorized`:**
   ```http
   HTTP/1.1 401 Unauthorized
   date: Thu, 26 Nov 2026 08:14:47 GMT
   server: uvicorn
   content-length: 67
   content-type: application/json

   {"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
   ```
2. **Có `X-API-Key: secret-key-123` → `200 OK`:**
   ```http
   HTTP/1.1 200 OK
   date: Thu, 26 Nov 2026 08:14:47 GMT
   server: uvicorn
   content-length: 114
   content-type: application/json

   {"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
   ```

---

### Exercise 4.2 & 4.3: JWT Authentication & Rate Limiting (`04-api-gateway/production/`)

- **JWT flow (`auth.py`):** Client gửi `POST /auth/token` với `{"username":"student","password":"demo123"}` → server ký JWT bằng `HS256` chứa `sub`, `role`, `iat`, `exp` (60 phút). Khi gọi `POST /ask`, `verify_token` kiểm tra `Authorization: Bearer <token>` mà không cần tra database mỗi request.
- **Rate limiter (`rate_limiter.py`):**
  - **Thuật toán:** **Sliding Window** dùng `deque` lưu timestamp các request của từng `user_id` trong cửa sổ 60 giây (loại timestamp cũ hơn `now - 60s` rồi đếm độ dài `deque`).
  - **Giới hạn:** User thường (`student`): **10 requests/phút** (`rate_limiter_user`); Admin (`teacher`): **100 requests/phút** (`rate_limiter_admin`). Để nới lỏng/bypass cho admin, kiểm tra `user["role"] == "admin"` để dùng limiter riêng hoặc bỏ qua bước check.

Kết quả test thực tế (token đã che: `eyJhbGciOiJI...<REDACTED>`):

1. **Không có Bearer token → `401 Unauthorized`:**
   ```http
   HTTP/1.1 401 Unauthorized
   date: Thu, 26 Nov 2026 08:14:50 GMT
   server: uvicorn
   www-authenticate: Bearer
   content-length: 76
   content-type: application/json

   {"detail":"Authentication required. Include: Authorization: Bearer <token>"}
   ```
2. **Vòng lặp 12 request bằng JWT của `student`:** Request #1 → #10 đều trả `200 OK`, từ Request #11 → #12 trả `429 Too Many Requests`:
   - **Request #1 (`200 OK`):**
     ```http
     HTTP/1.1 200 OK
     date: Thu, 26 Nov 2026 08:14:50 GMT
     server: uvicorn
     content-type: application/json

     {"question":"Test 1","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":9,"budget_remaining_usd":2.1e-05}}
     ```
   - **Request #2 → #10:** `HTTP 200`
   - **Request #11 (`429 Too Many Requests`):**
     ```http
     HTTP/1.1 429 Too Many Requests
     date: Thu, 26 Nov 2026 08:14:51 GMT
     server: uvicorn
     x-ratelimit-limit: 10
     x-ratelimit-remaining: 0
     x-ratelimit-reset: 1795680952
     retry-after: 59
     content-type: application/json

     {"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
     ```
   - **Request #12:** `HTTP 429`

---

### Exercise 4.4: Cost Guard (`cost_guard.py`)

- **Cơ chế hoạt động:**
  1. Trước khi gọi LLM, `check_budget(user_id)` kiểm tra tổng chi phí hiện tại so với ngân sách global (`$10/ngày` → vượt trả `503`) và ngân sách từng user (`$1/ngày` → vượt trả **`402 Payment Required`**), đồng thời ghi warning khi đạt 80%.
  2. Sau khi gọi LLM, `record_usage(user_id, input_tokens, output_tokens)` tính tiền theo đơn giá `PRICE_PER_1K_INPUT_TOKENS` và `PRICE_PER_1K_OUTPUT_TOKENS` rồi cộng dồn vào chi tiêu.
  3. **Khi đưa lên production (multi-instance):** Thay dict trong RAM bằng **Redis** dùng key theo chu kỳ (vd `budget:{user_id}:{YYYY-MM}` hoặc `{YYYY-MM-DD}`), cập nhật atomic bằng `INCRBYFLOAT` và đặt `EXPIRE` tự reset sang kỳ mới.
- **Vì sao cần cả Rate Limit lẫn Cost Guard?**
  - **Rate Limit** bảo vệ **tốc độ & hạ tầng** (tránh spam/DDoS làm sập server trong ngắn hạn).
  - **Cost Guard** bảo vệ **tiền (ngân sách LLM)** — một user có thể gọi chậm đúng rate limit nhưng gửi prompt cực dài suốt cả ngày khiến hóa đơn LLM tăng vọt. Cần cả hai lớp bảo vệ độc lập.

---

## Part 5: Scaling & Reliability

### Exercise 5.1 & 5.2: Health Checks & Graceful Shutdown (`05-scaling-reliability/develop/`)

- **Phân biệt Liveness (`/health`) vs Readiness (`/ready`):**
  - `GET /health` (*Liveness probe*): Kiểm tra **process còn sống không** (trả `200 OK` kèm `uptime_seconds`, `memory` check). Nếu fail hoặc timeout, orchestrator/cloud sẽ **restart container**.
  - `GET /ready` (*Readiness probe*): Kiểm tra **instance đã sẵn sàng nhận traffic chưa** (trả `503 Service Unavailable` khi đang khởi động, đang shutdown, hoặc mất kết nối dependency như Redis/DB). Load balancer dùng endpoint này để tạm **ngừng route traffic** vào instance chưa sẵn sàng mà không cần kill container.
- **Graceful Shutdown (`SIGTERM`):**
  - Khi deploy bản mới hoặc scale down, orchestrator gửi tín hiệu `SIGTERM` (khác với `SIGKILL` không thể bắt).
  - Trong `develop/app.py`, `lifespan` chuyển `_is_ready = False` để load balancer ngừng đẩy request mới, middleware `track_requests` đếm `_in_flight_requests`, vòng lặp chờ tối đa `timeout_graceful_shutdown = 30s` cho mọi request đang xử lý xong rồi mới đóng kết nối và thoát sạch với exit code `0`.

---

### Exercise 5.3 – 5.5: Stateless Design, Load Balancing & Test 3 Instances (`05-scaling-reliability/production/`)

- **Vì sao state lưu trong RAM sẽ hỏng khi chạy nhiều instance?**
  - Mỗi container có vùng nhớ RAM độc lập. Khi đặt Nginx load balancer phía trước 3 instance `agent`, request 1 của user có thể vào `agent-1` còn request 2 vào `agent-2`. Nếu lịch sử hội thoại (hoặc bộ đếm rate limit) nằm trong dict RAM, `agent-2` sẽ không thấy dữ liệu trước đó → mất context và hỏng chức năng.
  - **Giải pháp Stateless:** Đưa toàn bộ state (conversation history, rate limit, budget) ra **Redis** dùng chung để mọi instance đều đọc/ghi cùng một nguồn dữ liệu.

- **Kết quả chạy thực tế** (`docker compose -p k5-day14-scaling up -d --build --scale agent=3`, cổng `8080`, endpoint `POST /chat`, sau đó chạy `python test_stateless.py`):
  - Cả 3 instance `k5-day14-scaling-agent-1/2/3`, `redis`, `nginx` đều lên `Up (healthy)`.
  - Output `test_stateless.py`:
    ```text
    Session ID: f781ca70-9614-4cac-aaf8-eed00aba2d9f

    Request 1: [instance-dd216d]  Q: What is Docker?
    Request 2: [instance-7d69b6]  Q: Why do we need containers?
    Request 3: [instance-32831f]  Q: What is Kubernetes?
    Request 4: [instance-dd216d]  Q: How does load balancing work?
    Request 5: [instance-7d69b6]  Q: What is Redis used for?

    Total requests: 5
    Instances used: {'instance-32831f', 'instance-7d69b6', 'instance-dd216d'}
    ✅ All requests served despite different instances!

    --- Conversation History ---
    Total messages: 10
    ✅ Session history preserved across all instances via Redis!
    ```
  - **Giải thích:** Nginx phân tải đều 5 request qua cả 3 instance (`instance-dd216d`, `instance-7d69b6`, `instance-32831f`), nhưng khi gọi `GET /chat/{session_id}/history` vẫn nhận đủ toàn bộ **10 tin nhắn** (5 câu hỏi + 5 câu trả lời) vì toàn bộ lịch sử được lưu tập trung trong Redis.
  - Đã dọn stack bằng `docker compose -p k5-day14-scaling down`.

---

## Part 6: Final Project — Checklist Deliverable

Kết quả chạy `python check_production_ready.py` (chế độ đầy đủ có Docker trong Ubuntu WSL2) tại thư mục `06-lab-complete/`:

```text
================================================================
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 42/42 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```

- Kích thước Docker image đo được: **297 MB** (< 500 MB, multi-stage `python:3.11-slim`, non-root `appuser`).
- `docker stop`: **exit code 0 trong 0.9s** (< 10s); `SIGTERM` lúc đang có request trả `200` rồi thoát `exit code 0`.

---

## AI Log

| Thời điểm | Công việc | Đã hỏi AI gì | Nhận được gì & Tự sửa / kiểm tra thế nào |
| --- | --- | --- | --- |
| CP0 | Chuẩn bị môi trường | Kiểm tra thư viện/hạ tầng trên Windows & WSL2 Ubuntu | Được hướng dẫn cài Ubuntu WSL2, tạo `~/venv-lab14`, cài gói Python; đã tự chạy kiểm tra `os.name == posix` và import đủ thư viện |
| CP1 | Part 1 — Localhost vs Production | Tổng hợp anti-patterns và chạy kiểm chứng `develop` vs `production` | Chạy trực tiếp 2 server trong WSL2, xác minh bằng `curl -i` trên `/ask`, `/health`, `/ready` và đối chiếu từng dòng code trong `app.py` và `config.py` |
| CP2 | Part 2 — Docker | Chạy build image `develop`/`production`, đo dung lượng và test Docker Compose stack | Build thực tế trong WSL2 (`1.67 GB` vs `240 MB`, giảm `85.6%`), test container `my-agent:develop` và 4-service Compose stack qua Nginx (`200 OK`) rồi dọn stack |
| CP3 | Part 4 — API Security | Kiểm chứng API Key (`develop`) và JWT + Rate Limiting (`production`) | Chạy thực tế trong WSL2, ghi nhận `curl -i` cho `401`/`200`/`429` (đã che JWT token) và đối chiếu `auth.py`, `rate_limiter.py`, `cost_guard.py` |
| CP4 | Part 5 — Scaling & Reliability | Chạy stack 3 instance với Nginx + Redis và kiểm tra stateless | Chạy `docker compose -p k5-day14-scaling up -d --build --scale agent=3` + `test_stateless.py`, xác nhận 5 request chia đều qua 3 instance và giữ đủ 10 message history trong Redis |
| CP5 | Part 6 — Final Project | Hoàn thiện 11 file `TODO` trong `06-lab-complete/` theo bảng hợp đồng | Implement `config.py`, `redis_client.py`, `auth.py`, `rate_limiter.py`, `cost_guard.py`, `main.py`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.env.example`, `render.yaml`; tự kiểm bằng `python check_production_ready.py` đạt **`PASS 12/12` (42/42 checks)** |
| CP6 | Part 3 — Cloud Deployment | Hướng dẫn deploy `06-lab-complete/` + Redis lên Render, viết `DEPLOYMENT.md` và so sánh Railway/Render/Cloud Run | Đã tự cấu hình Key Value (Redis) + Web Service (Docker) trên Render Dashboard, xác minh public URL `/health` (200), `/ready` (200), `/ask` không key (401) và có key (200) |
| CP7 | Part 7 Bước 1 — Benchmark & Eval local | Thêm metric `agent_question_length_chars`, chạy load test 4 mức concurrency + 3 mức `MOCK_SLOW_RATE`, sửa `KNOWLEDGE_BASE` và chạy eval | Chạy thực tế sinh đủ 10 file JSON trong `reports/`, đạt `23/23 (100.0%)` không regression (`eval_v2_fixed.json`), điền mục 1–3 của `BENCHMARK_REPORT.md` khớp 100% file JSON |
| CP8 | Part 7 Bước 2 — Observability Stack | Sửa `PYTHONUSERBASE` trong `production/Dockerfile`, chạy `promtool`, Locust headless `scale=1` vs `scale=3`, lấy trace/log và kích hoạt ≥ 2 alerts firing | Chạy thực tế xuất `scale_1_stats.csv` & `scale_3_stats.csv`, trích `trace_id` chậm (`e9f804e58f388e0473e8e628e236b964`) & lỗi (`a200b7bc2fff9661713d31b1a2c66772`), kích hoạt firing `AgentInstanceDown` + `LLMCostBurnRateHigh` (+ `AgentHighErrorRate`) và điền đủ `BENCHMARK_REPORT.md` |
