"""Extract basic CV sections using explicit headings, without inferring missing data."""

import re

MIN_NAME_WORDS = 2
MAX_NAME_WORDS = 5

SECTION_NAMES = {
    'project': {'projects', 'project', 'personal projects', 'dự án', 'dự án cá nhân'},
    'educations': {'education', 'educations', 'academic background', 'học vấn', 'đào tạo'},
    'certificate': {'certificates', 'certifications', 'certificate', 'chứng chỉ'},
    'work_experiences': {
        'experience',
        'work experience',
        'professional experience',
        'employment history',
        'kinh nghiệm',
        'kinh nghiệm làm việc',
        'quá trình công tác',
    },
    'other': {
        'summary',
        'profile',
        'about me',
        'skills',
        'technical skills',
        'languages',
        'interests',
        'references',
        'achievements',
        'key achievements',
        'contact',
        'objective',
        'kỹ năng',
        'ngoại ngữ',
        'giới thiệu',
        'mục tiêu',
        'thông tin cá nhân',
    },
}


def section_name(line: str) -> str | None:
    normalized = line.strip().rstrip(':').casefold()
    return next(
        (key for key, names in SECTION_NAMES.items() if normalized in names), None
    )


def extract_full_name(text: str) -> str | None:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:10]:
        match = re.match(
            r'^(?:họ\s*(?:và\s*)?tên|full name|name)\s*:\s*(.+)$', line, re.IGNORECASE
        )
        if match:
            return match.group(1).strip()
    if not lines:
        return None
    # Conservative fallback: the first line is commonly the candidate's name.
    first = lines[0]
    words = first.split()
    if (
        MIN_NAME_WORDS <= len(words) <= MAX_NAME_WORDS
        and section_name(first) is None
        and all(word.replace('-', '').replace("'", '').isalpha() for word in words)
        and all(word[0].isupper() for word in words)
        and first.casefold()
        not in {'curriculum vitae', 'software engineer', 'data engineer'}
    ):
        return first
    return None


def extract_basic_sections(text: str) -> dict[str, list[str]]:
    """Keep section text as evidence; do not guess schools, dates or credentials."""
    sections: dict[str, list[str]] = {
        'project': [],
        'educations': [],
        'certificate': [],
        'work_experiences': [],
    }
    current: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if current in sections and buffer:
            sections[current].append('\n'.join(buffer))
        buffer.clear()

    for line in text.splitlines():
        heading = section_name(line)
        if heading:
            flush()
            current = heading
        elif line.strip() and current in sections:
            buffer.append(line.strip())
    flush()
    return sections
