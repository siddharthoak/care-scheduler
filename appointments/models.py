from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Provider(models.Model):
    name = models.CharField(max_length=200)
    specialty = models.CharField(max_length=200)
    bio = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.specialty})"


class Patient(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="patient")
    date_of_birth = models.DateField(null=True, blank=True)
    phone_number = models.CharField(max_length=32, blank=True)

    def __str__(self) -> str:
        return self.user.get_full_name() or self.user.username


class Appointment(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="appointments")
    provider = models.ForeignKey(Provider, on_delete=models.CASCADE, related_name="appointments")
    scheduled_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)
    reason = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scheduled_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "scheduled_at"],
                condition=models.Q(status="scheduled"),
                name="unique_active_provider_slot",
            )
        ]

    def __str__(self) -> str:
        return f"{self.patient} with {self.provider} at {self.scheduled_at:%Y-%m-%d %H:%M}"

    def clean(self) -> None:
        if self.status != self.Status.CANCELLED and self.scheduled_at:
            is_new_or_changed = True
            if self.pk:
                try:
                    original = Appointment.objects.get(pk=self.pk)
                    if original.scheduled_at == self.scheduled_at:
                        is_new_or_changed = False
                except Appointment.DoesNotExist:
                    pass

            if is_new_or_changed:
                if self.scheduled_at < timezone.now() + timedelta(hours=2):
                    raise ValidationError("Appointments must be booked at least 2 hours in advance.")

            conflict = (
                Appointment.objects.filter(
                    provider=self.provider,
                    scheduled_at=self.scheduled_at,
                    status=self.Status.SCHEDULED,
                )
                .exclude(pk=self.pk)
                .exists()
            )
            if conflict:
                raise ValidationError("This provider already has an appointment at that time.")

    def cancel(self, cancellation_reason: str = "") -> None:
        self.status = self.Status.CANCELLED
        self.cancellation_reason = cancellation_reason
        self.save(update_fields=["status", "cancellation_reason"])
