from modules.cv.application.services.tech_major_match import is_tech_field_of_study


def test_ky_su_khoa_hoc_may_tinh_is_tech():
    assert is_tech_field_of_study('Kỹ sư Khoa học máy tính', 'bachelor') is True


def test_exact_english_major():
    assert is_tech_field_of_study('Computer Science', None) is True


def test_unrelated_major():
    assert is_tech_field_of_study('Kế toán', 'bachelor') is False