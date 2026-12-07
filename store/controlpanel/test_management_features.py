from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from requests import Timeout

from store.orders.models import Order

from .calendar import gregorian_date, jalali_parts
from .models import BaleConfiguration, Employee, EmployeePayment


class PanelCalendarTests(SimpleTestCase):
    def test_nowruz_and_esfand_leap_day(self):
        self.assertEqual(jalali_parts(date(2025, 3, 20)), (1403, 12, 30))
        self.assertEqual(gregorian_date(1404, 1, 1), date(2025, 3, 21))
        self.assertEqual(jalali_parts(date(2026, 3, 21)), (1405, 1, 1))
        with self.assertRaises(ValueError):
            gregorian_date(1404, 12, 30)


class PanelManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.manager = users.create_user(username="manager", is_staff=True, is_superuser=True)
        cls.staff = users.create_user(username="staff", is_staff=True)
        cls.customer = users.create_user(username="buyer", first_name="میثم", last_name="احمدی",
                                         phone="09161111111", debt=150000)
        users.create_user(username="buyer2", first_name="میثم", last_name="احمدی", phone="09162222222")

    def setUp(self):
        self.client.force_login(self.manager)

    def create_order(self, status="pending_confirmation"):
        return Order.create_with_short_number(customer_name="میثم احمدی", user=self.customer,
                                              phone=self.customer.phone, total=Decimal("125000"), status=status)

    def test_order_administration_and_totals(self):
        cache.delete(f"panel-stats:v1:{timezone.localdate()}")
        order = self.create_order("confirmed")
        self.create_order()
        url = reverse("controlpanel:order-detail", args=[order.pk])
        response = self.client.post(url, {
            "action": "administration", "province": "خوزستان", "city": "شوشتر",
            "payment_method": "کارت", "payment_status": "paid", "shipping_method": "باربری",
            "tracking_code": "TR123",
        })
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(url), "TR123")
        response = self.client.get(reverse("controlpanel:orders"), {"status": "confirmed"})
        self.assertContains(response, "خوزستان، شوشتر")
        self.assertEqual(response.context["filtered_total"], Decimal("125000"))
        dashboard = self.client.get(reverse("controlpanel:dashboard"))
        self.assertEqual(dashboard.context["today_sales"], Decimal("125000"))
        self.assertEqual(dashboard.context["registered_total"], Decimal("250000"))

    def test_customer_detail_and_duplicate_marker(self):
        order = self.create_order()
        self.assertContains(self.client.get(reverse("controlpanel:customers")), "هم‌نام با موبایل دیگر", count=2)
        response = self.client.get(reverse("controlpanel:customer-detail", args=[self.customer.pk]))
        self.assertContains(response, order.order_number)
        self.assertContains(response, "۱۵۰٬۰۰۰")

    def test_order_cursor_next_and_previous_with_tied_timestamps(self):
        Order.objects.bulk_create([
            Order(order_number=f"CURSOR-{number}", customer_name="نمونه", phone="09160000000", total=1)
            for number in range(27)
        ])
        Order.objects.update(created_at=timezone.now())
        url = reverse("controlpanel:orders")
        first = self.client.get(url).context["page_obj"]
        second = self.client.get(url, {"cursor": first.next}).context["page_obj"]
        previous = self.client.get(url, {"cursor": second.previous}).context["page_obj"]
        self.assertEqual(len(first.rows), 25)
        self.assertEqual(len(second.rows), 2)
        self.assertTrue({order.pk for order in first}.isdisjoint(order.pk for order in second))
        self.assertEqual([order.pk for order in previous], [order.pk for order in first])

    def test_employee_payment_crud_and_jalali_filter(self):
        url = reverse("controlpanel:employee-payments")
        self.client.post(url, {"action": "employee", "employee-name": "کارمند نمونه", "employee-phone": "۰۹۱۶۱۲۳۴۵۶۷"})
        employee = Employee.objects.get()
        fields = {"action": "payment", "payment-employee": employee.pk, "payment-amount": "50000",
                  "payment-paid_on": "۱۴۰۵/۰۹/۱۶", "payment-kind": "bonus"}
        self.assertEqual(self.client.post(url, fields).status_code, 302)
        payment = EmployeePayment.objects.get()
        self.assertEqual(payment.paid_on, date(2026, 12, 7))
        response = self.client.get(url, {"employee": employee.pk, "month": "۱۴۰۵/۰۹"})
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertEqual(response.context["total_paid"], Decimal("50000"))
        self.assertEqual(self.client.get(url, {"month": "۱۴۰۵/۰۸"}).context["page_obj"].paginator.count, 0)
        edit = reverse("controlpanel:employee-payment-edit", args=[payment.pk])
        self.assertContains(self.client.get(edit), "1405/09/16")
        self.assertEqual(self.client.post(edit, {**fields, "payment-amount": "55000"}).status_code, 302)
        payment.refresh_from_db()
        self.assertEqual(payment.amount, Decimal("55000"))
        delete = reverse("controlpanel:employee-payment-delete", args=[payment.pk])
        self.assertEqual(self.client.get(delete).status_code, 405)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(self.client.post(delete).status_code, 302)
        self.assertTrue(EmployeePayment.objects.filter(pk=payment.pk).exists())
        self.client.force_login(self.manager)
        self.client.post(delete)
        self.assertFalse(EmployeePayment.objects.exists())

    @patch("store.controlpanel.bale.requests.post")
    def test_bale_settings_and_failed_notification_keep_order(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"ok": True}
        url = reverse("controlpanel:bale-settings")
        token = "123456:sample-token"
        self.client.post(url, {"token": token, "chat_id": "-123", "action": "test"})
        self.assertEqual(post.call_args.kwargs["json"]["chat_id"], "-123")
        config = BaleConfiguration.objects.get()
        self.assertNotEqual(config.token_encrypted, token)
        self.assertNotContains(self.client.get(url), token)
        post.side_effect = Timeout(f"sensitive {token}")
        with self.assertLogs("store.controlpanel.bale", level="WARNING") as logs:
            with self.captureOnCommitCallbacks(execute=True):
                order = self.create_order()
                self.assertEqual(post.call_count, 1)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())
        self.assertIn(order.order_number, post.call_args.kwargs["json"]["text"])
        self.assertNotIn(token, "\n".join(logs.output))
