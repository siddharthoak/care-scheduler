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


class AppointmentCancelForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["cancellation_reason"]
        widgets = {
            "cancellation_reason": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Provide a brief reason for cancellation",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cancellation_reason"].required = True
