from django.urls import path

from appointments import views

urlpatterns = [
    path("", views.appointment_list, name="appointment_list"),
    path("appointments/new/", views.appointment_create, name="appointment_create"),
    path("appointments/<int:pk>/cancel/", views.appointment_cancel, name="appointment_cancel"),
    path("providers/", views.provider_list, name="provider_list"),
]
