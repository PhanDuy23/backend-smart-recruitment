"""Preview parsed CV text and extraction results without starting the API."""

# CLI output is intentional.
# ruff: noqa: T201, E402 -- bootstrap src path before application imports

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from dishka import make_async_container

from core.config import settings
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.di import provider
from modules.ai.extract.domain.exceptions import ExtractionError


async def main() -> int:
    parser = argparse.ArgumentParser(
        description='Trích xuất CV PDF/DOCX/ảnh bằng text parser hoặc OCR.'
    )
    parser.add_argument(
        'file_path',
        nargs='?',
        type=Path,
        default=PROJECT_ROOT / 'tests/fixtures/cv/Sample CV.docx',
    )
    parser.add_argument('--raw-text', action='store_true')
    parser.add_argument(
        '--debug', action='store_true', help='Show output validation diagnostics.'
    )
    parser.add_argument(
        '--parse-only', action='store_true', help='Print text without calling Gemini.'
    )
    args = parser.parse_args()
    container = make_async_container(provider)
    try:
        handler = await container.get(ExtractCVHandler)
        parsed = await handler.parse_document(args.file_path)
        if not parsed:
            print(f'Parse failed: {parsed.unwrap_error()}', file=sys.stderr)
            return 1
        document = parsed.unwrap_value()
        text = document.text
        if args.raw_text or args.parse_only:
            print('=== RAW TEXT ===', flush=True)
            print(text, flush=True)
        if document.needs_review:
            print(
                'OCR requires HR text review; Gemini was not called.', file=sys.stderr
            )
            if args.debug:
                print(
                    json.dumps(document.ocr_report, ensure_ascii=False, indent=2),
                    file=sys.stderr,
                )
            return 2
        if args.parse_only:
            return 0
        print(
            f'Extracting with Gemini ({settings.extraction.model})...',
            flush=True,
        )
        result = await handler.extract_text(text)
        if not result:
            error = result.unwrap_error()
            message = (
                str(error)
                if isinstance(error, ExtractionError)
                else 'Extraction failed.'
            )
            print(f'{type(error).__name__}: {message}', file=sys.stderr)
            if args.debug:
                diagnostics = getattr(error, 'diagnostics', None)
                if diagnostics:
                    print('=== VALIDATION ERRORS ===', file=sys.stderr)
                    print(
                        json.dumps(diagnostics, ensure_ascii=False, indent=2),
                        file=sys.stderr,
                    )
            return 1
        profile = result.unwrap_value()
        output = asdict(profile)
        output.pop('extracted_text', None)
        print('=== PROFILE ===')
        print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
        return 0
    finally:
        await container.close()


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))
