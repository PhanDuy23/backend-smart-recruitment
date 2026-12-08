"""Unit tests cho jd_match.pairs (không DB)."""

from __future__ import annotations

from modules.ai.embed.persistence.entity.enums import EmbeddingType, JdEmbeddingType
from modules.cv.application.queries.list_cvs_criteria import JdCvMatchAggregate
from modules.cv.infrastructure.persistence.queries.jd_cv_match_pairs import (
    _Chunk,
    _JdSide,
    aggregate_from_pairs,
    build_pairs_for_cv,
    cosine_similarity,
)
from modules.cv.presentation.dtos.jd_cv_match import (
    PAIR_ORDER,
    JdCvMatchPairDTO,
    JdCvMatchPairKey,
)


def _unit_vec(x: float, y: float) -> list[float]:
    import math

    n = math.hypot(x, y)
    return [x / n, y / n]


def test_cosine_identical_vectors() -> None:
    v = _unit_vec(1.0, 0.0)
    assert cosine_similarity(v, v) == 1.0


def test_build_pairs_four_items_fixed_order() -> None:
    jd_desc = _JdSide('JD desc text', _unit_vec(1.0, 0.0))
    jd_skills = _JdSide('JD skills', _unit_vec(0.0, 1.0))
    jd_req = _JdSide('JD req', _unit_vec(1.0, 1.0))
    jd_by = {
        JdEmbeddingType.DESCRIPTION: jd_desc,
        JdEmbeddingType.SKILLS: jd_skills,
        JdEmbeddingType.REQUIREMENTS: jd_req,
    }
    cv_by = {
        EmbeddingType.PROFILE: [
            _Chunk(0, 'CV profile', _unit_vec(1.0, 0.0), None),
        ],
        EmbeddingType.SKILLS: [
            _Chunk(0, 'CV skills', _unit_vec(0.0, 1.0), None),
        ],
        EmbeddingType.EXPERIENCE: [
            _Chunk(0, 'CV exp 0', _unit_vec(0.2, 0.8), {'source_id': 'we-0'}),
            _Chunk(1, 'CV exp 1', _unit_vec(0.9, 0.1), {'source_id': 'we-1'}),
        ],
        EmbeddingType.PROJECT: [
            _Chunk(0, 'CV proj', _unit_vec(0.7, 0.7), {'source_id': 'p-0'}),
        ],
    }
    pairs = build_pairs_for_cv(jd_by, cv_by)
    assert len(pairs) == 4
    assert [p.pair for p in pairs] == list(PAIR_ORDER)
    assert pairs[0].jd_content == 'JD desc text'
    assert pairs[0].cv_content == 'CV profile'
    assert pairs[0].similarity is not None and pairs[0].included_in_aggregate
    assert pairs[2].cv_content == 'CV exp 0'
    assert pairs[2].cv_chunk_index == 0
    assert pairs[2].cv_source_id == 'we-0'
    assert pairs[3].jd_content == 'JD req'
    assert pairs[2].jd_content == pairs[3].jd_content == 'JD req'


def test_aggregate_mean_from_pairs() -> None:
    jd_by = {
        JdEmbeddingType.DESCRIPTION: _JdSide('d', _unit_vec(1, 0)),
        JdEmbeddingType.SKILLS: _JdSide('s', _unit_vec(0, 1)),
        JdEmbeddingType.REQUIREMENTS: _JdSide('r', _unit_vec(1, 1)),
    }
    cv_by = {
        EmbeddingType.PROFILE: [_Chunk(0, 'p', _unit_vec(1, 0), None)],
        EmbeddingType.SKILLS: [_Chunk(0, 'sk', _unit_vec(0, 1), None)],
    }
    pairs = build_pairs_for_cv(jd_by, cv_by)
    count, score = aggregate_from_pairs(pairs, JdCvMatchAggregate.MEAN)
    assert count == 2
    assert score == 1.0


def test_missing_cv_vectors_excluded_from_aggregate() -> None:
    jd_by = {
        JdEmbeddingType.DESCRIPTION: _JdSide('only-jd', _unit_vec(1.0, 0.0)),
    }
    pairs = build_pairs_for_cv(jd_by, {})
    assert len(pairs) == 4
    assert pairs[0].jd_content == 'only-jd'
    assert pairs[0].cv_content is None
    assert pairs[0].similarity is None
    assert not pairs[0].included_in_aggregate
    count, score = aggregate_from_pairs(pairs, JdCvMatchAggregate.MEAN)
    assert count == 0
    assert score is None


def test_jd_content_without_embedding_still_returned() -> None:
    jd_by = {
        JdEmbeddingType.REQUIREMENTS: _JdSide('req text only', None),
    }
    cv_by = {
        EmbeddingType.EXPERIENCE: [
            _Chunk(0, 'exp', _unit_vec(1.0, 0.0), None),
        ],
    }
    pairs = build_pairs_for_cv(jd_by, cv_by)
    req_exp = pairs[2]
    assert req_exp.jd_content == 'req text only'
    assert req_exp.cv_content is None
    assert req_exp.similarity is None
    assert not req_exp.included_in_aggregate


def test_aggregate_sum_mode() -> None:
    pairs = [
        JdCvMatchPairDTO(
            pair=JdCvMatchPairKey.DESCRIPTION_PROFILE,
            similarity=0.5,
            included_in_aggregate=True,
        ),
        JdCvMatchPairDTO(
            pair=JdCvMatchPairKey.SKILLS_SKILLS,
            similarity=0.3,
            included_in_aggregate=True,
        ),
    ]
    count, score = aggregate_from_pairs(pairs, JdCvMatchAggregate.SUM)
    assert count == 2
    assert score == 0.8