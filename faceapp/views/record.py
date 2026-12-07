from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.views.decorators.http import require_http_methods

from openpyxl import Workbook

from ..models import RecognizeLog
from ..utils.permissions import admin_api_required, admin_required, is_admin
from ..utils.response import fail, ok

PAGE_SIZE = 10


def _parse_date(value, label):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"{label}格式应为 YYYY-MM-DD") from exc


def _filtered_logs(request):
    """列表和导出共用：普通人员只看本人操作或本人档案命中的记录。"""
    queryset = (
        RecognizeLog.objects.select_related("person__user", "operator")
        .order_by("-id")
    )
    if not is_admin(request.user):
        queryset = queryset.filter(
            Q(operator=request.user) | Q(person__user=request.user)
        )

    result = request.GET.get("result", "").strip()
    keyword = request.GET.get("keyword", "").strip()
    department = request.GET.get("department", "").strip()
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()

    if result:
        queryset = queryset.filter(result=result)
    if keyword:
        queryset = queryset.filter(
            Q(person__name__icontains=keyword) | Q(person__code__icontains=keyword)
        )
    if department:
        queryset = queryset.filter(person__department=department)
    if date_from:
        queryset = queryset.filter(created_at__date__gte=_parse_date(date_from, "开始日期"))
    if date_to:
        queryset = queryset.filter(created_at__date__lte=_parse_date(date_to, "结束日期"))
    return queryset


def _log_row(log, user):
    distance = log.distance
    return {
        "id": log.id,
        "time": log.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "result": log.result,
        "result_text": log.get_result_display(),
        "name": log.person.name if log.person else "-",
        "code": log.person.code if log.person else "-",
        "department": log.person.department if log.person else "-",
        "distance": round(distance, 4) if distance is not None else None,
        "similarity": round(max(0.0, 1 - distance) * 100, 1)
        if distance is not None
        else None,
        "image": log.image.url if log.image else "",
        "operator": log.operator.username if log.operator else "-",
        "bound_username": log.person.user.username if log.person and log.person.user else "",
        "is_self": bool(log.person and log.person.user_id == user.id),
    }


@login_required
def record_list(request):
    page_number = request.GET.get("page", 1)
    try:
        queryset = _filtered_logs(request)
    except ValueError as exc:
        return fail(str(exc))

    paginator = Paginator(queryset, PAGE_SIZE)
    page_obj = paginator.get_page(page_number)
    return ok(
        {
            "list": [_log_row(log, request.user) for log in page_obj],
            "page": page_obj.number,
            "pages": paginator.num_pages,
            "total": paginator.count,
        }
    )


@admin_required
def record_export(request):
    """选做 S4：按当前筛选条件导出识别记录（最多 5000 条）。"""
    try:
        logs = _filtered_logs(request)[:5000]
    except ValueError as exc:
        return HttpResponse(str(exc), status=400)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "识别记录"
    sheet.append(
        [
            "序号",
            "识别时间",
            "结果",
            "姓名",
            "编号",
            "部门",
            "距离",
            "相似度(%)",
            "操作账号",
            "绑定账号",
        ]
    )
    for index, log in enumerate(logs, start=1):
        sheet.append(
            [
                index,
                log.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                log.get_result_display(),
                log.person.name if log.person else "",
                log.person.code if log.person else "",
                log.person.department if log.person else "",
                round(log.distance, 4) if log.distance is not None else "",
                round(max(0.0, 1 - log.distance) * 100, 1)
                if log.distance is not None
                else "",
                log.operator.username if log.operator else "",
                log.person.user.username if log.person and log.person.user else "",
            ]
        )

    widths = [8, 20, 14, 12, 12, 14, 10, 12, 16, 16]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + index)].width = width

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    response["Content-Disposition"] = f'attachment; filename="recognize_logs_{stamp}.xlsx"'
    workbook.save(response)
    return response


@admin_api_required
@require_http_methods(["POST"])
def record_delete(request, log_id):
    log = RecognizeLog.objects.filter(pk=log_id).first()
    if log is None:
        return fail("记录不存在")

    # 记录删掉时，抓拍图也一起清理，避免 media 里留孤儿文件
    if log.image:
        log.image.delete(save=False)
    log.delete()
    return ok({"message": "记录已删除"})


@admin_api_required
@require_http_methods(["POST"])
def record_clear(request):
    """清空全部识别记录与抓拍图，仅管理员可用。"""
    logs = RecognizeLog.objects.all()
    count = logs.count()
    for log in logs.iterator():
        if log.image:
            log.image.delete(save=False)
    logs.delete()
    return ok({"deleted": count})
