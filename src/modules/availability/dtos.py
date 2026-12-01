from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AvailabilitySlotInput(BaseModel):
    model_config = ConfigDict(extra='ignore')

    slot_date: date
    start_time: time
    end_time: time

    @model_validator(mode='after')
    def check_times(self) -> 'AvailabilitySlotInput':
        if self.start_time >= self.end_time:
            raise ValueError('start_time must be before end_time.')
        return self


class CreateAvailabilityScheduleRequest(BaseModel):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    timezone: str = Field(default='Asia/Ho_Chi_Minh', min_length=1, max_length=64)
    recruitment_session_id: UUID | None = None
    slots: list[AvailabilitySlotInput] = Field(default_factory=list, max_length=200)


class AvailabilitySlotUpsert(BaseModel):
    model_config = ConfigDict(extra='ignore')

    id: UUID | None = None
    slot_date: date
    start_time: time
    end_time: time

    @model_validator(mode='after')
    def check_times(self) -> 'AvailabilitySlotUpsert':
        if self.start_time >= self.end_time:
            raise ValueError('start_time must be before end_time.')
        return self


class UpdateAvailabilityScheduleRequest(BaseModel):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    recruitment_session_id: UUID | None = None
    status: Literal['active', 'archived'] | None = None
    slots: list[AvailabilitySlotUpsert] | None = Field(default=None, max_length=200)

    @model_validator(mode='after')
    def check_patch(self) -> 'UpdateAvailabilityScheduleRequest':
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        for key in ('name', 'timezone', 'status'):
            if key in self.model_fields_set and getattr(self, key) is None:
                raise ValueError(f'{key} cannot be null.')
        if self.slots is not None:
            seen: set[UUID] = set()
            for slot in self.slots:
                if slot.id is None:
                    continue
                if slot.id in seen:
                    raise ValueError('Duplicate slot id in slots.')
                seen.add(slot.id)
        return self


class AvailabilitySlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    schedule_id: UUID
    slot_date: date
    start_time: time
    end_time: time
    created_at: datetime
    updated_at: datetime


class AvailabilityScheduleListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    recruitment_session_id: UUID | None
    name: str
    description: str | None
    timezone: str
    status: str
    created_at: datetime
    updated_at: datetime


class AvailabilityScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    recruitment_session_id: UUID | None
    name: str
    description: str | None
    timezone: str
    status: str
    created_at: datetime
    updated_at: datetime
    slots: list[AvailabilitySlotResponse] = Field(default_factory=list)


class RecruitmentSessionAvailabilityResponse(BaseModel):
    recruitment_session_id: UUID
    schedules: list[AvailabilityScheduleResponse] = Field(default_factory=list)