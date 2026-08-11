from __future__ import annotations

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from appointments.models import Appointment, Patient, Provider


class Command(BaseCommand):
    help = "Seeds a demo patient user, a couple of providers, and one appointment."

    def handle(self, *args, **options):
        User = get_user_model()

        user, created = User.objects.get_or_create(
            username="demo_patient", defaults={"first_name": "Dana", "last_name": "Demo"}
        )
        if created:
            user.set_password("demo-password-123")
            user.save()
            self.stdout.write(self.style.SUCCESS("Created user demo_patient / demo-password-123"))

        patient, _ = Patient.objects.get_or_create(user=user, defaults={"phone_number": "555-0100"})

        provider1, _ = Provider.objects.get_or_create(
            name="Dr. Amara Okafor",
            defaults={"specialty": "Family Medicine", "bio": "General primary care."},
        )
        provider2, _ = Provider.objects.get_or_create(
            name="Dr. Lena Petrov",
            defaults={"specialty": "Cardiology", "bio": "Heart health and prevention."},
        )

        Appointment.objects.get_or_create(
            patient=patient,
            provider=provider1,
            scheduled_at=timezone.now() + timedelta(days=3),
            defaults={"reason": "Annual checkup"},
        )

        self.stdout.write(self.style.SUCCESS("Demo data seeded."))
