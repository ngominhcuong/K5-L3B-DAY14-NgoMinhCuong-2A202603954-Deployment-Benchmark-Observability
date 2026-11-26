# Benchmark & Observability Report — Day 14

> Mọi con số dưới đây được lấy trực tiếp từ các file report JSON trong `reports/` và CSV trong `benchmark-results/`.

**Họ tên:** Ngô Minh Cường (2A202603954)
**Ngày chạy:** 26/11/2026
**Môi trường:** Windows + WSL2 Ubuntu 26.04 LTS, Python 3.14 (venv), Docker Desktop 29.9.3

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | `< 500 ms` | Đảm bảo 95% người dùng nhận phản hồi dưới 0.5s (tính cả retrieval ~20ms + mock LLM ~120–180ms), tránh để tail latency kéo trải nghiệm xuống |
| Error rate `/ask` | `< 2.0 %` | Error budget 2% phù hợp với tỉ lệ lỗi upstream nền ~1% của mock LLM; vượt 2% nghĩa là hệ thống đang gặp sự cố bất thường |
| Accuracy trên golden dataset | `≥ 85 %` (mục tiêu sau sửa KB: `100 %`) | Đảm bảo agent v2 giữ chất lượng trả lời cao và không bị regression khi thay đổi prompt/KB |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

*(Nguồn: `reports/load_v2_c1.json`, `load_v2_c10.json`, `load_v2_c50.json`, `load_v2_c100.json` — mỗi mức 300 requests)*

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 3.95 | 191.3 | 222.2 | 1692.1 | 1.00% | PASS |
| 10 | 35.55 | 189.4 | 221.7 | 1694.2 | 0.67% | PASS |
| 50 | 110.60 | 200.9 | 295.2 | 1691.1 | 0.67% | PASS |
| 100 | 58.13 | 391.7 | 2860.7 | 3326.0 | 2.00% | FAIL |

**Nhận xét:** RPS **không** tăng tuyến tính theo concurrency. Từ `c=1 → c=10 → c=50`, RPS tăng mạnh (`3.95 → 35.55 → 110.60 req/s`) nhờ I/O bất đồng bộ (`asyncio`). Tuy nhiên đến `c=100`, 1 process uvicorn duy nhất bị bão hòa (event loop / connection backlog / context switching), khiến RPS **tụt xuống còn `58.13 req/s`** trong khi `p95` vọt lên `2860.7 ms` và `p99` lên `3326.0 ms` (vi phạm SLO `p95 ≤ 500 ms`).

---

### 2.2 Tail latency

*(Nguồn: `reports/load_v2_slow_0.json`, `load_v2_slow_0.03.json`, `load_v2_slow_0.1.json` — 300 requests, concurrency=20)*

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 192.1 | 221.0 | 232.7 |
| 0.03 (mặc định) | 224.8 | 221.1 | 1687.1 |
| 0.1 | 368.6 | 1695.2 | 1713.5 |

**Nhận xét:** `p99` và `p95` nhạy cảm nhất với request chậm. Khi `MOCK_SLOW_RATE` tăng từ `0` lên `0.03` (3% request chậm), `avg` chỉ tăng nhẹ từ `192.1 ms` lên `224.8 ms` (trông có vẻ rất ổn) nhưng **`p99` nhảy vọt từ `232.7 ms` lên `1687.1 ms`**. Khi tăng lên `0.1` (10% request chậm), cả `p95` cũng nhảy lên `1695.2 ms` dù `avg` mới là `368.6 ms` (< 500ms). Do đó **SLO phải đặt theo `p95`/`p99`**, không đặt theo `average` vì trung bình che giấu trải nghiệm tệ của nhóm người dùng gặp tail latency.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

*(Nguồn: `reports/eval_v1.json`, `reports/eval_v2.json`, `reports/eval_v2_fixed.json`)*

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 57.2 | 108.7 | 114.0 |
| Tổng cost (USD) | $0.000405 | $0.000756 | $0.000793 |
| Cost / câu đúng (USD) | $0.00040515 | $0.00003599 | $0.00003449 |
| Quality gate | FAIL | PASS | PASS (0 regression) |

**Những câu v2 trả lời sai ban đầu và cách sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Thêm entry về JWT vs API key (chữ ký số, thời điểm hết hạn `exp`, xác minh không cần tra DB) vào `KNOWLEDGE_BASE` trong `develop/utils/mock_llm.py` (và đồng bộ sang `production/utils/mock_llm.py`) |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Thêm entry về Kubernetes HPA (Horizontal Pod Autoscaler scale pod theo CPU, memory hoặc custom metrics) vào `KNOWLEDGE_BASE` trong `develop/utils/mock_llm.py` (và `production/utils/mock_llm.py`) |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**
- Agent v2 thêm bước retrieval (RAG) nên prompt dài hơn (`108.7` vs `57.2` tokens/câu) và tổng cost tăng gần gấp đôi (`$0.000756` vs `$0.000405`), latency p50 cũng tăng nhẹ (~20ms retrieval).
- Tuy nhiên, accuracy nhảy vọt từ **4.3% → 91.3%** (và **100.0%** sau khi bổ sung KB). Nếu đo theo **cost / câu đúng**, v2 sau sửa KB chỉ tốn **`$0.00003449`/câu đúng** — **rẻ hơn ~11.7 lần** so với v1 (`$0.00040515`/câu đúng). Vì vậy `cost / câu đúng` phản ánh đúng hiệu quả đầu tư hơn `cost / câu`.

