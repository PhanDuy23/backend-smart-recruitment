"""Generate an A4 JD PDF from saved, completed content only."""

from html import escape
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import quote
import pymupdf
from starlette.concurrency import run_in_threadpool
from modules.recruitment_sessions.dtos import JdResponse
from modules.recruitment_sessions.service import JdError

EMPLOYMENT = {
    'FULL_TIME': 'Toàn thời gian',
    'PART_TIME': 'Bán thời gian',
    'INTERNSHIP': 'Thực tập',
    'CONTRACT': 'Hợp đồng',
    'FREELANCE': 'Cộng tác tự do',
}
WORK_MODE = {'ONSITE': 'Tại văn phòng', 'HYBRID': 'Kết hợp', 'REMOTE': 'Từ xa'}


def paragraphs(value: str | None) -> str:
    lines = (value or '').splitlines()
    return (
        ''.join(
            '<p>' + escape(line.strip().lstrip('•*-').strip()) + '</p>'
            for line in lines
            if line.strip()
        )
        or '<p>Không cung cấp</p>'
    )


def generate_jd_pdf(
    jd: JdResponse,
    application_email: str | None = None,
    deadline: datetime | None = None,
    session_code: str | None = None,
) -> bytes:
    if jd.status != 'COMPLETED' and not (application_email and jd.status == 'APPROVED'):
        raise JdError(409, 'Chỉ xuất PDF khi JD đã hoàn thiện.')
    facts = [
        ('Cấp bậc', jd.level),
        (
            'Kinh nghiệm tối thiểu',
            f'{jd.min_experience_months} tháng'
            if jd.min_experience_months is not None
            else 'Chưa xác định',
        ),
        (
            'Loại hình công việc',
            EMPLOYMENT.get(jd.employment_type, jd.employment_type or ''),
        ),
        ('Hình thức làm việc', WORK_MODE.get(jd.work_mode, jd.work_mode or '')),
        (
            'Địa điểm',
            jd.work_location
            or ('Làm việc từ xa' if jd.work_mode == 'REMOTE' else 'Không cung cấp'),
        ),
    ]

    def fact_cell(pair):
        label, value = pair
        return (
            '<td style="width:240pt"><p class="fact-label">'
            + escape(label)
            + '</p><p class="fact-value">'
            + escape(value)
            + '</p></td>'
        )

    html = (
        '<html><body><p class="kicker">MÔ TẢ CÔNG VIỆC</p><h1>'
        + escape(jd.role)
        + '</h1><p class="subtitle">'
        + escape(jd.level)
        + ' &nbsp; &#183; &nbsp; Đã hoàn thiện</p>'
        + '<table style="width:500pt"><tr>'
        + fact_cell(facts[0])
        + fact_cell(facts[1])
        + '</tr><tr>'
        + fact_cell(facts[2])
        + fact_cell(facts[3])
        + '</tr></table>'
        + '<div class="location"><p class="fact-label">'
        + escape(facts[4][0])
        + '</p><p class="fact-value">'
        + escape(facts[4][1])
        + '</p></div>'
    )
    html += '<h2>1. Nhiệm vụ & trách nhiệm</h2>' + paragraphs(jd.description)
    html += (
        '<h2>2. Kỹ năng cần có</h2><ul>'
        + ''.join('<li>' + escape(skill) + '</li>' for skill in jd.skills)
        + '</ul>'
    )
    html += '<h2>3. Yêu cầu kinh nghiệm</h2>' + paragraphs(jd.required_experience)
    html += '<h2>4. Quyền lợi & đãi ngộ</h2>' + paragraphs(jd.benefits)
    html += (
        '<h2>5. Liên hệ & cách ứng tuyển</h2><p>Email liên hệ: '
        + escape(jd.contact_email or '')
        + '</p>'
    )
    if jd.contact_phone:
        html += '<p>Điện thoại: ' + escape(jd.contact_phone) + '</p>'
    if application_email:
        subject = f'Ứng tuyển [{session_code}] - {jd.role}'
        mailto = f'mailto:{application_email}?subject={quote(subject)}'
        html += '<p><b>Email nhận CV: ' + escape(application_email) + '</b></p>'
        html += (
            '<p><a href="'
            + escape(mailto, quote=True)
            + '">Ứng tuyển qua email</a> — đính kèm CV PDF hoặc DOCX.</p>'
        )
        if deadline:
            html += (
                '<p>Hạn nhận CV: '
                + deadline.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).strftime(
                    '%d/%m/%Y %H:%M'
                )
                + ' (giờ Việt Nam).</p>'
            )
        html += (
            '<p>Mã phiên: '
            + escape(session_code or '')
            + '. Gửi hồ sơ đến đúng email nhận CV ở trên.</p>'
        )
    html += paragraphs(jd.application_instructions) + '</body></html>'
    css = 'body{font-family:sans-serif;font-size:10pt;line-height:1.65;color:#354154}h1{font-size:23pt;line-height:1.3;margin:10pt 0 12pt;color:#26344c}h2{font-size:12pt;margin:20pt 0 9pt;page-break-after:avoid;color:#36455f}p{margin:5pt 0;orphans:3;widows:3}li{margin:5pt 0}table{border-top:1.5pt solid #34425a;margin-top:22pt;padding-top:12pt}td{padding:8pt 8pt 10pt 0;vertical-align:top}.fact-label{font-size:8pt;color:#929bab;margin-bottom:4pt}.fact-value{font-size:10pt;color:#536076}.location{border-bottom:.5pt solid #e0e5ed;padding:4pt 0 16pt}.subtitle{font-size:9pt;color:#8a95a5}.kicker{font-size:8pt;letter-spacing:1pt;color:#8c96a5}'

    story = pymupdf.Story(html=html, user_css=css)
    page = pymupdf.paper_rect('a4')
    body = page + (42, 44, -42, -42)

    def rectangle(number, filled):
        return page, body, None

    with story.write_with_links(rectangle) as document:
        document.set_metadata(
            {'title': jd.role, 'subject': 'Job Description', 'creator': 'SmartRecruit'}
        )
        for index, pdf_page in enumerate(document):
            pdf_page.insert_text(
                (page.width - 75, page.height - 20),
                f'{index + 1} / {len(document)}',
                fontsize=8,
                color=(0.5, 0.55, 0.6),
            )
        return document.tobytes(garbage=4, deflate=True)


async def export_jd(jd: JdResponse) -> bytes:
    return await run_in_threadpool(generate_jd_pdf, jd)


async def export_session_jd(
    jd: JdResponse, email: str, deadline: datetime | None, code: str | None
) -> bytes:
    return await run_in_threadpool(generate_jd_pdf, jd, email, deadline, code)
