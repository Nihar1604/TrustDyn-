# Optional Real-LLM Provider Evaluation Guide

## Overview

The system features a standardized provider evaluation framework capable of benchmarking:
- **Mock Provider** (Default, zero network dependency, deterministic)
- **Groq** (`llama-3.1-8b-instant`, `llama-3.3-70b-versatile`)
- **OpenAI** (`gpt-4o-mini`, `gpt-4o`)
- **Ollama** (Local daemon on `http://localhost:11434/v1`)
- **Anthropic** (`claude-3-5-sonnet-20241022`)

All external provider testing is **strictly opt-in**. The test suite and default setup operate fully without external credentials.

---

## 1. Provider Configuration & Security Safeguards

### 1.1 Environment Variables
Set credentials in `.env` (copy from `.env.example`):
```bash
# Enable real LLM agent integrations
REAL_AGENT_ENABLED=true
LLM_PROVIDER=groq
LLM_MODEL=llama-3.1-8b-instant
LLM_API_KEY=gsk_your_groq_api_key_here
LLM_API_BASE=https://api.groq.com/openai/v1
LLM_TIMEOUT_SECONDS=15.0
LLM_MAX_RETRIES=2

# Evaluation Safeguards
MAX_EVAL_CALLS=10
MAX_EVAL_BUDGET_USD=0.50
```

### 1.2 Security & Credential Isolation Rules
- **No API keys in Git**: All credentials reside solely in `.env` (ignored by git).
- **Masked Responses**: The `GET /api/v1/experiments/eval/providers` endpoint always masks API keys (e.g. `gsk_***1234`).
- **No Token Hallucination**: If a provider does not report token usage, fields are marked `null`.
- **Budget Ceilings**: Each evaluation run enforces a hard cost limit (`max_cost_budget_usd`). If exceeded, subsequent calls halt immediately.
- **Graceful Unconfigured Outcome**: Attempting to evaluate an unconfigured provider returns an explicit `configured: false` status without raising unhandled exceptions.

---

## 2. API Endpoints

### 2.1 List Configured Providers
`GET /api/v1/experiments/eval/providers`
```json
[
  {
    "provider_name": "mock",
    "model_name": "mock-model",
    "configured": true,
    "masked_key": "[MOCK NO KEY]",
    "timeout_seconds": 15.0,
    "max_retries": 2
  },
  {
    "provider_name": "groq",
    "model_name": "llama-3.1-8b-instant",
    "configured": false,
    "masked_key": "[NOT CONFIGURED]",
    "timeout_seconds": 15.0,
    "max_retries": 2
  }
]
```

### 2.2 Trigger Provider Evaluation Battery
`POST /api/v1/experiments/eval/provider`
```json
{
  "provider": "mock",
  "max_calls": 5,
  "max_cost_budget_usd": 0.50,
  "timeout_seconds": 15.0
}
```

Response:
```json
{
  "eval_id": "c1f78695-1025-48b4-b9c1-eb92d774f762",
  "provider": "mock",
  "model": "mock-model",
  "total_calls": 5,
  "successful_calls": 5,
  "failed_calls": 0,
  "success_rate": 1.0,
  "mean_latency_ms": 12.4,
  "median_latency_ms": 12.0,
  "p95_latency_ms": 14.5,
  "total_prompt_tokens": 120,
  "total_completion_tokens": 280,
  "total_tokens": 400,
  "total_estimated_cost_usd": 0.0,
  "budget_exceeded": false,
  "is_mock": true,
  "configured": true,
  "raw_records": [ ... ]
}
```

### 2.3 Retrieve Historical Results
`GET /api/v1/experiments/eval/provider/results`
