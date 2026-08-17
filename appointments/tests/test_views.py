from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from appointments.models import Appointment, Patient, Provider

pytestmark = pytest.mark.django_db


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(username="pat", password="pw")


@pytest.fixture
def provider(db):
    return Provider.objects.create(name="Dr. Test", specialty="General")


def test_appointment_list_requires_login(client):
    resp = client.get(reverse("appointment_list"))
    assert resp.status_code == 302
    assert resp.url.startswith(reverse("login"))


def test_appointment_list_only_shows_own_appointments(client, user, provider):
    other_user = get_user_model().objects.create_user(username="other", password="pw")
    other_patient = Patient.objects.create(user=other_user)
    Appointment.objects.create(
        patient=other_patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )

    client.force_login(user)
    resp = client.get(reverse("appointment_list"))

    assert resp.status_code == 200
    assert list(resp.context["appointments"]) == []


def test_appointment_create_books_for_current_user(client, user, provider):
    client.force_login(user)
    when = timezone.now() + timedelta(days=2)

    resp = client.post(
        reverse("appointment_create"),
        {
            "provider": provider.pk,
            "scheduled_at": when.strftime("%Y-%m-%dT%H:%M"),
            "reason": "Checkup",
        },
    )

    assert resp.status_code == 302
    appt = Appointment.objects.get()
    assert appt.patient.user == user
    assert appt.provider == provider


def test_appointment_cancel_marks_status_cancelled(client, user, provider):
    patient = Patient.objects.create(user=user)
    appt = Appointment.objects.create(
        patient=patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )
    client.force_login(user)

    resp = client.post(reverse("appointment_cancel", args=[appt.pk]), {"cancellation_reason": "Feeling sick"})

    assert resp.status_code == 302
    appt.refresh_from_db()
    assert appt.status == Appointment.Status.CANCELLED
    assert appt.cancellation_reason == "Feeling sick"


def test_appointment_cancel_requires_reason(client, user, provider):
    patient = Patient.objects.create(user=user)
    appt = Appointment.objects.create(
        patient=patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )
    client.force_login(user)

    # Empty cancellation reason
    resp = client.post(reverse("appointment_cancel", args=[appt.pk]), {"cancellation_reason": ""})

    assert resp.status_code == 200
    appt.refresh_from_db()
    assert appt.status == Appointment.Status.SCHEDULED
    assert "This field is required." in resp.content.decode()


def test_cannot_cancel_another_patients_appointment(client, user, provider):
    other_user = get_user_model().objects.create_user(username="other", password="pw")
    other_patient = Patient.objects.create(user=other_user)
    appt = Appointment.objects.create(
        patient=other_patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )
    client.force_login(user)

    resp = client.post(reverse("appointment_cancel", args=[appt.pk]))

    assert resp.status_code == 404


def test_appointment_create_rejects_less_than_2_hours_away(client, user, provider):
    client.force_login(user)
    when = timezone.now() + timedelta(hours=1)

    resp = client.post(
        reverse("appointment_create"),
        {
            "provider": provider.pk,
            "scheduled_at": when.strftime("%Y-%m-%dT%H:%M"),
            "reason": "Checkup",
        },
    )

    # Should return 200 (form invalid) and include the error message
    assert resp.status_code == 200
    assert "Appointments must be booked at least 2 hours in advance." in resp.content.decode()
    assert not Appointment.objects.exists()


def test_appointment_create_accepts_more_than_2_hours_away(client, user, provider):
    client.force_login(user)
    # Using 3 hours to be safe from timing/execution delays
    when = timezone.now() + timedelta(hours=3)

    resp = client.post(
        reverse("appointment_create"),
        {
            "provider": provider.pk,
            "scheduled_at": when.strftime("%Y-%m-%dT%H:%M"),
            "reason": "Checkup",
        },
    )

    assert resp.status_code == 302
    assert Appointment.objects.count() == 1
    appt = Appointment.objects.get()
    assert appt.patient.user == user
    assert appt.provider == provider
