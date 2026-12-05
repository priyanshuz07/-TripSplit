from django.urls import path

from . import views

urlpatterns = [
    path("", views.trip_list, name="trip_list"),
    path("accounts/register/", views.register, name="register"),
    path("trips/new/", views.trip_form, name="trip_create"),
    path("trips/<int:trip_id>/", views.trip_detail, name="trip_detail"),
    path("trips/<int:trip_id>/edit/", views.trip_form, name="trip_edit"),
    path("trips/<int:trip_id>/delete/", views.trip_delete, name="trip_delete"),
    path("trips/<int:trip_id>/members/add/", views.member_add, name="member_add"),
    path("trips/<int:trip_id>/members/<int:member_id>/remove/", views.member_remove, name="member_remove"),
    path("trips/<int:trip_id>/expenses/add/", views.expense_add, name="expense_add"),
    path("trips/<int:trip_id>/expenses/<int:expense_id>/edit/", views.expense_edit, name="expense_edit"),
    path("trips/<int:trip_id>/expenses/<int:expense_id>/delete/", views.expense_delete, name="expense_delete"),
]
