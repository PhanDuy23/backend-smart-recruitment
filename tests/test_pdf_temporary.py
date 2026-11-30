from datetime import UTC, datetime
from uuid import uuid4

import pymupdf
import pytest

from modules.recruitment_sessions.dtos import JdResponse
from modules.recruitment_sessions.pdf import generate_jd_pdf
from modules.recruitment_sessions.service import JdError


def example(**changes):
    data = dict(
        id=uuid4(),
        role='Lập trình viên Python',
        level='Middle',
        skills=['Thiết kế API', 'PostgreSQL'],
        description='Phát triển hệ thống tuyển dụng.',
        required_experience='Tối thiểu 2 năm kinh nghiệm.',
        min_experience_months=24,
        status='COMPLETED',
        created_by=uuid4(),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
        benefits='Bảo hiểm và nghỉ phép.',
        employment_type='FULL_TIME',
        work_mode='REMOTE',
        work_location=None,
        contact_email='jobs@example.com',
        contact_phone=None,
        application_instructions='Gửi hồ sơ qua email.',
        reason=None,
    )
    data.update(changes)
    return JdResponse(**data)


def test_vietnamese_pdf_and_content():
    result = generate_jd_pdf(example())
    assert result.startswith(b'%PDF')
    with pymupdf.open(stream=result, filetype='pdf') as pdf:
        content = ' '.join(p.get_text() for p in pdf)
        for expected in [
            'Lập trình viên Python',
            'Quyền lợi',
            'jobs@example.com',
            'Gửi hồ sơ qua email.',
            'Làm việc từ xa',
        ]:
            assert expected in content, (expected, content)
        assert pdf.page_count >= 1


def test_long_content_paginates():
    with pymupdf.open(
        stream=generate_jd_pdf(
            example(
                description='\n'.join(
                    'Mô tả công việc và trách nhiệm của lập trình viên.'
                    for _ in range(180)
                )
            )
        ),
        filetype='pdf',
    ) as pdf:
        assert len(pdf) > 1
        assert 'jobs@example.com' in ''.join(p.get_text() for p in pdf)


def test_unfinished_rejected():
    with pytest.raises(JdError) as error:
        generate_jd_pdf(example(status='PENDING_COMPLETION'))
    assert error.value.status == 409


def test_html_is_escaped():
    with pymupdf.open(
        stream=generate_jd_pdf(example(role='<b>Literal title</b>')), filetype='pdf'
    ) as pdf:
        assert '<b>Literal title</b>' in pdf[0].get_text()
