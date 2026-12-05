from django import forms

from .models import Expense, Member, Trip


class TripForm(forms.ModelForm):
    class Meta:
        model = Trip
        fields = ["destination", "start_date", "end_date"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "end_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "End date cannot be before the start date.")
        return data


class MemberForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = ["name"]

    def __init__(self, *args, trip, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.trip = trip

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if self.instance.trip.members.filter(name__iexact=name).exists():
            raise forms.ValidationError("A member with this name is already on the trip.")
        return name


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["description", "amount", "paid_by"]
        widgets = {"amount": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "inputmode": "decimal"})}

    def __init__(self, *args, trip, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.trip = trip
        self.fields["paid_by"].queryset = trip.members.all()
        self.fields["paid_by"].empty_label = "Choose who paid"
