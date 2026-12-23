"""Маршруты API. Импорт модуля регистрирует его ручки в app."""
from .core import app
from . import system, account, admin, fight, collection
