from datetime import timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BUSY_MESSAGE, Equipment, Reservation


def fmt(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M")


class ReservationTests(TestCase):
    def setUp(self):
        self.u1 = User.objects.create_user("user1", password="pass12345")
        self.u2 = User.objects.create_user("user2", password="pass12345")
        self.eq1 = Equipment.objects.create(name="Проектор", inventory_number="INV-1")
        self.eq2 = Equipment.objects.create(name="Ноутбук", inventory_number="INV-2")
        self.t = timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
        self.client.login(username="user1", password="pass12345")

    def make(self, eq, h1, h2, user=None):
        return Reservation.objects.create(
            equipment=eq, user=user or self.u1, purpose="тест",
            start=self.t + timedelta(hours=h1), end=self.t + timedelta(hours=h2)
        )

    def post_new(self, eq, h1, h2):
        return self.client.post(reverse("reservation_create"), {
            "equipment": eq.pk, "purpose": "тест",
            "start": fmt(self.t + timedelta(hours=h1)),
            "end": fmt(self.t + timedelta(hours=h2)),
        })

    def test_create_ok(self):
        r = self.post_new(self.eq1, 1, 2)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_start_after_end(self):
        r = self.post_new(self.eq1, 3, 3)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_overlap_rejected(self):
        self.make(self.eq1, 1, 3)
        r = self.post_new(self.eq1, 2, 4)
        self.assertContains(r, BUSY_MESSAGE)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_other_equipment_ok(self):
        self.make(self.eq1, 1, 3)
        self.post_new(self.eq2, 1, 3)
        self.assertEqual(Reservation.objects.count(), 2)

    def test_touching_ok(self):
        self.make(self.eq1, 1, 3)
        self.post_new(self.eq1, 3, 5)
        self.assertEqual(Reservation.objects.count(), 2)

    def test_edit_self_no_conflict(self):
        item = self.make(self.eq1, 1, 3)
        r = self.client.post(reverse("reservation_edit", args=[item.pk]), {
            "equipment": self.eq1.pk, "purpose": "новое",
            "start": fmt(item.start), "end": fmt(item.end),
        })
        self.assertEqual(r.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.purpose, "новое")

    def test_inactive_equipment(self):
        self.eq1.is_active = False
        self.eq1.save()
        item = Reservation(equipment=self.eq1, user=self.u1, purpose="x",
                           start=self.t, end=self.t + timedelta(hours=1))
        with self.assertRaises(ValidationError):
            item.full_clean()

    def test_foreign_edit_and_cancel_404(self):
        item = self.make(self.eq1, 1, 3, user=self.u2)
        self.assertEqual(self.client.get(reverse("reservation_edit", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("reservation_cancel", args=[item.pk])).status_code, 404)
        item.refresh_from_db()
        self.assertFalse(item.cancelled)

    def test_cancel_frees_slot(self):
        item = self.make(self.eq1, 1, 3)
        self.client.post(reverse("reservation_cancel", args=[item.pk]))
        item.refresh_from_db()
        self.assertTrue(item.cancelled)
        self.post_new(self.eq1, 1, 3)
        self.assertEqual(Reservation.objects.count(), 2)

    def test_delete_only_post(self):
        item = self.make(self.eq1, 1, 3)
        self.assertEqual(self.client.get(reverse("reservation_delete", args=[item.pk])).status_code, 405)
        self.client.post(reverse("reservation_delete", args=[item.pk]))
        self.assertEqual(Reservation.objects.count(), 0)

    def test_filter_and_own_only(self):
        self.make(self.eq1, 1, 2)
        self.make(self.eq2, 1, 2)
        self.make(self.eq1, 5, 6, user=self.u2)
        r = self.client.get(reverse("reservation_list"), {"equipment": self.eq1.pk})
        self.assertEqual(len(r.context["items"]), 1)
        r = self.client.get(reverse("reservation_list"))
        self.assertEqual(len(r.context["items"]), 2)

    def test_login_required(self):
        self.client.logout()
        r = self.client.get(reverse("reservation_list"))
        self.assertEqual(r.status_code, 302)
