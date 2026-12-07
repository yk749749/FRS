import json
import os
import shutil
import tempfile
from datetime import datetime

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.test import Client, TestCase, override_settings

from .models import Person, RecognizeLog


class FeatureTests(TestCase):
    """账号绑定、记录筛选/清空、人员启停用的回归测试。"""

    @classmethod
    def setUpClass(cls):
        cls.media_root = tempfile.mkdtemp(prefix="frs_test_media_")
        cls.media_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.media_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)

    def setUp(self):
        self.admin = User.objects.create_superuser("t_admin", "", "x")
        self.demo = User.objects.create_user("t_demo", "", "x")
        self.p1 = Person.objects.create(
            code="P001", name="张三", department="市场部", user=self.demo
        )
        self.p2 = Person.objects.create(code="P002", name="李四", department="技术部")

        self.admin_client = Client()
        self.admin_client.force_login(self.admin)
        self.demo_client = Client()
        self.demo_client.force_login(self.demo)

    def post_json(self, client, url, payload):
        return client.post(
            url,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def make_log(self, person, operator, result, distance, when=None):
        item = RecognizeLog(
            person=person, operator=operator, result=result, distance=distance
        )
        item.image.save("test.jpg", ContentFile(b"x"), save=True)
        if when:
            RecognizeLog.objects.filter(pk=item.pk).update(created_at=when)
            item.refresh_from_db()
        return item

    def test_account_binding_is_one_to_one(self):
        res = self.post_json(
            self.admin_client,
            "/api/persons/save/",
            {"code": "P003", "name": "王五", "department": "人事部", "user_id": self.demo.id},
        ).json()
        self.assertFalse(res["status"])
        self.assertIn("已绑定", res["error"])

        res = self.post_json(
            self.admin_client,
            "/api/persons/save/",
            {"code": "P003", "name": "王五", "department": "人事部"},
        ).json()
        self.assertTrue(res["status"])
        person_id = res["data"]["id"]

        res = self.post_json(
            self.admin_client,
            "/api/persons/save/",
            {
                "id": person_id,
                "code": "P003",
                "name": "王五",
                "department": "人事部",
                "user_id": self.demo.id,
            },
        ).json()
        self.assertFalse(res["status"])
        self.assertIn("已绑定", res["error"])

        row = self.admin_client.get("/api/persons/?keyword=P001").json()["data"]["list"][0]
        self.assertEqual(row["username"], "t_demo")

    def test_record_filters_and_visibility(self):
        self.make_log(self.p1, self.admin, "success", 0.31)
        self.make_log(self.p2, self.demo, "success", 0.36)
        self.make_log(self.p2, self.admin, "success", 0.38)
        self.make_log(self.p1, self.admin, "low", 0.45, datetime(2020, 1, 2, 12, 0, 0))

        data = self.demo_client.get("/api/records/").json()["data"]
        self.assertEqual(data["total"], 3)
        self.assertEqual(sum(1 for row in data["list"] if row["is_self"]), 2)

        self.assertEqual(
            self.demo_client.get("/api/records/?department=市场部").json()["data"]["total"],
            2,
        )
        self.assertEqual(
            self.demo_client.get(
                "/api/records/?date_from=2020-01-02&date_to=2020-01-02"
            ).json()["data"]["total"],
            1,
        )
        self.assertEqual(
            self.demo_client.get("/api/records/?keyword=张三").json()["data"]["total"],
            2,
        )
        self.assertEqual(
            self.demo_client.get("/api/records/?result=success").json()["data"]["total"],
            2,
        )
        self.assertFalse(
            self.demo_client.get("/api/records/?date_from=2020-13-01").json()["status"]
        )

    def test_record_delete_and_clear(self):
        logs = [
            self.make_log(self.p1, self.admin, "success", 0.31),
            self.make_log(self.p2, self.demo, "success", 0.36),
        ]
        image_paths = [item.image.path for item in logs]

        self.assertEqual(
            self.demo_client.post(f"/api/records/{logs[0].id}/delete/").status_code, 403
        )
        res = self.admin_client.post(f"/api/records/{logs[0].id}/delete/").json()
        self.assertTrue(res["status"])
        self.assertFalse(os.path.exists(image_paths[0]))

        res = self.admin_client.post("/api/records/clear/").json()
        self.assertTrue(res["status"])
        self.assertEqual(res["data"]["deleted"], 1)
        self.assertEqual(RecognizeLog.objects.count(), 0)
        self.assertFalse(os.path.exists(image_paths[1]))

    def test_disabled_person_cannot_register_face(self):
        res = self.admin_client.post(
            f"/api/persons/{self.p1.id}/toggle/"
        ).json()
        self.assertTrue(res["status"])
        self.assertEqual(res["data"]["status"], "disabled")

        res = self.admin_client.post(
            "/api/face/register/", {"person_id": self.p1.id}
        ).json()
        self.assertFalse(res["status"])
        self.assertIn("已停用", res["error"])

    def test_person_export(self):
        res = self.admin_client.get("/api/persons/export/?status=active")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(len(res.content) > 1000)
