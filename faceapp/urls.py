"""faceapp 的路由：五个页面 + 一组 JSON 接口。"""
from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    # ---------- 登录 / 注销 ----------
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="login.html"),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # ---------- 五个页面 ----------
    path("", views.index, name="index"),
    path("recognize/", views.recognize_page, name="recognize_page"),
    path("persons/", views.person_page, name="person_page"),
    path("records/", views.record_page, name="record_page"),
    path("dashboard/", views.dashboard_page, name="dashboard_page"),

    # ---------- 人员接口 ----------
    path("api/persons/", views.person_list),
    path("api/persons/options/", views.person_options),
    path("api/persons/export/", views.person_export),
    path("api/persons/save/", views.person_save),
    path("api/persons/<int:person_id>/toggle/", views.person_toggle),
    path("api/persons/<int:person_id>/delete/", views.person_delete),

    # ---------- 人脸注册 ----------
    path("api/face/register/", views.face_register),
    path("api/face/<int:person_id>/delete/", views.face_delete),

    # ---------- 识别 ----------
    path("api/recognize/", views.recognize),

    # ---------- 记录与统计 ----------
    path("api/records/", views.record_list),
    path("api/records/export/", views.record_export),
    path("api/records/clear/", views.record_clear),
    path("api/records/<int:log_id>/delete/", views.record_delete),
    path("api/stats/", views.stats),
]
