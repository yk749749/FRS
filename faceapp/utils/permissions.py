"""角色判断与访问控制。

角色约定（沿用 Django 自带字段，不额外建表）：
- 管理员：is_staff 或 is_superuser 为 True
- 普通人员：其余已登录账号
"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render


def is_admin(user):
    """当前用户是否是管理员。"""
    return bool(
        getattr(user, "is_authenticated", False)
        and (user.is_staff or user.is_superuser)
    )


def admin_required(view_func):
    """页面级管理员校验：普通人员访问时返回 403 页面。"""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not is_admin(request.user):
            return render(
                request,
                "403.html",
                {"message": "该功能仅管理员可用，请使用管理员账号登录。"},
                status=403,
            )
        return view_func(request, *args, **kwargs)

    return wrapper


def admin_api_required(view_func):
    """接口级管理员校验：普通人员调用时返回 403 JSON。"""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not is_admin(request.user):
            return JsonResponse(
                {"status": False, "data": None, "error": "该功能仅管理员可用"},
                status=403,
            )
        return view_func(request, *args, **kwargs)

    return wrapper
