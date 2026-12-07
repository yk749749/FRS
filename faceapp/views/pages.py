from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from ..models import Person
from ..utils.permissions import admin_required


def _departments():
    return list(
        Person.objects.values_list("department", flat=True)
        .distinct()
        .order_by("department")
    )


def _bound_person(user):
    try:
        return user.person_profile
    except Person.DoesNotExist:
        return None


@login_required
def index(request):
    """首页直接进入识别主线。"""
    return redirect("recognize_page")


@login_required
def recognize_page(request):
    return render(request, "recognize.html")


@admin_required
def person_page(request):
    return render(request, "persons.html", {"departments": _departments()})


@login_required
def record_page(request):
    return render(
        request,
        "records.html",
        {
            "departments": _departments(),
            "bound_person": _bound_person(request.user),
        },
    )


@admin_required
def dashboard_page(request):
    return render(request, "dashboard.html")
