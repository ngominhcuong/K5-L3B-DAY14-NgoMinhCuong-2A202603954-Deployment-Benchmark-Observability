# Deployment Information

## Public URL
https://k5-l3b-day14-ngominhcuong-2a202603954.onrender.com

## Platform
Render (Web Service — Docker + Render Key Value / Redis, Region: Singapore)

## Test Commands

### 1. Health Check (Liveness)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://k5-l3b-day14-ngominhcuong-2a202603954.onrender.com/health"
# Expected: 200
```

### 2. Readiness Check (Redis connection)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://k5-l3b-day14-ngominhcuong-2a202603954.onrender.com/ready"
# Expected: 200
```

### 3. API Test — Without API Key
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://k5-l3b-day14-ngominhcuong-2a202603954.onrender.com/ask" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
# Expected: 401
```

### 4. API Test — With API Key
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://k5-l3b-day14-ngominhcuong-2a202603954.onrender.com/ask" \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'
# Expected: 200
```

## Environment Variables Set (trên Render Dashboard — không lưu trong Git)
- `ENVIRONMENT` (`production`)
- `REDIS_URL` (Internal Key Value URL từ Render Key Value)
- `AGENT_API_KEY` (secret đặt trực tiếp trên Render Dashboard)
- `RATE_LIMIT_PER_MINUTE` (`10`)
- `DAILY_BUDGET_USD` (`1.0`)
- `PORT` (Render tự inject)

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)
