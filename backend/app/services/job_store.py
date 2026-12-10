"""Thin helpers around job JSON blobs (used by tests / future services).

Canonical orchestration stays in `app.services.state_machine`.
"""

from __future__ import annotations

import json
from typing import Any

from app.models import BookJob
from app.schemas import (
    BookConfig,
    BookOutline,
    BookPayload,
    ChapterContent,
    IllustrationAsset,
    JobState,
)
from app.services.state_machine import (
    chapters_all_approved,
    job_to_payload,
    job_to_status_dict,
    list_chapters,
)


def _loads(raw: str | None) -> Any:
    if not raw:
        return None
    return json.loads(raw)


def get_config(job: BookJob) -> BookConfig | None:
    raw = _loads(job.config_json)
    return BookConfig.model_validate(raw) if raw else None


def get_outline(job: BookJob) -> BookOutline | None:
    raw = _loads(job.outline_json)
    return BookOutline.model_validate(raw) if raw else None


def get_illustrations(job: BookJob) -> list[IllustrationAsset]:
    raw = _loads(job.illustrations_json) or []
    return [IllustrationAsset.model_validate(i) for i in raw]


def job_state(job: BookJob) -> JobState:
    return JobState(job.state)


__all__ = [
    "chapters_all_approved",
    "get_config",
    "get_illustrations",
    "get_outline",
    "job_state",
    "job_to_payload",
    "job_to_status_dict",
    "list_chapters",
    "BookPayload",
    "ChapterContent",
]
