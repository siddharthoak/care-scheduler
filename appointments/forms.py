from __future__ import annotations

from django import forms

from appointments.models import Appointment


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["provider", "scheduled_at", "reason"]
        widgets = {
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
        }


class AppointmentCancelForm(forms.Form):
    cancellation_reason = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Why are you cancelling this appointment?"}),
        required=True,
        label="Reason for cancellation",
        help_text="Please provide a short reason for cancelling your appointment."
    )
