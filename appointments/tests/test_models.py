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

    appt.cancel()

    appt.refresh_from_db()
    assert appt.status == Appointment.Status.CANCELLED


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
    first.cancel()

    patient_b = _make_patient("b")
    second = Appointment(patient=patient_b, provider=provider, scheduled_at=when)
    second.full_clean()  # should not raise


def test_daily_appointment_cap_is_enforced():
    provider = Provider.objects.create(name="Dr. Cap", specialty="General")
    base_time = timezone.now().replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(days=5)

    # Book 8 scheduled appointments for the same calendar day (at different times)
    for i in range(8):
        patient = _make_patient(f"pat_{i}")
        appt_time = base_time + timedelta(hours=i)
        Appointment.objects.create(patient=patient, provider=provider, scheduled_at=appt_time)

    # Attempt to book a 9th appointment on the same calendar day
    extra_patient = _make_patient("extra_pat")
    ninth_time = base_time + timedelta(hours=9)
    ninth_appt = Appointment(patient=extra_patient, provider=provider, scheduled_at=ninth_time)

    with pytest.raises(ValidationError, match="maximum of 8 scheduled appointments"):
        ninth_appt.full_clean()


def test_cancelled_appointments_do_not_count_towards_cap():
    provider = Provider.objects.create(name="Dr. Cap2", specialty="General")
    base_time = timezone.now().replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(days=5)

    appointments = []
    # Book 8 scheduled appointments for the same calendar day
    for i in range(8):
        patient = _make_patient(f"pat2_{i}")
        appt_time = base_time + timedelta(hours=i)
        appt = Appointment.objects.create(patient=patient, provider=provider, scheduled_at=appt_time)
        appointments.append(appt)

    # Cancel one appointment to free up a slot
    appointments[0].cancel()

    # Now booking another appointment on the same calendar day should be allowed
    extra_patient = _make_patient("extra_pat2")
    ninth_time = base_time + timedelta(hours=9)
    ninth_appt = Appointment(patient=extra_patient, provider=provider, scheduled_at=ninth_time)
    ninth_appt.full_clean()  # Should not raise ValidationError

