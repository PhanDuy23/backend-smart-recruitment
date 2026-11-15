from shared.utils.rfc_9457 import format_validation_detail


def test_format_validation_detail_single_field() -> None:
    detail = format_validation_detail(
        [
            {
                'type': 'enum',
                'loc': ('body', 'expand'),
                'msg': "Input should be 'summary' or 'full'",
                'input': 'all',
            },
        ],
    )
    assert detail == "expand: Input should be 'summary' or 'full'"


def test_format_validation_detail_multiple() -> None:
    detail = format_validation_detail(
        [
            {
                'type': 'missing',
                'loc': ('body', 'title'),
                'msg': 'Field required',
                'input': {},
            },
            {
                'type': 'int_parsing',
                'loc': ('query', 'page'),
                'msg': 'Input should be a valid integer',
                'input': 'x',
            },
        ],
    )
    assert detail == 'title: Field required; page: Input should be a valid integer'


def test_format_validation_detail_empty() -> None:
    assert format_validation_detail([]) == 'Invalid input.'