"""Lazy local CPU inference, shared by the application's OCR service."""

from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import TYPE_CHECKING, Any

from core.config import OcrConfig
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionUnavailableError,
)
from modules.ai.senocr.safety import repeated_suffix

if TYPE_CHECKING:
    from PIL.Image import Image
    from torch import Tensor

MODEL_ID = 'VietAlphaLabs/SenOCR-Vi'
MODEL_REVISION = '9c52e6f53ef85434be57f51a8993d7facf12c2f6'


def _validate_manifest(folder: Path) -> None:
    manifest = json.loads(
        (folder / 'download-manifest.json').read_text(encoding='utf-8')
    )
    if (
        manifest.get('repo_id') != MODEL_ID
        or manifest.get('revision') != MODEL_REVISION
    ):
        message = 'Unexpected checkpoint'
        raise ValueError(message)


class SenOcrRuntime:
    def __init__(self, config: OcrConfig) -> None:
        self.config = config
        self._lock = Lock()
        self._model: Any = None
        self._processor: Any = None

    def _load(self) -> None:
        if self._model is not None:
            return
        folder = Path(self.config.model_dir)
        if not folder.is_absolute():
            folder = Path(__file__).resolve().parents[4] / folder
        if not folder.is_dir():
            message = 'Configure OCR__MODEL_DIR with the local SenOCR-Vi model.'
            raise ExtractionConfigError(message)
        try:
            _validate_manifest(folder)
            import torch  # noqa: PLC0415 -- optional dependency, loaded on first OCR
            from transformers import (  # noqa: PLC0415
                AutoModelForImageTextToText,
                AutoProcessor,
            )

            torch.set_num_threads(self.config.cpu_threads)
            processor = AutoProcessor.from_pretrained(
                folder, local_files_only=True, trust_remote_code=False
            )
            model = AutoModelForImageTextToText.from_pretrained(
                folder,
                local_files_only=True,
                trust_remote_code=False,
                dtype=torch.float32,
                attn_implementation='sdpa',
            ).eval()
        except Exception as error:
            message = (
                'Cannot load SenOCR-Vi locally. Install the ocr extra '
                'and check the model/manifest.'
            )
            raise ExtractionConfigError(message) from error
        self._processor, self._model = processor, model

    def recognize(self, crop: Image, *, deadline: float) -> dict[str, Any]:
        if not self._lock.acquire(
            timeout=min(self.config.queue_wait_seconds, max(0, deadline - monotonic()))
        ):
            message = 'OCR is busy; retry extraction later.'
            raise ExtractionUnavailableError(message)
        started = monotonic()
        try:
            self._load()
            import torch  # noqa: PLC0415 -- optional dependency
            from transformers import (  # noqa: PLC0415
                StoppingCriteria,
                StoppingCriteriaList,
            )

            if monotonic() >= deadline:
                return {
                    'text': '',
                    'status': 'incomplete',
                    'stop_reason': 'document_timeout',
                    'seconds': round(monotonic() - started, 3),
                }
            inputs = self._processor.apply_chat_template(
                [
                    {
                        'role': 'user',
                        'content': [
                            {'type': 'image', 'image': crop},
                            {'type': 'text', 'text': 'OCR:'},
                        ],
                    }
                ],
                add_generation_prompt=True,
                tokenize=True,
                return_dict=True,
                return_tensors='pt',
            )
            offset = inputs['input_ids'].shape[-1]
            end = min(deadline, monotonic() + self.config.region_timeout_seconds)

            class Guard(StoppingCriteria):
                reason = None

                def __call__(self, ids: Tensor, _scores: Any, **_kwargs: Any) -> bool:
                    if monotonic() >= end:
                        self.reason = (
                            'document_timeout' if end == deadline else 'region_timeout'
                        )
                    elif repeated_suffix(ids[0, offset:].tolist()):
                        self.reason = 'repetition'
                    return self.reason is not None

            guard = Guard()
            with torch.inference_mode():
                output = self._model.generate(
                    **inputs,
                    max_new_tokens=self.config.max_new_tokens,
                    do_sample=False,
                    use_cache=True,
                    stopping_criteria=StoppingCriteriaList([guard]),
                )
            tokens = output[0, offset:].tolist()
            eos = self._model.generation_config.eos_token_id
            eos = [eos] if isinstance(eos, int) else eos or []
            complete = bool(tokens and tokens[-1] in eos)
            text = self._processor.decode(tokens, skip_special_tokens=True).strip()
            return {
                'text': text,
                'status': 'completed' if complete and text else 'incomplete',
                'stop_reason': ('eos' if text else 'empty_output')
                if complete
                else guard.reason or 'token_limit',
                'generated_tokens': len(tokens),
                'seconds': round(monotonic() - started, 3),
            }
        finally:
            self._lock.release()
