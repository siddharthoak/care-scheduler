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

    resp = client.post(reverse("appointment_cancel", args=[appt.pk]))

    assert resp.status_code == 302
    appt.refresh_from_db()
    assert appt.status == Appointment.Status.CANCELLED


def test_cannot_cancel_another_patients_appointment(client, user, provider):
    other_user = get_user_model().objects.create_user(username="other", password="pw")
    other_patient = Patient.objects.create(user=other_user)
    appt = Appointment.objects.create(
        patient=other_patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )
    client.force_login(user)

    resp = client.post(reverse("appointment_cancel", args=[appt.pk]))

    assert resp.status_code == 404


def test_appointment_create_view_enforces_daily_cap(client, user, provider):
    # Book 8 scheduled appointments on the same day for this provider
    base_time = timezone.now().replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(days=5)
    for i in range(8):
        patient_user = get_user_model().objects.create_user(username=f"view_pat_{i}", password="pw")
        patient = Patient.objects.create(user=patient_user)
        appt_time = base_time + timedelta(hours=i)
        Appointment.objects.create(patient=patient, provider=provider, scheduled_at=appt_time)

    # Attempt to book a 9th appointment on the same calendar day via the view
    client.force_login(user)
    ninth_time = base_time + timedelta(hours=9)
    resp = client.post(
        reverse("appointment_create"),
        {
            "provider": provider.pk,
            "scheduled_at": ninth_time.strftime("%Y-%m-%dT%H:%M"),
            "reason": "9th Visit",
        },
    )

    # It should not redirect (should stay on the form page with code 200)
    assert resp.status_code == 200
    form = resp.context["form"]
    assert not form.is_valid()
    # Non-field errors should contain the validation error message
    assert any(
        "maximum of 8 scheduled appointments" in error
        for error in form.non_field_errors()
    )

