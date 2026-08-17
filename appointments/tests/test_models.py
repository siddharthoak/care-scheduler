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

    appt.cancel("Schedule conflict")

    appt.refresh_from_db()
    assert appt.status == Appointment.Status.CANCELLED
    assert appt.cancellation_reason == "Schedule conflict"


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


def test_provider_can_be_booked_for_more_than_8_appointments_on_same_day():
    provider = Provider.objects.create(name="Dr. Test Limit", specialty="General")
    when = timezone.now() + timedelta(days=2)
    # Book 8 appointments for this provider on the same day
    for i in range(8):
        patient = _make_patient(f"pat_{i}")
        # Make sure they are at different times so we don't trigger the double-booking validation
        appt_time = when + timedelta(hours=i)
        Appointment.objects.create(patient=patient, provider=provider, scheduled_at=appt_time)
        
    # Attempt to book a 9th appointment on the same day (should succeed now)
    patient_9 = _make_patient("pat_9")
    appt_time_9 = when + timedelta(hours=8)
    excess_appt = Appointment(patient=patient_9, provider=provider, scheduled_at=appt_time_9)
    
    excess_appt.full_clean()  # should not raise any ValidationError
    excess_appt.save()


def test_appointment_admin_includes_cancellation_reason():
    from django.contrib import admin
    from appointments.admin import AppointmentAdmin

    appointment_admin = admin.site._registry[Appointment]
    assert "cancellation_reason" in appointment_admin.list_display


def test_appointment_less_than_2_hours_notice_raises_validation_error():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    
    # 1 hour and 55 minutes from now
    when = timezone.now() + timedelta(hours=1, minutes=55)
    appt = Appointment(patient=patient, provider=provider, scheduled_at=when)
    
    with pytest.raises(ValidationError, match="Appointments must be booked at least 2 hours in advance"):
        appt.full_clean()


def test_appointment_at_least_2_hours_notice_passes_validation():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    
    # Exactly 2 hours and 5 minutes from now to avoid microsecond racing
    when = timezone.now() + timedelta(hours=2, minutes=5)
    appt = Appointment(patient=patient, provider=provider, scheduled_at=when)
    appt.full_clean()  # should not raise


def test_updating_existing_appointment_within_2_hours_does_not_raise_error():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    
    # Originally booked for 1 hour from now (direct save bypasses clean/full_clean)
    appt_soon = Appointment.objects.create(
        patient=patient,
        provider=provider,
        scheduled_at=timezone.now() + timedelta(hours=1),
        reason="Initial reason"
    )
    
    # Updating reason but scheduled_at is unchanged should NOT raise validation error
    appt_soon.reason = "Updated reason"
    appt_soon.full_clean()  # should not raise


def test_rescheduling_existing_appointment_to_less_than_2_hours_raises_error():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    
    # Originally booked for 4 hours from now
    appt = Appointment.objects.create(
        patient=patient,
        provider=provider,
        scheduled_at=timezone.now() + timedelta(hours=4),
        reason="Initial reason"
    )
    
    # Attempt to reschedule to 1 hour from now should raise ValidationError
    appt.scheduled_at = timezone.now() + timedelta(hours=1)
    with pytest.raises(ValidationError, match="Appointments must be booked at least 2 hours in advance"):
        appt.full_clean()
