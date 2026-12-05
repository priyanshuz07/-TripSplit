from django.contrib import admin

from .models import Expense, Member, Trip

admin.site.register([Trip, Member, Expense])
