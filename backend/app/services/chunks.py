import uuid
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.agents.embeddings import chunk_text, embed_batch, embed_text
from app.db.models import Transcript, TranscriptChunk


def embed_transcript(db: Session, transcript: Transcript) -> int:
    """Chunk + embed a transcript's raw text; replace any existing chunks."""
    db.query(TranscriptChunk).filter(
        TranscriptChunk.transcript_id == transcript.id).delete()
    pieces = chunk_text(transcript.raw_text)
    if not pieces:
        return 0
    vectors = embed_batch(pieces)
    for i, (piece, vec) in enumerate(zip(pieces, vectors)):
        db.add(TranscriptChunk(transcript_id=transcript.id, chunk_idx=i, text=piece,
                               embedding=vec, meta={"subject": transcript.meeting_subject}))
    return len(pieces)


def search_chunks(db: Session, query: str, transcript_ids: list[uuid.UUID],
                  limit: int = 8) -> list[dict]:
    """Cosine-distance search over chunks belonging to the given transcripts."""
    if not transcript_ids:
        return []
    qvec = embed_text(query)
    rows = db.execute(
        select(TranscriptChunk, Transcript)
        .join(Transcript, Transcript.id == TranscriptChunk.transcript_id)
        .where(TranscriptChunk.transcript_id.in_(transcript_ids))
        .order_by(TranscriptChunk.embedding.cosine_distance(qvec))
        .limit(limit)
    ).all()
    return [{
        "transcriptId": str(ch.transcript_id), "chunkIdx": ch.chunk_idx,
        "text": ch.text, "subject": tr.meeting_subject,
        "meetingDate": tr.meeting_date.isoformat(),
    } for ch, tr in rows]
