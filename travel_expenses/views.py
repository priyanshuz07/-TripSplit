from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .calculations import ZERO, summarise
from .forms import ExpenseForm, MemberForm, TripForm
from .models import Trip


def own_trip(request, trip_id):
    """Every trip lookup goes through here: other users' trips are a 404."""
    return get_object_or_404(Trip, pk=trip_id, owner=request.user)


def register(request):
    if request.user.is_authenticated:
        return redirect("trip_list")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("trip_list")
    return render(request, "registration/register.html", {"form": form})


@login_required
def trip_list(request):
    trips = list(request.user.trips.prefetch_related("members"))
    # Separate queries so joining members and expenses cannot double-count totals.
    totals = {
        row["pk"]: row["total"]
        for row in request.user.trips.values("pk").annotate(total=Sum("expenses__amount"))
    }
    for trip in trips:
        trip.total = totals.get(trip.pk) or ZERO
        trip.theme = trip.pk % 4
    groups = [
        (label, [t for t in trips if t.status == status])
        for label, status in [("Happening now", "Ongoing"), ("Coming up", "Upcoming"), ("Previous trips", "Previous")]
    ]
    return render(request, "travel_expenses/trip_list.html", {"groups": groups, "trips": trips})


@login_required
def trip_form(request, trip_id=None):
    trip = own_trip(request, trip_id) if trip_id else Trip(owner=request.user)
    form = TripForm(request.POST or None, instance=trip)
    if request.method == "POST" and form.is_valid():
        trip = form.save()
        messages.success(request, "Trip saved.")
        return redirect("trip_detail", trip.pk)
    return render(request, "travel_expenses/form.html", {
        "form": form,
        "title": "Edit trip" if trip_id else "Plan a new trip",
        "cancel_trip": trip_id,
    })


def render_trip(request, trip, member_form=None, expense_form=None):
    members = list(trip.members.all())
    expenses = list(trip.expenses.select_related("paid_by"))
    context = summarise(members, expenses)
    context.update({
        "trip": trip,
        "members": members,
        "expenses": expenses,
        "member_form": member_form or MemberForm(trip=trip),
        "expense_form": expense_form or ExpenseForm(trip=trip),
    })
    return render(request, "travel_expenses/trip_detail.html", context)


@login_required
def trip_detail(request, trip_id):
    return render_trip(request, own_trip(request, trip_id))


@login_required
def trip_delete(request, trip_id):
    trip = own_trip(request, trip_id)
    if request.method == "POST":
        trip.delete()
        messages.success(request, "Trip deleted.")
        return redirect("trip_list")
    return render(request, "travel_expenses/confirm_delete.html", {
        "trip": trip, "what": f"the trip to {trip.destination}, with its members and expenses",
    })


@login_required
@require_POST
def member_add(request, trip_id):
    trip = own_trip(request, trip_id)
    form = MemberForm(request.POST, trip=trip)
    if not form.is_valid():
        return render_trip(request, trip, member_form=form)
    form.save()
    messages.success(request, "Member added. Shares have been recalculated.")
    return redirect("trip_detail", trip.pk)


@login_required
@require_POST
def member_remove(request, trip_id, member_id):
    trip = own_trip(request, trip_id)
    member = get_object_or_404(trip.members, pk=member_id)
    if member.expenses_paid.exists():
        messages.error(request, f"{member.name} has paid for expenses. Reassign or delete those first.")
    else:
        member.delete()
        messages.success(request, "Member removed. Shares have been recalculated.")
    return redirect("trip_detail", trip.pk)


@login_required
@require_POST
def expense_add(request, trip_id):
    trip = own_trip(request, trip_id)
    if not trip.members.exists():
        messages.error(request, "Add group members before recording expenses.")
        return redirect("trip_detail", trip.pk)
    form = ExpenseForm(request.POST, trip=trip)
    if not form.is_valid():
        return render_trip(request, trip, expense_form=form)
    form.save()
    messages.success(request, "Expense added.")
    return redirect("trip_detail", trip.pk)


@login_required
def expense_edit(request, trip_id, expense_id):
    trip = own_trip(request, trip_id)
    expense = get_object_or_404(trip.expenses, pk=expense_id)
    form = ExpenseForm(request.POST or None, instance=expense, trip=trip)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Expense updated.")
        return redirect("trip_detail", trip.pk)
    return render(request, "travel_expenses/form.html", {
        "form": form, "title": "Edit expense", "cancel_trip": trip.pk,
    })


@login_required
def expense_delete(request, trip_id, expense_id):
    trip = own_trip(request, trip_id)
    expense = get_object_or_404(trip.expenses, pk=expense_id)
    if request.method == "POST":
        expense.delete()
        messages.success(request, "Expense deleted.")
        return redirect("trip_detail", trip.pk)
    return render(request, "travel_expenses/confirm_delete.html", {
        "trip": trip, "what": f"the expense “{expense.description}” (₹{expense.amount})",
    })
