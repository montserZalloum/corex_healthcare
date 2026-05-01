"""Seed demo patients and a sample appointment for the dental demo."""
import frappe
from frappe.utils import today, add_days, getdate


PATIENTS = [
	# (first, last, sex, age_years, mobile)
	("Mona", "Salem", "Female", 28, "+966500000001"),
	("Khaled", "Othman", "Male", 45, "+966500000002"),
	("Sara", "Mahmoud", "Female", 8, "+966500000003"),
]


def execute():
	company = frappe.defaults.get_global_default("company")
	if not company:
		return

	_ensure_patients(company)
	_ensure_demo_appointment(company)
	frappe.db.commit()


def _ensure_patients(company):
	for first, last, sex, age, mobile in PATIENTS:
		existing = frappe.db.exists("Patient", {"first_name": first, "last_name": last})
		if existing:
			continue
		p = frappe.new_doc("Patient")
		p.first_name = first
		p.last_name = last
		p.sex = sex
		p.dob = add_days(today(), -int(age) * 365)
		p.status = "Active"
		p.email = f"{first.lower()}.{last.lower()}@example.test"
		p.mobile = mobile
		# Skip auto-creating a User account
		if p.meta.has_field("invite_user"):
			p.invite_user = 0
		p.flags.ignore_mandatory = True
		p.insert(ignore_permissions=True)


def _ensure_demo_appointment(company):
	mona = frappe.db.exists("Patient", {"first_name": "Mona", "last_name": "Salem"})
	if not mona:
		return
	if not frappe.db.exists("Healthcare Practitioner", "Dr. Ahmad Khalil"):
		return

	chair = frappe.db.exists(
		"Healthcare Service Unit", {"healthcare_service_unit_name": "Dental Chair 1"}
	)

	# Check if today's demo appointment already exists for Mona with Dr. Ahmad
	if frappe.db.exists(
		"Patient Appointment",
		{"patient": mona, "practitioner": "Dr. Ahmad Khalil", "appointment_date": today()},
	):
		return

	appt = frappe.new_doc("Patient Appointment")
	appt.patient = mona
	appt.practitioner = "Dr. Ahmad Khalil"
	appt.department = "Dental"
	appt.company = company
	appt.appointment_date = today()
	appt.appointment_time = "10:00:00"
	appt.duration = 30
	if chair:
		appt.service_unit = chair
	appt.status = "Scheduled"
	appt.appointment_type = None
	appt.flags.ignore_mandatory = True
	try:
		appt.insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "seed_demo_patients: appointment insert failed")