**CI Quality Gate (Exercise 7.3):**
- `eval/run_eval.py` trả về **exit code `0`** khi đạt `accuracy >= --min-accuracy` và không có câu nào regression so với `--baseline`, ngược lại trả **exit code `1`** để làm fail job CI và chặn merge PR trên GitHub Actions:
  ```yaml
  name: quality-gate
  on: [pull_request]
  jobs:
    eval:
      runs-on: ubuntu-latest
      steps:
        - uses: actions/checkout@v4
        - uses: actions/setup-python@v5
          with: { python-version: "3.11" }
        - name: Run agent + eval
          working-directory: 06-lab-complete/benchmark-observability/develop
          run: |
            pip install -r requirements.txt
            AGENT_VERSION=v2 MOCK_ERROR_RATE=0 python app.py &
            sleep 3
            python eval/run_eval.py --url http://localhost:8000 --min-accuracy 0.85 --baseline reports/eval_v2.json
  ```

---

## 4. Observability stack (production)

### 4.1 Screenshot & Exercise 7.4

- [x] Dashboard Grafana khi đang có tải: [screenshots/grafana-dashboard.png](screenshots/grafana-dashboard.png)
- [x] Một trace chậm trong Jaeger: [screenshots/jaeger-slow-trace.png](screenshots/jaeger-slow-trace.png)
- [x] Một trace lỗi trong Jaeger: [screenshots/jaeger-error-trace.png](screenshots/jaeger-error-trace.png)
- [x] Trang Alerts của Prometheus với ≥ 2 alert đang **firing**: [screenshots/prometheus-alert-firing.png](screenshots/prometheus-alert-firing.png)

**Trả lời câu hỏi Exercise 7.4:**
1. **p95 và avg:** Khi chạy tải bình thường (`MOCK_SLOW_RATE=0.03`), `avg ≈ 210 ms`, `p95 ≈ 220 ms`, nhưng `p99 ≈ 1700 ms`. Khoảng cách lớn giữa `avg`/`p95` và `p99` cho thấy tail latency đến từ ~3% request gọi LLM chậm bất thường.
2. **Panel "Requests/s theo instance":** Nginx dùng round-robin chia đều traffic qua các instance `agent` đang healthy (tự động phát hiện instance mới sau ~10–15s nhờ `resolve` DNS trong `nginx.conf`).
3. **Vì sao `input tokens/s` lớn hơn `output tokens/s`?** Vì agent v2 (RAG) ghép thêm `SYSTEM_PROMPT` + tài liệu retrieve từ `KNOWLEDGE_BASE` + câu hỏi của user vào input prompt, nên số input tokens trung bình luôn lớn hơn câu trả lời ngắn ở output (gấp ~2 lần).
4. **`curl -i http://localhost:8080/metrics` trả về gì và vì sao?** Trả về **`404 Not Found`** vì `nginx.conf` cố tình chặn `/metrics` từ bên ngoài để bảo vệ thông tin nội bộ; chỉ Prometheus trong mạng nội bộ `obs_net` mới scrape trực tiếp `agent:8000/metrics`.

### 4.2 Thí nghiệm "phá hệ thống"

