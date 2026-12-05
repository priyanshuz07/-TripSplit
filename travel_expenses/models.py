from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Trip(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trips")
    destination = models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="trip_ends_after_start",
            )
        ]

    def __str__(self):
        return self.destination

    @property
    def status(self):
        today = timezone.localdate()
        if self.end_date < today:
            return "Previous"
        if self.start_date > today:
            return "Upcoming"
        return "Ongoing"


class Member(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="members")
    name = models.CharField(max_length=60)

    class Meta:
        ordering = ["pk"]
        constraints = [models.UniqueConstraint(fields=["trip", "name"], name="unique_member_per_trip")]

    def __str__(self):
        return self.name

    @property
    def initials(self):
        return "".join(word[0] for word in self.name.split()[:2]).upper()

    @property
    def colour(self):
        return (self.pk or 0) % 5


class Expense(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="expenses")
    description = models.CharField(max_length=120)
    amount = models.DecimalField(
        "Amount (INR)", max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    # RESTRICT: a payer cannot be removed on their own, but deleting a whole trip still works.
    paid_by = models.ForeignKey(Member, on_delete=models.RESTRICT, related_name="expenses_paid")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="expense_amount_positive")
        ]

    def __str__(self):
        return self.description

    def clean(self):
        if self.paid_by_id and self.trip_id and self.paid_by.trip_id != self.trip_id:
            raise ValidationError({"paid_by": "The payer must be a member of this trip."})
