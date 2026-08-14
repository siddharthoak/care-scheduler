from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from appointments.forms import AppointmentCancelForm, AppointmentForm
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
        form = AppointmentCancelForm(request.POST)
        if form.is_valid():
            appointment.cancel(cancellation_reason=form.cleaned_data["cancellation_reason"])
            messages.success(request, "Appointment cancelled.")
            return redirect("appointment_list")
    else:
        form = AppointmentCancelForm()
    return render(
        request,
        "appointments/appointment_confirm_cancel.html",
        {"appointment": appointment, "form": form},
    )


@login_required
def provider_list(request):
    selected_specialty = request.GET.get("specialty", "").strip()
    providers = Provider.objects.all()
    if selected_specialty:
        providers = providers.filter(specialty=selected_specialty)

    specialties = Provider.objects.values_list("specialty", flat=True).distinct().order_by("specialty")

    return render(
        request,
        "appointments/provider_list.html",
        {
            "providers": providers,
            "specialties": specialties,
            "selected_specialty": selected_specialty,
        },
    )
