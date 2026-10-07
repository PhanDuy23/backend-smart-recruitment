import re


def extract_phone(text: str) -> str | None:
    """Tìm số điện thoại đầu tiên và giữ nguyên cách viết trong CV."""
    # Nhận số Việt Nam và số Bắc Mỹ có mã vùng trong ngoặc hoặc chia nhóm.
    # Chỉ cho phép khoảng trắng ngang để không ghép số ở hai dòng khác nhau.
    separator = r'[ \t.\-]?'
    vietnam = rf'(?:\+84|0)(?:{separator}\d){{9}}'
    north_america = (
        r'(?:\+?1[ \t.\-]?)?'
        r'(?:\(\d{3}\)[ \t.\-]?|\d{3}[ \t.\-])'
        r'\d{3}[ \t.\-]\d{4}'
    )
    # Ranh giới giúp tránh lấy một phần của chuỗi số hoặc mã định danh dài.
    pattern = rf'(?<![\w+])(?:{vietnam}|{north_america})(?!\w)'

    match = re.search(pattern, text)

    if match:
        return match.group()

    return None
