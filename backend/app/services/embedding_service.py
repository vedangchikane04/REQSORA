import hashlib
import math
import re
from dataclasses import dataclass

import httpx

from app.core.config import Settings, get_settings

TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


@dataclass
class EmbeddingResult:
    vectors: list[list[float]]
    provider: str
    model: str
    dimensions: int


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def local_hash_embedding(text: str, dims: int = 128) -> list[float]:
    """Deterministic feature-hashing embedding fallback when external API keys are absent."""
    vec = [0.0] * dims
    tokens = TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec
    for tok in tokens:
        h = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(h[:4], "big") % dims
        sign = 1.0 if (h[4] % 2 == 0) else -1.0
        vec[idx] += sign
        # Also add character 3-grams for partial/fuzzy matching
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                gram = tok[i : i + 3]
                gh = hashlib.md5(gram.encode("utf-8")).digest()
                gidx = int.from_bytes(gh[:2], "big") % dims
                vec[gidx] += 0.35
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


class EmbeddingService:
    """Configurable embedding provider supporting Gemini, OpenAI, and deterministic local fallback."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_provider(self) -> str:
        configured = (self.settings.EMBEDDING_PROVIDER or "auto").strip().lower()
        if configured == "gemini" and self.settings.GEMINI_API_KEY:
            return "gemini"
        if configured == "openai" and self.settings.OPENAI_API_KEY:
            return "openai"
        if configured == "local_hash":
            return "local_hash"
        if configured == "auto":
            if self.settings.GEMINI_API_KEY:
                return "gemini"
            if self.settings.OPENAI_API_KEY:
                return "openai"
        return "local_hash"

    def embed_texts(self, texts: list[str]) -> EmbeddingResult:
        if not texts:
            return EmbeddingResult(vectors=[], provider="none", model="none", dimensions=0)

        provider = self.resolve_provider()
        if provider == "gemini":
            try:
                return self._embed_gemini(texts)
            except Exception:
                # Fall back to deterministic hash embeddings only if remote fails? No — wait:
                # Raise if explicitly set to gemini, or let pipeline handle? Actually raising on
                # explicit provider error preserves honesty; in 'auto' we can still raise or fallback.
                if (self.settings.EMBEDDING_PROVIDER or "auto").lower() == "gemini":
                    raise
        elif provider == "openai":
            try:
                return self._embed_openai(texts)
            except Exception:
                if (self.settings.EMBEDDING_PROVIDER or "auto").lower() == "openai":
                    raise

        vectors = [local_hash_embedding(t, dims=128) for t in texts]
        return EmbeddingResult(
            vectors=vectors,
            provider="local_hash",
            model="sha256-feature-hash-128",
            dimensions=128,
        )

    def _embed_gemini(self, texts: list[str]) -> EmbeddingResult:
        api_key = (self.settings.GEMINI_API_KEY or "").strip()
        model = self.settings.GEMINI_EMBEDDING_MODEL
        base = self.settings.GEMINI_API_BASE_URL.rstrip("/")
        vectors: list[list[float]] = []
        with httpx.Client(timeout=float(self.settings.AI_TIMEOUT_SECONDS)) as client:
            for txt in texts:
                resp = client.post(
                    f"{base}/models/{model}:embedContent",
                    params={"key": api_key},
                    json={"model": f"models/{model}", "content": {"parts": [{"text": txt[:8000]}]}},
                )
                resp.raise_for_status()
                values = resp.json()["embedding"]["values"]
                vectors.append([float(v) for v in values])
        dims = len(vectors[0]) if vectors else 0
        return EmbeddingResult(vectors=vectors, provider="gemini", model=model, dimensions=dims)

    def _embed_openai(self, texts: list[str]) -> EmbeddingResult:
        api_key = (self.settings.OPENAI_API_KEY or "").strip()
        model = self.settings.OPENAI_EMBEDDING_MODEL
        base = self.settings.OPENAI_API_BASE_URL.rstrip("/")
        with httpx.Client(timeout=float(self.settings.AI_TIMEOUT_SECONDS)) as client:
            resp = client.post(
                f"{base}/embeddings",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model, "input": [t[:8000] for t in texts]},
            )
            resp.raise_for_status()
            data = resp.json()["data"]
        vectors = [[float(v) for v in item["embedding"]] for item in data]
        dims = len(vectors[0]) if vectors else 0
        return EmbeddingResult(vectors=vectors, provider="openai", model=model, dimensions=dims)
