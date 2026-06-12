import json
import boto3
from app.core.config import get_settings

_DIM = 1024


def _client():
    s = get_settings()
    return boto3.Session(region_name=s.BEDROCK_EMBED_REGION).client("bedrock-runtime")


def embed_text(text: str) -> list[float]:
    """One Titan v2 embedding (1024-dim, normalized)."""
    s = get_settings()
    body = json.dumps({"inputText": text[:8000], "dimensions": _DIM, "normalize": True})
    resp = _client().invoke_model(modelId=s.BEDROCK_EMBED_MODEL_ID, body=body)
    return json.loads(resp["body"].read())["embedding"]


def embed_batch(texts: list[str]) -> list[list[float]]:
    # Titan v2 has no batch endpoint; call per-text (chunk counts are small per meeting)
    return [embed_text(t) for t in texts]


def chunk_text(text: str, target_chars: int = 1200, overlap: int = 150) -> list[str]:
    """Split on line boundaries into ~target_chars chunks with small overlap."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    chunks: list[str] = []
    cur: list[str] = []
    size = 0
    for ln in lines:
        cur.append(ln)
        size += len(ln) + 1
        if size >= target_chars:
            chunks.append("\n".join(cur))
            # carry overlap: keep trailing lines up to `overlap` chars
            keep, ksize = [], 0
            for back in reversed(cur):
                if ksize >= overlap:
                    break
                keep.insert(0, back)
                ksize += len(back) + 1
            cur, size = keep, ksize
    if cur:
        chunks.append("\n".join(cur))
    return chunks or ([text.strip()] if text.strip() else [])
