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


def test_provider_max_8_appointments_on_same_day():
    provider = Provider.objects.create(name="Dr. Test Limit", specialty="General")
    when = timezone.now() + timedelta(days=2)
    # Book 8 appointments for this provider on the same day
    for i in range(8):
        patient = _make_patient(f"pat_{i}")
        # Make sure they are at different times so we don't trigger the double-booking validation
        appt_time = when + timedelta(hours=i)
        Appointment.objects.create(patient=patient, provider=provider, scheduled_at=appt_time)
        
    # Attempt to book a 9th appointment on the same day
    patient_9 = _make_patient("pat_9")
    appt_time_9 = when + timedelta(hours=8)
    excess_appt = Appointment(patient=patient_9, provider=provider, scheduled_at=appt_time_9)
    
    with pytest.raises(ValidationError) as exc_info:
        excess_appt.full_clean()
    assert "maximum of 8 scheduled appointments" in str(exc_info.value)

    # Attempt to book an appointment on a different day (should succeed)
    different_day = when + timedelta(days=1)
    ok_appt = Appointment(patient=patient_9, provider=provider, scheduled_at=different_day)
    ok_appt.full_clean()  # should not raise

    # If one of the 8 appointments is cancelled, we should be able to book another one
    first_appt = Appointment.objects.filter(provider=provider, status=Appointment.Status.SCHEDULED).first()
    first_appt.cancel()
    
    excess_appt.full_clean()  # should now succeed
