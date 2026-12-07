"""初始化管理员、演示账号与 10 名人员。

运行：python scripts/init_data.py
"""

import os
import sys

import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "simpleface.settings")
django.setup()

from django.contrib.auth.models import User          # noqa: E402

from faceapp.models import Person                    # noqa: E402

PEOPLE = [
    ("P001", "张三", "市场部"),
    ("P002", "李四", "技术部"),
    ("P003", "王五", "人事部"),
    ("P004", "赵六", "财务部"),
    ("P005", "钱七", "技术部"),
    ("P006", "孙八", "市场部"),
    ("P007", "周九", "人事部"),
    ("P008", "吴十", "财务部"),
    ("P009", "郑一", "技术部"),
    ("P010", "王二", "市场部"),
]


def main():
    if not User.objects.filter(username="admin").exists():
        User.objects.create_superuser("admin", "", "admin123456")
        print("已创建管理员：admin / admin123456（人员管理、全部记录、统计看板）")
    if not User.objects.filter(username="demo").exists():
        User.objects.create_user("demo", "", "demo123456")
        print("已创建普通人员：demo / demo123456（人脸识别、本人记录）")

    for code, name, department in PEOPLE:
        Person.objects.get_or_create(
            code=code, defaults={"name": name, "department": department}
        )

    # 演示账号绑定 P001，便于展示“识别为本人”的效果；已有绑定则不覆盖
    demo = User.objects.filter(username="demo").first()
    p001 = Person.objects.filter(code="P001").first()
    if (
        demo
        and p001
        and p001.user_id is None
        and not Person.objects.filter(user=demo).exists()
    ):
        p001.user = demo
        p001.save(update_fields=["user"])
        print("已将普通人员 demo 绑定到 P001 张三")

    print(f"人员初始化完成，共 {Person.objects.count()} 人")


if __name__ == "__main__":
    main()
