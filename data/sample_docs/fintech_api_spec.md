# FinTech Core Settlement API Specification (v2.1)

## 1. Overview & Authentication
The Core Settlement API manages high-throughput ledger transactions, merchant payouts, and real-time balance reconciliation.
All requests require the `X-Api-Key` header and an asymmetric signature payload in `X-Signature` calculated via HMAC-SHA256.

### 1.1 Rate Limiting
- Standard Merchant Tier: 500 requests per minute per IP address.
- Enterprise Merchant Tier: 5,000 requests per minute per API key.
- Exceeding limits results in HTTP 429 `Too Many Requests` with a `Retry-After` header.

## 2. Settlement Endpoint Reference

### 2.1 Initiate Instant Settlement
`POST /v2/settlements/instant`

Request Payload:
```json
{
  "merchant_id": "mch_892104",
  "amount_cents": 125000,
  "currency": "USD",
  "destination_account_id": "acc_bank_44921",
  "idempotency_key": "idemp_9921_0412"
}
```

Response (HTTP 201 Created):
```json
{
  "settlement_id": "stl_7719280",
  "status": "PROCESSING",
  "fee_cents": 250,
  "estimated_arrival": "2026-08-12T00:15:00Z"
}
```

### 2.2 Idempotency Rules
Every POST request MUST include a unique `idempotency_key` string (UUID v4).
The gateway caches idempotency keys in Redis with a 24-hour Time-To-Live (TTL).
Subsequent requests submitted with an identical key return the original cached response without re-executing ledger operations.

## 3. Webhook Delivery System
Webhooks are dispatched upon settlement state transitions (`COMPLETED`, `FAILED`, `REVERSED`).
If a merchant server returns a non-2xx HTTP status, the system retries delivery using exponential backoff: 5s, 30s, 5m, 30m, 2h.
After 5 failed attempts, the webhook event is routed to a Dead Letter Queue (DLQ) for manual inspection.
