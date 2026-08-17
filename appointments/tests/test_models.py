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


def test_cancel_sets_status_cancelled_and_stores_reason():
    patient = _make_patient()
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    appt = Appointment.objects.create(
        patient=patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )

    appt.cancel(reason="Scheduling conflict")

    appt.refresh_from_db()
    assert appt.status == Appointment.Status.CANCELLED
    assert appt.cancellation_reason == "Scheduling conflict"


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


def test_appointment_booked_less_than_2_hours_away_is_rejected():
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    # 1 hour from now is less than 2 hours
    when = timezone.now() + timedelta(hours=1)
    patient = _make_patient("a")
    appt = Appointment(patient=patient, provider=provider, scheduled_at=when)
    with pytest.raises(ValidationError) as excinfo:
        appt.full_clean()
    assert "Appointments must be booked at least 2 hours in advance." in str(excinfo.value)


def test_appointment_booked_more_than_2_hours_away_is_accepted():
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    # 3 hours from now is more than 2 hours
    when = timezone.now() + timedelta(hours=3)
    patient = _make_patient("a")
    appt = Appointment(patient=patient, provider=provider, scheduled_at=when)
    appt.full_clean()  # should not raise


def test_existing_appointment_can_be_edited_without_rescheduling_even_within_2_hours():
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    # Create an appointment 3 hours away
    when = timezone.now() + timedelta(hours=3)
    patient = _make_patient("a")
    appt = Appointment.objects.create(patient=patient, provider=provider, scheduled_at=when)

    # Now let's simulate time has passed and the appointment is 1 hour away.
    # To do this without timezone mocking, we can update the scheduled_at to 1 hour away in the DB
    # directly using update/save without clean, representing time passing.
    Appointment.objects.filter(pk=appt.pk).update(scheduled_at=timezone.now() + timedelta(hours=1))
    appt.refresh_from_db()

    # If we edit something unrelated (e.g. reason), full_clean should NOT fail, because the scheduled_at hasn't changed from its DB value!
    appt.reason = "New reason"
    appt.full_clean()


def test_existing_appointment_rescheduled_to_less_than_2_hours_away_is_rejected():
    provider = Provider.objects.create(name="Dr. Test", specialty="General")
    # Create an appointment 3 hours away
    when = timezone.now() + timedelta(hours=3)
    patient = _make_patient("a")
    appt = Appointment.objects.create(patient=patient, provider=provider, scheduled_at=when)

    # Reschedule it to 1 hour away. This should be rejected because scheduled_at is changing.
    appt.scheduled_at = timezone.now() + timedelta(hours=1)
    with pytest.raises(ValidationError) as excinfo:
        appt.full_clean()
    assert "Appointments must be booked at least 2 hours in advance." in str(excinfo.value)
