import io
import os

from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.views.decorators.http import require_http_methods

from ..models import FaceFeature, Person, RecognizeLog
from ..utils.face import RESULT_MESSAGES, analyze, match, validate_upload
from ..utils.permissions import admin_api_required
from ..utils.response import fail, ok


def _safe_analyze(raw):
    """把「图片损坏 / 不是图片」这类异常收敛成统一提示，避免 500。"""
    try:
        return analyze(io.BytesIO(raw))
    except Exception:  # noqa: BLE001 - 上传内容不可信，任何解析失败都按坏图处理
        return None


def _drop_features(queryset):
    """删除人脸记录时一并删掉 media 里的照片，避免孤儿文件。"""
    for feature in queryset:
        if feature.image:
            feature.image.delete(save=False)
        feature.delete()


@admin_api_required
@require_http_methods(["POST"])
def face_register(request):
    person = Person.objects.filter(pk=request.POST.get("person_id")).first()
    if person is None:
        return fail("人员不存在")
    if person.status != Person.STATUS_ACTIVE:
        return fail("该人员已停用，不能录入或更新人脸")

    uploaded = request.FILES.get("image")
    error = validate_upload(uploaded)
    if error:
        return fail(error)

    raw = uploaded.read()
    analysis = _safe_analyze(raw)
    if analysis is None:
        return fail("图片无法解析，请上传 JPG / PNG 图片")

    if analysis["result"] != "ok":
        return ok({"result": analysis["result"], "message": analysis["message"]})

    # 重新录入时覆盖旧特征，保证一人一份最新底库
    _drop_features(FaceFeature.objects.filter(person=person))
    feature = FaceFeature(person=person, embedding=analysis["embedding"])
    feature.image.save(os.path.basename(uploaded.name), ContentFile(raw), save=True)

    return ok(
        {
            "result": "ok",
            "message": f"{person.name} 的人脸录入成功",
            "face_id": feature.id,
        }
    )


@admin_api_required
@require_http_methods(["POST"])
def face_delete(request, person_id):
    features = FaceFeature.objects.filter(person_id=person_id)
    if not features.exists():
        return fail("该人员还没有录入人脸")
    _drop_features(features)
    return ok({"message": "已删除该人员的人脸特征"})


def _person_payload(person, result, user):
    """只有识别成功才返回人员信息，避免低相似度时暴露身份。"""
    if result != "success" or person is None:
        return None
    return {
        "id": person.id,
        "code": person.code,
        "name": person.name,
        "department": person.department,
        "is_self": person.user_id == user.id,
    }


@login_required
@require_http_methods(["POST"])
def recognize(request):
    uploaded = request.FILES.get("image")
    error = validate_upload(uploaded)
    if error:
        return fail(error)

    raw = uploaded.read()
    analysis = _safe_analyze(raw)
    if analysis is None:
        return fail("图片无法解析，请重新抓拍")

    # ---------- 感知失败：无脸 / 多人 / 过小，也写记录 ----------
    if analysis["result"] != "ok":
        log = RecognizeLog(result=analysis["result"], operator=request.user)
        log.image.save("capture.jpg", ContentFile(raw), save=True)
        return ok(
            {
                "result": analysis["result"],
                "message": analysis["message"],
                "person": None,
                "distance": None,
                "similarity": None,
                "log_id": log.id,
                "capture_url": log.image.url,
            }
        )

    # ---------- 比对并判定 ----------
    matched = match(analysis["embedding"])
    distance = matched["distance"]

    log = RecognizeLog(
        result=matched["result"],
        person=matched["person"],
        distance=distance,
        operator=request.user,
    )
    log.image.save("capture.jpg", ContentFile(raw), save=True)

    return ok(
        {
            "result": matched["result"],
            "message": RESULT_MESSAGES[matched["result"]],
            "person": _person_payload(matched["person"], matched["result"], request.user),
            "distance": round(distance, 4) if distance is not None else None,
            "similarity": round(max(0.0, 1 - distance) * 100, 1)
            if distance is not None
            else None,
            "log_id": log.id,
            "capture_url": log.image.url,
        }
    )
