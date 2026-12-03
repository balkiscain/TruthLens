"""TEMP: live smoke test of the running TruthLens backend on :8000."""
import httpx

c = httpx.Client(base_url="http://localhost:8000", timeout=10)

r = c.get("/api/health")
print("GET /api/health ->", r.status_code, r.json())

r = c.post("/api/analyze", json={"text": "Scientists have discovered a new technology."})
print("POST valid      ->", r.status_code, r.json())

r = c.post("/api/analyze", json={"text": ""})
print("POST empty      ->", r.status_code, r.json()["detail"][0]["msg"])

r = c.post("/api/analyze", json={"text": "   \n\t  "})
print("POST whitespace ->", r.status_code, r.json()["detail"][0]["msg"])

r = c.post("/api/analyze", json={"text": "x" * 10001})
print("POST too long   ->", r.status_code, r.json()["detail"][0]["msg"])

r = c.get("/api/health", headers={"Origin": "http://localhost:3000"})
print("CORS header     ->", r.headers.get("access-control-allow-origin"))

r = c.options("/api/analyze", headers={
    "Origin": "http://localhost:3000",
    "Access-Control-Request-Method": "POST",
})
print("CORS preflight  ->", r.status_code, r.headers.get("access-control-allow-origin"))
