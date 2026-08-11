# care-scheduler

A small Django app for booking and cancelling patient appointments with
healthcare providers.

> **Note:** This repo exists as the *brownfield target repo* for the
> [confluence-pr-agent](../confluence-to-pr-agent) demo — an automation
> pipeline that reads a Confluence spec change and opens a PR against a real
> codebase. This app is deliberately a normal, already-working Django app
> (not one written by that agent) so the demo has something realistic to
> modify.

## Features

- Patients sign in and book an appointment with a provider at a given time.
- A provider can't be double-booked for the same time slot while an
  appointment is active (`appointments/models.py::Appointment.clean`, backed
  by a DB-level conditional unique constraint).
- Patients can cancel their own appointments; cancelling frees the slot.
- Django admin for managing providers/patients/appointments directly.

## Running locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env    # defaults are fine for local dev

python manage.py migrate
python manage.py seed_demo_data   # creates demo_patient / demo-password-123
python manage.py runserver
```

Visit http://localhost:8000, sign in as `demo_patient` / `demo-password-123`.

## Tests

```bash
source .venv/bin/activate
python -m pytest
```

## Project layout

```
care_scheduler/       Django project settings/urls/wsgi/asgi
appointments/          The one app: models, views, forms, templates, tests
  management/commands/  seed_demo_data
  migrations/
  templates/appointments/
  tests/
templates/registration/  login.html (Django auth)
```
