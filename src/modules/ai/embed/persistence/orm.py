"""Deprecated: use core.persistence.orm.AppBase for one shared ORM registry."""

from core.persistence.orm import AppBase

BaseModel = AppBase

__all__ = ['AppBase', 'BaseModel']
