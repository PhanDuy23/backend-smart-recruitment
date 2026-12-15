"""Load JD/CV embedding rows and build jd_match.pairs (4 cặp + content)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from typing import Literal

from sqlalchemy import select
from sqlactive import execute

from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType, JdEmbeddingType
from modules.ai.embed.persistence.entity.jd_embedding_model import JdEmbeddingModel
from modules.cv.application.queries.list_cvs_criteria import JdCvMatchAggregate
from modules.cv.presentation.dtos.jd_cv_match import (
    PAIR_ORDER,
    JdCvMatchDTO,
    JdCvMatchPairDTO,
    JdCvMatchPairKey,
)


@dataclass(frozen=True, slots=True)
class _Chunk:
    chunk_index: int
    content: str
    embedding: list[float]
    metadata: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class _JdSide:
    content: str | None
    embedding: list[float] | None


def cosine_similarity(left: list[float], right: list[float]) -> float:
    """Match pgvector cosine: sim = 1 - cosine_distance (unit vectors)."""
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm_l = sum(a * a for a in left) ** 0.5
    norm_r = sum(b * b for b in right) ** 0.5
    if norm_l == 0.0 or norm_r == 0.0:
        return 0.0
    return dot / (norm_l * norm_r)


def _metadata_source_id(metadata: dict[str, Any] | None) -> str | None:
    if not metadata:
        return None
    raw = metadata.get('source_id')
    if raw is None:
        return None
    return str(raw)


def _chunk_at_zero(chunks: list[_Chunk]) -> _Chunk | None:
    for chunk in chunks:
        if chunk.chunk_index == 0:
            return chunk
    return chunks[0] if len(chunks) == 1 else None


def _best_chunk(jd: _JdSide, chunks: list[_Chunk]) -> tuple[float | None, str | None, int | None, str | None]:
    if jd.embedding is None or not chunks:
        return None, None, None, None
    best_sim = -1.0
    best: _Chunk | None = None
    for chunk in chunks:
        sim = cosine_similarity(jd.embedding, chunk.embedding)
        if sim > best_sim:
            best_sim = sim
            best = chunk
    if best is None:
        return None, None, None, None
    return best_sim, best.content, best.chunk_index, _metadata_source_id(best.metadata)


def _pair_one_to_one(
    key: JdCvMatchPairKey,
    jd: _JdSide,
    cv_chunks: list[_Chunk],
) -> JdCvMatchPairDTO:
    cv = _chunk_at_zero(cv_chunks)
    jd_content = jd.content
    cv_content = cv.content if cv else None
    similarity: float | None = None
    if jd.embedding is not None and cv is not None:
        similarity = cosine_similarity(jd.embedding, cv.embedding)
    included = similarity is not None
    return JdCvMatchPairDTO(
        pair=key,
        similarity=similarity,
        included_in_aggregate=included,
        jd_content=jd_content,
        cv_content=cv_content,
        cv_chunk_index=cv.chunk_index if cv else None,
        cv_source_id=_metadata_source_id(cv.metadata) if cv else None,
    )


def _pair_max_requirements(
    key: JdCvMatchPairKey,
    jd: _JdSide,
    cv_chunks: list[_Chunk],
) -> JdCvMatchPairDTO:
    similarity, cv_content, chunk_index, source_id = _best_chunk(jd, cv_chunks)
    included = similarity is not None
    return JdCvMatchPairDTO(
        pair=key,
        similarity=similarity,
        included_in_aggregate=included,
        jd_content=jd.content,
        cv_content=cv_content,
        cv_chunk_index=chunk_index,
        cv_source_id=source_id,
    )


def build_pairs_for_cv(
    jd_by_type: dict[JdEmbeddingType, _JdSide],
    cv_by_type: dict[EmbeddingType, list[_Chunk]],
) -> list[JdCvMatchPairDTO]:
    desc_jd = jd_by_type.get(JdEmbeddingType.DESCRIPTION, _JdSide(None, None))
    skills_jd = jd_by_type.get(JdEmbeddingType.SKILLS, _JdSide(None, None))
    req_jd = jd_by_type.get(JdEmbeddingType.REQUIREMENTS, _JdSide(None, None))

    built = {
        JdCvMatchPairKey.DESCRIPTION_PROFILE: _pair_one_to_one(
            JdCvMatchPairKey.DESCRIPTION_PROFILE,
            desc_jd,
            cv_by_type.get(EmbeddingType.PROFILE, []),
        ),
        JdCvMatchPairKey.SKILLS_SKILLS: _pair_one_to_one(
            JdCvMatchPairKey.SKILLS_SKILLS,
            skills_jd,
            cv_by_type.get(EmbeddingType.SKILLS, []),
        ),
        JdCvMatchPairKey.REQUIREMENTS_EXPERIENCE: _pair_max_requirements(
            JdCvMatchPairKey.REQUIREMENTS_EXPERIENCE,
            req_jd,
            cv_by_type.get(EmbeddingType.EXPERIENCE, []),
        ),
        JdCvMatchPairKey.REQUIREMENTS_PROJECT: _pair_max_requirements(
            JdCvMatchPairKey.REQUIREMENTS_PROJECT,
            req_jd,
            cv_by_type.get(EmbeddingType.PROJECT, []),
        ),
    }
    return [built[key] for key in PAIR_ORDER]


def aggregate_from_pairs(
    pairs: list[JdCvMatchPairDTO],
    mode: JdCvMatchAggregate,
) -> tuple[int, float | None]:
    sims = [p.similarity for p in pairs if p.included_in_aggregate and p.similarity is not None]
    pair_count = len(sims)
    if pair_count == 0:
        return 0, None
    total = sum(sims)
    if mode == JdCvMatchAggregate.SUM:
        return pair_count, total
    return pair_count, total / pair_count


async def fetch_jd_sides(session, jd_id: UUID) -> dict[JdEmbeddingType, _JdSide]:
    stmt = select(JdEmbeddingModel).where(
        JdEmbeddingModel.jd_id == jd_id,
        JdEmbeddingModel.chunk_index == 0,
        JdEmbeddingModel.embedding_type.in_(
            (
                JdEmbeddingType.DESCRIPTION,
                JdEmbeddingType.SKILLS,
                JdEmbeddingType.REQUIREMENTS,
            )
        ),
    )
    result = await execute(session, stmt)
    out: dict[JdEmbeddingType, _JdSide] = {}
    for row in result.scalars().all():
        emb = list(row.embedding) if row.embedding is not None else None
        out[row.embedding_type] = _JdSide(content=row.content, embedding=emb)
    return out


async def fetch_cv_chunks_by_cv(
    session,
    cv_ids: list[UUID],
) -> dict[UUID, dict[EmbeddingType, list[_Chunk]]]:
    if not cv_ids:
        return {}
    stmt = select(CvEmbeddingModel).where(
        CvEmbeddingModel.cv_id.in_(cv_ids),
        CvEmbeddingModel.embedding_type.in_(
            (
                EmbeddingType.PROFILE,
                EmbeddingType.SKILLS,
                EmbeddingType.EXPERIENCE,
                EmbeddingType.PROJECT,
            )
        ),
    )
    result = await execute(session, stmt)
    grouped: dict[UUID, dict[EmbeddingType, list[_Chunk]]] = {cid: {} for cid in cv_ids}
    for row in result.scalars().all():
        emb = list(row.embedding)
        chunk = _Chunk(
            chunk_index=row.chunk_index,
            content=row.content,
            embedding=emb,
            metadata=row.metadata_,
        )
        by_type = grouped.setdefault(row.cv_id, {})
        by_type.setdefault(row.embedding_type, []).append(chunk)
    return grouped


async def build_jd_match_by_cv_id(
    session,
    *,
    jd_id: UUID,
    recruitment_session_id: UUID,
    cv_ids: list[UUID],
    aggregate: JdCvMatchAggregate,
    sort_scores: dict[UUID, tuple[float | None, int]] | None = None,
) -> dict[UUID, JdCvMatchDTO]:
    """sort_scores: cv_id -> (score, pair_count) from SQL sort (giữ thứ tự sort)."""
    if not cv_ids:
        return {}

    jd_by_type = await fetch_jd_sides(session, jd_id)
    cv_grouped = await fetch_cv_chunks_by_cv(session, cv_ids)

    out: dict[UUID, JdCvMatchDTO] = {}
    agg_label: Literal['mean', 'sum'] = aggregate.value  # type: ignore[assignment]
    for cv_id in cv_ids:
        pairs = build_pairs_for_cv(jd_by_type, cv_grouped.get(cv_id, {}))
        if sort_scores is not None and cv_id in sort_scores:
            score_val, pair_count = sort_scores[cv_id]
        else:
            pair_count, score_val = aggregate_from_pairs(pairs, aggregate)
        out[cv_id] = JdCvMatchDTO(
            jd_id=str(jd_id),
            recruitment_session_id=str(recruitment_session_id),
            aggregate=agg_label,
            pair_count=pair_count,
            score=float(score_val) if score_val is not None else None,
            pairs=pairs,
        )
    return out