"""Temporary end-to-end demo flow test. Delete after demo is verified."""
import frappe
import traceback


def reset():
	"""Wipe demo data so we can re-run cleanly."""
	for dt in [
		"Sales Invoice",
		"Clinical Procedure",
		"Observation",
		"Service Request",
		"Patient Encounter",
	]:
		for r in frappe.get_all(dt, filters={"docstatus": ["!=", 2]}, pluck="name"):
			doc = frappe.get_doc(dt, r)
			if doc.docstatus == 1:
				try:
					doc.cancel()
				except Exception:
					pass
			try:
				frappe.delete_doc(dt, r, force=1, ignore_permissions=True)
			except Exception as e:
				print(f"  could not delete {dt}/{r}: {e}")
	frappe.db.commit()
	print("Reset done.")


def run():
	reset()
	results = {}

	appt = frappe.get_all("Patient Appointment", filters={"patient": "Mona Salem"}, pluck="name")
	if not appt:
		# Re-seed
		from corex_healthcare.patches.v0_0_1 import seed_demo_patients
		seed_demo_patients.execute()
		frappe.db.commit()
		appt = frappe.get_all("Patient Appointment", filters={"patient": "Mona Salem"}, pluck="name")
	results["appointment"] = appt[0] if appt else None
	print(f"Appointment: {results['appointment']}")

	# Create Encounter with one procedure
	enc = frappe.new_doc("Patient Encounter")
	enc.appointment = appt[0]
	enc.patient = "Mona Salem"
	enc.practitioner = "Dr. Ahmad Khalil"
	enc.medical_department = "Dental"
	enc.company = "Dev Company"
	enc.encounter_date = frappe.utils.today()
	enc.encounter_time = "10:00:00"
	enc.append("custom_dental_procedures", {
		"tooth": "36",
		"procedure_template": "Composite Filling",
		"rate": 150,
		"notes": "Mesial caries demo",
	})
	enc.insert(ignore_permissions=True)
	frappe.db.commit()
	results["encounter"] = enc.name
	print(f"Encounter saved: {enc.name}")

	# Send imaging request
	from corex_healthcare.api import create_dental_imaging_request, process_imaging_request
	try:
		sr = create_dental_imaging_request(enc.name, "21", "Periapical X-Ray")
		frappe.db.commit()
		results["service_request"] = sr["name"]
		print(f"Service Request: {sr}")
	except Exception as e:
		results["sr_error"] = f"{type(e).__name__}: {e}"
		print(f"SR FAIL: {e}")
		traceback.print_exc()

	if "service_request" in results:
		try:
			pr = process_imaging_request(results["service_request"], "/files/sample.png", "demo finding")
			frappe.db.commit()
			results["observation"] = pr["observation"]
			print(f"Observation: {pr}")
		except Exception as e:
			results["obs_error"] = f"{type(e).__name__}: {e}"
			print(f"Process FAIL: {e}")
			traceback.print_exc()

	# Add second procedure
	enc.reload()
	enc.append("custom_dental_procedures", {
		"tooth": "21",
		"procedure_template": "Root Canal Treatment",
		"rate": 800,
		"notes": "RCT after PA",
	})
	enc.save(ignore_permissions=True)
	frappe.db.commit()

	# Submit
	try:
		enc.submit()
		frappe.db.commit()
		results["submitted"] = True
		print(f"Encounter submitted")
	except Exception as e:
		results["submit_error"] = f"{type(e).__name__}: {e}"
		print(f"Submit FAIL: {e}")
		traceback.print_exc()

	# Verify
	cps = frappe.get_all("Clinical Procedure",
		filters={"appointment": appt[0]},
		fields=["name", "procedure_template", "status", "docstatus", "invoiced"])
	print(f"Clinical Procedures ({len(cps)}):")
	for cp in cps:
		print(f"  {cp.name}: {cp.procedure_template} status={cp.status} docstatus={cp.docstatus} invoiced={cp.invoiced}")
	results["procedures"] = cps

	si = frappe.get_all("Sales Invoice",
		filters={"patient": "Mona Salem", "docstatus": 0},
		fields=["name", "grand_total", "status"], order_by="creation desc", limit=1)
	if si:
		si_doc = frappe.get_doc("Sales Invoice", si[0].name)
		print(f"Sales Invoice {si_doc.name}: grand_total={si_doc.grand_total}")
		for it in si_doc.items:
			print(f"  {it.item_code}: qty={it.qty} rate={it.rate} amount={it.amount} ref={it.reference_dt}/{it.reference_dn}")
		results["sales_invoice"] = {"name": si_doc.name, "grand_total": si_doc.grand_total, "items": len(si_doc.items)}
	else:
		print("NO INVOICE")
		results["sales_invoice"] = None

	print("\n=== SUMMARY ===")
	for k, v in results.items():
		print(f"  {k}: {v}")
