from django.contrib import admin

from appointments.models import Appointment, Patient, Provider


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ("name", "specialty")
    search_fields = ("name", "specialty")


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("user", "phone_number", "date_of_birth")
    search_fields = ("user__username", "user__first_name", "user__last_name")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("patient", "provider", "scheduled_at", "status", "cancellation_reason")
    list_filter = ("status", "provider")
    date_hierarchy = "scheduled_at"
