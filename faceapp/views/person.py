import json
from datetime import datetime

from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Count, Q
from django.http import HttpResponse
from django.views.decorators.http import require_http_methods
from openpyxl import Workbook

from ..models import Person
from ..utils.permissions import admin_api_required, is_admin
from ..utils.response import fail, ok

PAGE_SIZE = 8


def _filtered_persons(request):
    """人员列表与导出共用同一套筛选条件。"""
    keyword = request.GET.get("keyword", "").strip()
    department = request.GET.get("department", "").strip()
    status = request.GET.get("status", "").strip()

    queryset = (
        Person.objects.select_related("user")
        .annotate(
            face_count=Count("faces", distinct=True),
            log_count=Count("logs", distinct=True),
        )
        .order_by("code")
    )
    if keyword:
        queryset = queryset.filter(
            Q(name__icontains=keyword)
            | Q(code__icontains=keyword)
            | Q(user__username__icontains=keyword)
        )
    if department:
        queryset = queryset.filter(department=department)
    if status in dict(Person.STATUS_CHOICES):
        queryset = queryset.filter(status=status)
    return queryset


def _person_row(person):
    return {
        "id": person.id,
        "code": person.code,
        "name": person.name,
        "department": person.department,
        "status": person.status,
        "status_text": person.get_status_display(),
        "remark": person.remark,
        "user_id": person.user_id,
        "username": person.user.username if person.user else "",
        "face_count": person.face_count,
        "log_count": person.log_count,
    }


@admin_api_required
def person_list(request):
    page_number = request.GET.get("page", 1)
    queryset = _filtered_persons(request)

    paginator = Paginator(queryset, PAGE_SIZE)
    page_obj = paginator.get_page(page_number)
    return ok(
        {
            "list": [_person_row(person) for person in page_obj],
            "page": page_obj.number,
            "pages": paginator.num_pages,
            "total": paginator.count,
        }
    )


@admin_api_required
def person_options(request):
    """人员编辑弹窗用：可选普通账号 + 部门列表。"""
    users = (
        User.objects.filter(is_staff=False, is_superuser=False, is_active=True)
        .order_by("username")
    )
    bound = {
        person.user_id: person
        for person in Person.objects.filter(user__isnull=False)
    }
    user_rows = []
    for user in users:
        person = bound.get(user.id)
        user_rows.append(
            {
                "id": user.id,
                "username": user.username,
                "person_id": person.id if person else None,
                "person_label": f"{person.code} {person.name}" if person else "",
            }
        )

    departments = list(
        Person.objects.values_list("department", flat=True)
        .distinct()
        .order_by("department")
    )
    return ok({"users": user_rows, "departments": departments})


@admin_api_required
@require_http_methods(["POST"])
def person_save(request):
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return fail("请求格式错误")

    person_id = payload.get("id")
    code = (payload.get("code") or "").strip()
    name = (payload.get("name") or "").strip()
    department = (payload.get("department") or "").strip()
    status = payload.get("status") or Person.STATUS_ACTIVE

    if not code or not name or not department:
        return fail("编号、姓名、部门不能为空")
    if status not in dict(Person.STATUS_CHOICES):
        return fail("人员状态不正确")

    duplicated = Person.objects.filter(code=code)
    if person_id:
        duplicated = duplicated.exclude(pk=person_id)
    other = duplicated.first()
    if other is not None:
        return fail(f"编号 {code} 已被 {other.name} 使用")

    if person_id:
        person = Person.objects.filter(pk=person_id).first()
        if person is None:
            return fail("人员不存在")
    else:
        person = Person()

    # 绑定账号：只允许普通人员账号，且一个账号只能绑定一名人员
    raw_user_id = payload.get("user_id")
    bound_user = None
    if raw_user_id not in (None, ""):
        try:
            user_id = int(raw_user_id)
        except (TypeError, ValueError):
            return fail("绑定账号不正确")
        bound_user = User.objects.filter(pk=user_id).first()
        if bound_user is None:
            return fail("绑定账号不存在")
        if is_admin(bound_user):
            return fail("管理员账号不能绑定人员档案")
        conflict = Person.objects.filter(user=bound_user)
        if person_id:
            conflict = conflict.exclude(pk=person_id)
        conflict = conflict.first()
        if conflict is not None:
            return fail(
                f"账号 {bound_user.username} 已绑定 {conflict.code} {conflict.name}"
            )

    person.code = code
    person.name = name
    person.department = department
    person.status = status
    person.remark = (payload.get("remark") or "").strip()
    person.user = bound_user
    try:
        person.save()
    except IntegrityError:
        # 并发提交时唯一约束兜底，避免直接 500
        return fail("编号或绑定账号已被占用，请刷新后重试")
    return ok(
        {
            "id": person.id,
            "username": bound_user.username if bound_user else "",
        }
    )


@admin_api_required
@require_http_methods(["POST"])
def person_toggle(request, person_id):
    """在册 / 停用快速切换。停用后不再参与识别比对。"""
    person = Person.objects.filter(pk=person_id).first()
    if person is None:
        return fail("人员不存在")

    if person.status == Person.STATUS_ACTIVE:
        person.status = Person.STATUS_DISABLED
    else:
        person.status = Person.STATUS_ACTIVE
    person.save(update_fields=["status"])
    return ok(
        {
            "status": person.status,
            "status_text": person.get_status_display(),
            "message": f"{person.name} 已{person.get_status_display()}",
        }
    )


@admin_api_required
@require_http_methods(["POST"])
def person_delete(request, person_id):
    person = Person.objects.filter(pk=person_id).first()
    if person is None:
        return fail("人员不存在")

    name = f"{person.code} {person.name}"
    face_count = person.faces.count()

    # 级联删除人脸特征时，把 media/faces 下的照片一起清掉
    for feature in person.faces.all():
        if feature.image:
            feature.image.delete(save=False)
    person.delete()
    return ok({"message": f"已删除 {name}，同时清理 {face_count} 张人脸照片"})


@admin_api_required
def person_export(request):
    """按当前筛选条件导出人员档案。"""
    people = _filtered_persons(request)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "人员档案"
    sheet.append(
        ["编号", "姓名", "部门", "状态", "绑定账号", "人脸数", "识别记录数", "备注", "创建时间"]
    )
    for person in people:
        sheet.append(
            [
                person.code,
                person.name,
                person.department,
                person.get_status_display(),
                person.user.username if person.user else "",
                person.face_count,
                person.log_count,
                person.remark,
                person.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            ]
        )

    widths = [12, 12, 14, 10, 16, 10, 12, 28, 20]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + index)].width = width

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    response["Content-Disposition"] = f'attachment; filename="persons_{stamp}.xlsx"'
    workbook.save(response)
    return response
