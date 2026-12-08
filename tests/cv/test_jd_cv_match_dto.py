"""Serialization JdCvMatchDTO / pairs."""

from __future__ import annotations

from modules.cv.presentation.dtos.jd_cv_match import (
    PAIR_ORDER,
    JdCvMatchDTO,
    JdCvMatchPairDTO,
    JdCvMatchPairKey,
)


def test_pair_order_has_four_keys() -> None:
    assert len(PAIR_ORDER) == 4
    assert PAIR_ORDER == (
        JdCvMatchPairKey.DESCRIPTION_PROFILE,
        JdCvMatchPairKey.SKILLS_SKILLS,
        JdCvMatchPairKey.REQUIREMENTS_EXPERIENCE,
        JdCvMatchPairKey.REQUIREMENTS_PROJECT,
    )


def test_jd_match_dto_roundtrip_json() -> None:
    dto = JdCvMatchDTO(
        jd_id='jd-1',
        recruitment_session_id='sess-1',
        aggregate='mean',
        pair_count=2,
        score=0.75,
        pairs=[
            JdCvMatchPairDTO(
                pair=JdCvMatchPairKey.DESCRIPTION_PROFILE,
                similarity=0.8,
                included_in_aggregate=True,
                jd_content='JD desc',
                cv_content='CV profile',
                cv_chunk_index=0,
                cv_source_id=None,
            ),
            JdCvMatchPairDTO(
                pair=JdCvMatchPairKey.SKILLS_SKILLS,
                similarity=0.7,
                included_in_aggregate=True,
                jd_content='JD skills',
                cv_content='CV skills',
            ),
            JdCvMatchPairDTO(
                pair=JdCvMatchPairKey.REQUIREMENTS_EXPERIENCE,
                similarity=None,
                included_in_aggregate=False,
                jd_content='JD req',
                cv_content=None,
            ),
            JdCvMatchPairDTO(
                pair=JdCvMatchPairKey.REQUIREMENTS_PROJECT,
                similarity=None,
                included_in_aggregate=False,
                jd_content='JD req',
                cv_content=None,
            ),
        ],
    )
    data = dto.model_dump(mode='json')
    assert data['aggregate'] == 'mean'
    assert len(data['pairs']) == 4
    assert data['pairs'][0]['pair'] == 'description_profile'
    assert data['pairs'][2]['jd_content'] == data['pairs'][3]['jd_content'] == 'JD req'
    restored = JdCvMatchDTO.model_validate(data)
    assert restored.score == dto.score
    assert restored.pairs[1].cv_content == 'CV skills'