- Unit test alert rules (`promtool test rules /p/alert_rules_test.yml`): **`SUCCESS`**.

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.25` | `AgentHighErrorRate` (`for: 1m`) | ~65 giây (chuyển `pending` ở giây thứ 5 → `firing` sau đủ 1 phút) | Golden Signals → **Error rate** (đỏ) & LLM calls ok/error |
| C | Tải cao kéo dài (Locust 100 users) / `LLM_MODEL=mock-llm-large` | `LLMCostBurnRateHigh` (`for: 2m`) | ~2 phút | Golden Signals → **Cost 1h** & LLM → **Cost USD/giờ** |
| D | `docker pause k5-day14-observability-agent-1` | `AgentInstanceDown` (`for: 30s`) | ~40 giây (`pending` ở giây thứ 10 → `firing` ở giây thứ 40) | Golden Signals → **Instances up** giảm từ 2 xuống 1 |
| E | `AGENT_VERSION=v1` | Không có alert nào | Không firing | LLM → **Retrieval hit ratio** tụt về 0, bảng version đổi `v2 → v1` |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**
Alert hạ tầng (error rate, latency, CPU, instance up) chỉ phát hiện lỗi kỹ thuật, **không phát hiện được suy giảm chất lượng câu trả lời**. Trong production cần kết hợp: (1) chạy **eval trên golden dataset** tự động trong CI/CD (quality gate chặn deploy nếu accuracy giảm hoặc có regression), (2) giám sát **retrieval hit ratio** và cảnh báo nếu tụt bất thường, và (3) thu thập **user feedback** (thumbs up/down) + chạy **online LLM-as-judge eval** trên mẫu traffic thực.

### 4.3 Debug bằng trace

- **Trace chậm (`e9f804e58f388e0473e8e628e236b964`):**
  - `trace_id`: `e9f804e58f388e0473e8e628e236b964`
  - Tổng thời gian: **1703.3 ms** (`POST /ask`)
  - Span chiếm nhiều thời gian nhất: `chat mock-llm-small` (**1677.7 ms**, chiếm **98.5%** tổng thời gian — chứng tỏ nút thắt nằm ở upstream LLM chứ không phải code FastAPI hay retrieval ~25ms).
  - Dòng log JSON tương ứng (cùng `trace_id`):

```json
{"ts": "2026-11-26T09:17:20.058634+00:00", "level": "INFO", "service": "observable-agent", "instance": "3fd81c7526e4", "event": "llm_call", "trace_id": "e9f804e58f388e0473e8e628e236b964", "span_id": "991514581be6698c", "request_id": "ea41cf512712", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 74, "output_tokens": 37, "cost_usd": 3.3e-05, "llm_ms": 1677.7}
{"ts": "2026-11-26T09:17:20.059232+00:00", "level": "INFO", "service": "observable-agent", "instance": "3fd81c7526e4", "event": "http_request", "trace_id": "e9f804e58f388e0473e8e628e236b964", "span_id": "991514581be6698c", "request_id": "ea41cf512712", "method": "POST", "route": "/ask", "status": 200, "ms": 1703.3}
```

- **Trace lỗi (`a200b7bc2fff9661713d31b1a2c66772`) — dòng log JSON cùng `trace_id`:**

```json
{"ts": "2026-11-26T09:17:18.699803+00:00", "level": "INFO", "service": "observable-agent", "instance": "3fd81c7526e4", "event": "llm_error", "trace_id": "a200b7bc2fff9661713d31b1a2c66772", "span_id": "94426a68d694b6d0", "request_id": "eb62a9297feb", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

*(Nguồn: `benchmark-results/scale_1_stats.csv` và `benchmark-results/scale_3_stats.csv` — dòng `Aggregated` và `POST /ask`)*

| Số instance | RPS (Aggregated / `/ask`) | p50 (ms) | p95 (ms) | p99 (ms) | Failures (Aggregated) |
|---|---|---|---|---|---|
| 1 | 67.25 / 61.30 | 180 (190 `/ask`) | 220 | 1700 | 1113 *(gồm 502 lúc DNS warm-up + 67 lỗi 503)* |
| 3 | 66.39 / 60.27 | 190 (190 `/ask`) | 220 | 1700 | 77 *(0.97%, hoàn toàn là lỗi 503 mock upstream)* |

**Giải thích kết quả:** Scale từ 1 lên 3 instance **không làm giảm `p95` (`220 ms`) hay `p99` (`1700 ms`)**, vì nút thắt thời gian phản hồi nằm ở **upstream LLM latency** (mỗi request mất ~190 ms đến ~1700 ms chờ I/O từ LLM, không phải do thiếu CPU ở tầng FastAPI). Tuy nhiên, scale lên 3 instance giúp hệ thống chịu lỗi tốt hơn (khi 1 instance gặp sự cố/pause vẫn còn 2 instance phục vụ) và phân tải đều khi lượng người dùng đồng thời tiếp tục tăng vượt ngưỡng bão hòa của 1 instance.

---

## 6. Kết luận

- **3 điều học được về benchmark & observability:**
  1. **SLO phải đặt theo `p95`/`p99` thay vì trung bình:** Chỉ 3% request chậm đã đẩy `p99` lên `1687 ms` trong khi `avg` vẫn ở `224 ms`.
  2. **Chất lượng phải đo bằng Eval + `cost / câu đúng`:** Metrics hạ tầng hoàn toàn xanh khi agent rơi về v1, chỉ có golden dataset eval + CI quality gate mới bắt được regression chất lượng; và v2 dù tốn nhiều token hơn vẫn rẻ hơn v1 ~11.7 lần trên mỗi câu trả lời đúng.
  3. **Liên kết 3 trụ cột Metrics → Traces → Logs:** Grafana cho biết *có sự cố* (error rate/latency tăng), Jaeger chỉ ra *chậm ở span nào* (`chat mock-llm-small` chiếm 98.5%), và `trace_id` nối thẳng sang dòng JSON log chi tiết.
- **Nếu đưa agent này lên production thật, sẽ thêm metric / alert nào nữa?**
  - **Synthetic probe & Nginx/LB error rate alert (502/504):** Bắt lỗi timeout ở tầng reverse proxy mà metric nội bộ của agent không nhìn thấy.
  - **Alert theo `retrieval_hit_ratio` và tỷ lệ fallback/empty answer:** Phát hiện sớm lỗi suy giảm chất lượng RAG hoặc hỏng vector DB.
  - **Rate-limit / Cost-guard rejection counter (`429`, `402`) & Redis latency histogram:** Phát hiện sớm hành vi lạm dụng API hoặc nghẽn Redis.
