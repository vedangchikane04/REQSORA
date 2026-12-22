# AI & Embedding Provider Configuration Guide

REQSORA uses `AIProviderClient` (`backend/app/services/ai_provider_service.py`) and `EmbeddingService` (`backend/app/services/embedding_service.py`) so LLM and embedding providers remain backend-only, interchangeable, and resilient with retries and deterministic fallbacks.

---

## 1. Environment Variables (`backend/.env`)

```env
# AI_PROVIDER: gemini | openai | openai_compatible | deterministic
AI_PROVIDER=gemini
AI_TIMEOUT_SECONDS=45
AI_MAX_RETRIES=2
AI_MAX_OUTPUT_TOKENS=4096

# Google Gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
GEMINI_EMBEDDING_MODEL=text-embedding-004

# OpenAI
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small

# OpenAI-Compatible Endpoint (Azure OpenAI / vLLM / Ollama / LiteLLM)
OPENAI_COMPATIBLE_API_KEY=
OPENAI_COMPATIBLE_MODEL=
OPENAI_COMPATIBLE_BASE_URL=

# EMBEDDING_PROVIDER: auto | gemini | openai | local_hash
EMBEDDING_PROVIDER=auto

# VECTOR_SEARCH_BACKEND: auto | pgvector | cosine_python
VECTOR_SEARCH_BACKEND=auto
```

---

## 2. Fallback & Safety Guarantees
- **Offline / Unconfigured Fallback:** If `AI_PROVIDER=deterministic` OR the configured provider's API key is unset, REQSORA automatically falls back to deterministic heuristic analysis + `local_hash` embeddings so document ingestion, traceability correlation, drift checks, and 9-factor risk evaluation remain testable without external billing keys.
- **Structured JSON Validation:** Cloud LLM responses are parsed as structured JSON (`AIAnalysisRun` records model, latency/status, and errors) with retries on transient HTTP failures/rate limits.
- **Human Review Guardrail:** AI cannot edit `APPROVED` requirements or approve Change Requests. All generated requirements and links remain reviewable proposals.
