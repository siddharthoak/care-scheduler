from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from appointments.forms import AppointmentForm, CancelForm
from appointments.models import Appointment, Patient, Provider


def _current_patient(request) -> Patient:
    patient, _ = Patient.objects.get_or_create(user=request.user)
    return patient


@login_required
def appointment_list(request):
    patient = _current_patient(request)
    appointments = patient.appointments.select_related("provider")
    return render(request, "appointments/appointment_list.html", {"appointments": appointments})


@login_required
def appointment_create(request):
    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.patient = _current_patient(request)
            try:
                appointment.full_clean()
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                appointment.save()
                messages.success(request, "Appointment booked.")
                return redirect("appointment_list")
    else:
        form = AppointmentForm()
    return render(request, "appointments/appointment_form.html", {"form": form})


@login_required
def appointment_cancel(request, pk: int):
    patient = _current_patient(request)
    appointment = get_object_or_404(Appointment, pk=pk, patient=patient)
    if request.method == "POST":
        form = CancelForm(request.POST)
        if form.is_valid():
            try:
                appointment.cancel(form.cleaned_data["cancellation_reason"])
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, f"Appointment cancelled. Reason: {appointment.cancellation_reason}")
                return redirect("appointment_list")
    else:
        form = CancelForm()
    return render(request, "appointments/appointment_confirm_cancel.html", {"appointment": appointment, "form": form})


@login_required
def provider_list(request):
    providers = Provider.objects.all()
    return render(request, "appointments/provider_list.html", {"providers": providers})
