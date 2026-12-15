"""Field group metadata for extraction accuracy dashboards."""

from __future__ import annotations

from typing import Literal

MetricKind = Literal[
    'exact',
    'date',
    'int_exact',
    'int_tolerance',
    'entity_field',
]

FieldSpec = tuple[str, str, str, MetricKind, int | None]

# (path.section, field_key, display_label, metric_kind, tolerance_months)
IDENTITY_CONTACT: tuple[FieldSpec, ...] = (
    ('candidate', 'full_name', 'Họ tên', 'exact', None),
    ('candidate', 'email', 'Email', 'exact', None),
    ('candidate', 'phone_number', 'Số điện thoại', 'exact', None),
    ('candidate', 'linked_in_url', 'LinkedIn', 'exact', None),
    ('candidate', 'github_url', 'GitHub', 'exact', None),
    ('candidate', 'portfolio_url', 'Portfolio', 'exact', None),
)

EXPERIENCE_TIME: tuple[FieldSpec, ...] = (
    ('cv', 'total_months_of_experience', 'Tổng tháng KN', 'int_tolerance', 2),
    ('cv', 'level', 'Cấp bậc', 'exact', None),
)

WORK_ENTITY_FIELDS: tuple[tuple[str, str, MetricKind], ...] = (
    ('company_name', 'Tên công ty', 'exact'),
    ('position', 'Vị trí', 'exact'),
    ('start_date', 'Ngày bắt đầu', 'date'),
    ('end_date', 'Ngày kết thúc', 'date'),
)

LIST_SECTIONS: tuple[tuple[str, str], ...] = (
    ('skills', 'Kỹ năng'),
    ('projects', 'Dự án'),
    ('certificates', 'Chứng chỉ'),
    ('educations', 'Học vấn'),
    ('languages', 'Ngôn ngữ'),
)

FIELD_GROUP_LABELS = {
    'identity_contact': 'Định danh & liên hệ',
    'experience_time': 'Kinh nghiệm & thời gian',
    'skills_education_cert_lang': 'Kỹ năng, học vấn, chứng chỉ, ngôn ngữ',
}


def field_id(section: str, field: str) -> str:
    return f'{section}.{field}'