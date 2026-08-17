from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from appointments.models import Appointment, Patient, Provider

pytestmark = pytest.mark.django_db


def _make_patient(username: str = "pat") -> Patient:
    user = get_user_model().objects.create_user(username=username, password="pw")
    return Patient.objects.create(user=user)


def test_appointment_str_includes_patient_and_provider():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    appt = Appointment.objects.create(
        patient=patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )

    assert patient.user.username in str(appt)
    assert provider.name in str(appt)


def test_cancel_sets_status_cancelled():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    appt = Appointment.objects.create(
        patient=patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )

    appt.cancel("Need to reschedule")

    appt.refresh_from_db()
    assert appt.status == Appointment.Status.CANCELLED
    assert appt.cancellation_reason == "Need to reschedule"


def test_cancel_requires_reason():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    appt = Appointment.objects.create(
        patient=patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )

    with pytest.raises(ValidationError) as exc_info:
        appt.cancel("")
    assert "A cancellation reason is required." in str(exc_info.value)

    with pytest.raises(ValidationError) as exc_info:
        appt.cancel("   ")
    assert "A cancellation reason is required." in str(exc_info.value)


def test_double_booking_same_provider_and_time_is_rejected():
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    when = timezone.now() + timedelta(days=1)

    patient_a = _make_patient("a")
    Appointment.objects.create(patient=patient_a, provider=provider, scheduled_at=when)

    patient_b = _make_patient("b")
    conflicting = Appointment(patient=patient_b, provider=provider, scheduled_at=when)

    with pytest.raises(ValidationError):
        conflicting.full_clean()


def test_cancelled_slot_can_be_rebooked():
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    when = timezone.now() + timedelta(days=1)

    patient_a = _make_patient("a")
    first = Appointment.objects.create(patient=patient_a, provider=provider, scheduled_at=when)
    first.cancel("Patient cancelled")

    patient_b = _make_patient("b")
    second = Appointment(patient=patient_b, provider=provider, scheduled_at=when)
    second.full_clean()  # should not raise
