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

    resp = client.post(reverse("appointment_cancel", args=[appt.pk]), {"cancellation_reason": "Feeling better"})

    assert resp.status_code == 302
    appt.refresh_from_db()
    assert appt.status == Appointment.Status.CANCELLED
    assert appt.cancellation_reason == "Feeling better"


def test_appointment_cancel_requires_reason(client, user, provider):
    patient = Patient.objects.create(user=user)
    appt = Appointment.objects.create(
        patient=patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )
    client.force_login(user)

    # Post with empty reason
    resp = client.post(reverse("appointment_cancel", args=[appt.pk]), {"cancellation_reason": ""})

    assert resp.status_code == 200
    appt.refresh_from_db()
    assert appt.status == Appointment.Status.SCHEDULED
    assert appt.cancellation_reason == ""
    # Check form errors in context
    form = resp.context["form"]
    assert "cancellation_reason" in form.errors


def test_cannot_cancel_another_patients_appointment(client, user, provider):
    other_user = get_user_model().objects.create_user(username="other", password="pw")
    other_patient = Patient.objects.create(user=other_user)
    appt = Appointment.objects.create(
        patient=other_patient, provider=provider, scheduled_at=timezone.now() + timedelta(days=1)
    )
    client.force_login(user)

    resp = client.post(reverse("appointment_cancel", args=[appt.pk]))

    assert resp.status_code == 404


def test_can_book_appointment_when_provider_already_has_8_appointments_on_same_day(client, user, provider):
    client.force_login(user)
    when = timezone.now() + timedelta(days=3)
    
    # Book 8 appointments for this provider on that day
    for i in range(8):
        other_user = get_user_model().objects.create_user(username=f"other_{i}", password="pw")
        other_patient = Patient.objects.create(user=other_user)
        Appointment.objects.create(
            patient=other_patient,
            provider=provider,
            scheduled_at=when + timedelta(hours=i),
        )
        
    # Attempt to post a 9th appointment
    resp = client.post(
        reverse("appointment_create"),
        {
            "provider": provider.pk,
            "scheduled_at": (when + timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M"),
            "reason": "Excess Checkup",
        },
    )
    
    # Should redirect to the appointment list
    assert resp.status_code == 302
    assert resp.url == reverse("appointment_list")
    
    # And there should now be 9 active appointments
    assert Appointment.objects.filter(provider=provider, status=Appointment.Status.SCHEDULED).count() == 9


def test_provider_list_requires_login(client):
    resp = client.get(reverse("provider_list"))
    assert resp.status_code == 302
    assert resp.url.startswith(reverse("login"))


def test_provider_list_shows_all_providers(client, user):
    client.force_login(user)
    Provider.objects.all().delete()
    p1 = Provider.objects.create(name="Dr. Smith", specialty="Cardiology")
    p2 = Provider.objects.create(name="Dr. Jones", specialty="Pediatrics")

    resp = client.get(reverse("provider_list"))

    assert resp.status_code == 200
    providers_in_context = list(resp.context["providers"])
    assert p1 in providers_in_context
    assert p2 in providers_in_context
    assert list(resp.context["specialties"]) == ["Cardiology", "Pediatrics"]


def test_provider_list_filters_by_specialty(client, user):
    client.force_login(user)
    Provider.objects.all().delete()
    p1 = Provider.objects.create(name="Dr. Smith", specialty="Cardiology")
    p2 = Provider.objects.create(name="Dr. Jones", specialty="Pediatrics")

    # Filter for Cardiology
    resp = client.get(reverse("provider_list"), {"specialty": "Cardiology"})

    assert resp.status_code == 200
    providers_in_context = list(resp.context["providers"])
    assert p1 in providers_in_context
    assert p2 not in providers_in_context
    assert resp.context["selected_specialty"] == "Cardiology"


def test_provider_list_empty_filter_returns_all(client, user):
    client.force_login(user)
    Provider.objects.all().delete()
    p1 = Provider.objects.create(name="Dr. Smith", specialty="Cardiology")
    p2 = Provider.objects.create(name="Dr. Jones", specialty="Pediatrics")

    # Empty filter
    resp = client.get(reverse("provider_list"), {"specialty": ""})

    assert resp.status_code == 200
    providers_in_context = list(resp.context["providers"])
    assert p1 in providers_in_context
    assert p2 in providers_in_context
    assert resp.context["selected_specialty"] == ""


def test_appointment_create_rejects_less_than_2_hours_notice(client, user, provider):
    client.force_login(user)
    
    # 1 hour from now
    when = timezone.now() + timedelta(hours=1)
    
    resp = client.post(
        reverse("appointment_create"),
        {
            "provider": provider.pk,
            "scheduled_at": when.strftime("%Y-%m-%dT%H:%M"),
            "reason": "Emergency",
        },
    )
    
    # Validation should fail, so it returns 200 (render form with error) instead of redirecting (302)
    assert resp.status_code == 200
    assert not Appointment.objects.filter(provider=provider).exists()
    
    form = resp.context["form"]
    assert "__all__" in form.errors
    assert any("Appointments must be booked at least 2 hours in advance" in err for err in form.errors["__all__"])
