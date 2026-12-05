from datetime import date
from decimal import Decimal as D
from io import StringIO

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from .calculations import split_equally, summarise
from .models import Expense, Trip
from .templatetags.money import inr


def make_trip(owner, names=("Asha", "Kabir", "Meera")):
    trip = Trip.objects.create(owner=owner, destination="Testville",
                               start_date=date(2026, 1, 1), end_date=date(2026, 1, 3))
    return trip, [trip.members.create(name=n) for n in names]


def summary(trip):
    return summarise(trip.members.all(), trip.expenses.all())


class CalculationTests(TestCase):
    def setUp(self):
        self.trip, self.m = make_trip(User.objects.create_user("owner"))

    def add(self, amount, payer):
        return self.trip.expenses.create(description="x", amount=D(amount), paid_by=self.m[payer])

    def assert_settles(self, result):
        balances = result["balances"]
        self.assertEqual(sum(b.share for b in balances), result["total"])
        self.assertEqual(sum(b.net for b in balances), D("0"))
        net = {b.member.pk: b.net for b in balances}
        for t in result["transfers"]:
            self.assertGreater(t.amount, 0)
            net[t.payer.pk] += t.amount
            net[t.receiver.pk] -= t.amount
        self.assertTrue(all(v == 0 for v in net.values()))
        self.assertLessEqual(len(result["transfers"]), max(len(balances) - 1, 0))

    def test_rounding(self):
        self.assertEqual(split_equally(D("100.00"), 3), [D("33.34"), D("33.33"), D("33.33")])
        self.assertEqual(split_equally(D("0.01"), 3), [D("0.01"), D("0.00"), D("0.00")])
        self.assertEqual(split_equally(D("10"), 0), [])

    def test_many_splits_add_up(self):
        for paise in range(0, 500, 7):
            for count in range(1, 12):
                shares = split_equally(D(paise) / 100, count)
                self.assertEqual(sum(shares), D(paise) / 100)
                self.assertLessEqual(max(shares) - min(shares), D("0.01"))

    def test_balances_and_transfers(self):
        self.add("100.00", 0)
        result = summary(self.trip)
        self.assertEqual([b.net for b in result["balances"]], [D("66.66"), D("-33.33"), D("-33.33")])
        self.assert_settles(result)

    def test_rounding_does_not_accumulate(self):
        for _ in range(3):
            self.add("100.00", 1)
        self.assertEqual([b.share for b in summary(self.trip)["balances"]], [D("100.00")] * 3)

    def test_empty_trip(self):
        result = summary(self.trip)
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["transfers"], [])

    def test_indian_formatting(self):
        self.assertEqual(inr(D("1234567.5")), "₹12,34,567.50")
        self.assertEqual(inr(D("999")), "₹999.00")

    def test_sample_trip(self):
        for _ in range(2):  # running twice must not duplicate
            call_command("load_sample_trip", stdout=StringIO())
        trip = User.objects.get(username="demo").trips.get()
        self.assertEqual((trip.members.count(), trip.expenses.count()), (4, 5))
        result = summary(trip)
        self.assertEqual(result["total"], D("32095.25"))
        self.assert_settles(result)


class ViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password="s3cret-pass-xyz")
        self.other = User.objects.create_user("other")
        self.trip, self.m = make_trip(self.owner)
        self.expense = self.trip.expenses.create(description="Hotel", amount=D("900"), paid_by=self.m[0])

    def urls(self):
        t, m, e = self.trip.pk, self.m[1].pk, self.expense.pk
        return [
            reverse("trip_detail", args=[t]), reverse("trip_edit", args=[t]),
            reverse("trip_delete", args=[t]), reverse("member_add", args=[t]),
            reverse("member_remove", args=[t, m]), reverse("expense_add", args=[t]),
            reverse("expense_edit", args=[t, e]), reverse("expense_delete", args=[t, e]),
        ]

    def snapshot(self):
        return (list(Trip.objects.values()), list(self.trip.members.values()), list(Expense.objects.values()))

    def test_anonymous_redirected(self):
        before = self.snapshot()
        for url in self.urls() + [reverse("trip_list"), reverse("trip_create")]:
            response = self.client.post(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn(reverse("login"), response.url)
        self.assertEqual(self.snapshot(), before)

    def test_other_user_gets_404_and_changes_nothing(self):
        self.client.force_login(self.other)
        before = self.snapshot()
        data = {"destination": "Hacked", "start_date": "2026-01-01", "end_date": "2026-01-02",
                "name": "Intruder", "description": "Hacked", "amount": "1", "paid_by": self.m[0].pk}
        for url in self.urls():
            self.assertEqual(self.client.post(url, data).status_code, 404, url)
        self.assertEqual(self.snapshot(), before)
        self.assertNotContains(self.client.get(reverse("trip_list")), "Testville")

    def test_cannot_reach_foreign_records_through_own_trip(self):
        mine, (stranger,) = make_trip(self.other, ["Zed"])
        self.client.force_login(self.other)
        for name, pk in [("expense_edit", self.expense.pk), ("expense_delete", self.expense.pk),
                         ("member_remove", self.m[1].pk)]:
            self.assertEqual(self.client.post(reverse(name, args=[mine.pk, pk])).status_code, 404)
        self.client.force_login(self.owner)
        self.client.post(reverse("expense_add", args=[self.trip.pk]),
                         {"description": "x", "amount": "5", "paid_by": stranger.pk})
        self.assertEqual(Expense.objects.count(), 1)

    def test_register_login_logout(self):
        response = self.client.post(reverse("register"), {
            "username": "newbie", "password1": "a-Long-pass-9281", "password2": "a-Long-pass-9281"})
        self.assertRedirects(response, reverse("trip_list"))
        self.assertIn("tripsplit_session", response.cookies)
        self.assertEqual(Session.objects.count(), 1)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(reverse("login"), {"username": "owner", "password": "s3cret-pass-xyz"})
        self.assertRedirects(response, reverse("trip_list"))

    def test_full_owner_flow(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("trip_create"), {
            "destination": "Hill Town", "start_date": "2026-02-01", "end_date": "2026-02-04"})
        trip = Trip.objects.get(destination="Hill Town")
        self.assertEqual(trip.owner, self.owner)
        add = reverse("expense_add", args=[trip.pk])
        self.client.post(add, {"description": "early", "amount": "10"})
        self.assertFalse(trip.expenses.exists())  # members first
        self.client.post(reverse("member_add", args=[trip.pk]), {"name": "Asha"})
        self.client.post(reverse("member_add", args=[trip.pk]), {"name": " asha "})
        member = trip.members.get()
        self.client.post(add, {"description": "Cab", "amount": "250.50", "paid_by": member.pk})
        expense = trip.expenses.get()
        self.client.post(reverse("expense_edit", args=[trip.pk, expense.pk]),
                         {"description": "Taxi", "amount": "300", "paid_by": member.pk})
        expense.refresh_from_db()
        self.assertEqual((expense.description, expense.amount), ("Taxi", D("300.00")))
        self.client.post(reverse("member_remove", args=[trip.pk, member.pk]))
        self.assertTrue(trip.members.exists())  # payer cannot be removed
        delete = reverse("expense_delete", args=[trip.pk, expense.pk])
        self.client.get(delete)
        self.assertTrue(trip.expenses.exists())  # GET only asks for confirmation
        self.client.post(delete)
        self.assertFalse(trip.expenses.exists())

    def test_delete_trip_with_expenses(self):
        self.client.force_login(self.owner)
        self.client.post(reverse("trip_delete", args=[self.trip.pk]))
        self.assertFalse(Trip.objects.exists())
        self.assertFalse(Expense.objects.exists())

    def test_invalid_input(self):
        self.client.force_login(self.owner)
        for amount in ["0", "-5", "1.234", "abc", "NaN", "100000000"]:
            response = self.client.post(reverse("expense_add", args=[self.trip.pk]),
                                        {"description": "x", "amount": amount, "paid_by": self.m[0].pk})
            self.assertEqual(response.status_code, 200, amount)
        self.assertEqual(Expense.objects.count(), 1)
        response = self.client.post(reverse("trip_create"), {
            "destination": "Bad", "start_date": "2026-02-04", "end_date": "2026-02-01"})
        self.assertContains(response, "End date cannot be before")

    def test_isolation_settings_and_csrf(self):
        self.assertEqual(settings.SESSION_COOKIE_NAME, "tripsplit_session")
        self.assertEqual(settings.CSRF_COOKIE_NAME, "tripsplit_csrf")
        self.assertIsNone(settings.SESSION_COOKIE_DOMAIN)
        self.assertIsNone(settings.CSRF_COOKIE_DOMAIN)
        client = Client(enforce_csrf_checks=True)
        self.assertIn("tripsplit_csrf", client.get(reverse("login")).cookies)
        self.assertEqual(client.post(reverse("login"), {}).status_code, 403)
