import secrets
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from travel_expenses.models import Trip

DESTINATION = "Coral Cove (sample trip)"
MEMBERS = ["Asha Rao", "Kabir Sen", "Meera Iyer", "Rohan Das"]
EXPENSES = [
    ("Beach cottage, 3 nights", "18000.00", 0),
    ("Return train tickets", "6420.00", 1),
    ("Seafood dinner", "3275.50", 2),
    ("Scooter rental", "2400.00", 3),
    ("Kayaking session", "1999.75", 1),
]


class Command(BaseCommand):
    help = "Load a fictional trip with four members and five expenses."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo", help="Owner of the sample trip.")

    @transaction.atomic
    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(username=options["username"])
        if created:
            password = secrets.token_urlsafe(9)
            user.set_password(password)
            user.save()
            self.stdout.write(f"Created user '{user.username}' with password: {password}")
        else:
            self.stdout.write(f"Using existing user '{user.username}' (password unchanged).")
        if user.trips.filter(destination=DESTINATION).exists():
            self.stdout.write("Sample trip already exists; nothing added.")
            return
        trip = Trip.objects.create(
            owner=user, destination=DESTINATION,
            start_date=date(2026, 10, 9), end_date=date(2026, 10, 12),
        )
        members = [trip.members.create(name=name) for name in MEMBERS]
        for description, amount, payer in EXPENSES:
            trip.expenses.create(description=description, amount=Decimal(amount), paid_by=members[payer])
        self.stdout.write(self.style.SUCCESS("Sample trip loaded."))
