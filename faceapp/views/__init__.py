"""视图包：按业务拆分，在这里统一导出，urls.py 只认 views.xxx。"""
from .face import face_delete, face_register, recognize
from .pages import dashboard_page, index, person_page, record_page, recognize_page
from .person import (
    person_delete,
    person_export,
    person_list,
    person_options,
    person_save,
    person_toggle,
)
from .record import record_clear, record_delete, record_export, record_list
from .stats import stats

__all__ = [
    "dashboard_page",
    "face_delete",
    "face_register",
    "index",
    "person_delete",
    "person_export",
    "person_list",
    "person_options",
    "person_page",
    "person_save",
    "person_toggle",
    "recognize",
    "recognize_page",
    "record_clear",
    "record_delete",
    "record_export",
    "record_list",
    "record_page",
    "stats",
]
