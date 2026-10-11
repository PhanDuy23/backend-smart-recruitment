"""Run the Phase 1 extraction pipeline without starting the API server."""

# CLI output is intentional.
# ruff: noqa: T201

import argparse
import asyncio
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from dishka import make_async_container

from modules.ai.extract.application.extract_cv import (
    ExtractCVCommand,
    ExtractCVHandler,
)
from modules.ai.extract.di import provider


async def main() -> None:
    parser = argparse.ArgumentParser(description='Trích xuất thông tin CV PDF/DOCX.')
    parser.add_argument(
        'file_path',
        nargs='?',
        type=Path,
        default=PROJECT_ROOT / 'tests/fixtures/cv/Sample CV.docx',
    )
    parser.add_argument('--raw-text', action='store_true')
    args = parser.parse_args()
    container = make_async_container(provider)
    try:
        handler = await container.get(ExtractCVHandler)
        result = await handler.handle(ExtractCVCommand(file_path=args.file_path))
        if not result:
            raise result.unwrap_error()
        profile = result.unwrap_value()
        if args.raw_text:
            print('=== RAW TEXT ===')
            print(profile.extracted_text)
            print('=== PROFILE ===')
        output = {
            'full_name': profile.candidate.full_name,
            'email': profile.candidate.email,
            'phone_number': profile.candidate.phone_number,
            'skills': [item.skill.name for item in profile.skills if item.skill],
            'projects': [item.description for item in profile.projects],
            'educations': [item.description for item in profile.educations],
            'certificates': [item.description for item in profile.certificates],
            'work_experiences': [
                item.description for item in profile.work_experiences
            ],
        }
        print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
    finally:
        await container.close()


if __name__ == '__main__':
    asyncio.run(main())
