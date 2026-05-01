// Service Request — Radiology Technician customizations.
// When the SR is for an Observation Template (imaging) and active, show
// "Process Request" so the technician can upload an X-ray and complete it.

frappe.ui.form.on("Service Request", {
	refresh(frm) {
		add_process_button(frm);
	},
});

function user_is_radiology_tech() {
	const roles = frappe.user_roles || frappe.boot.user.roles || [];
	return (
		roles.includes("Radiology Technician") ||
		roles.includes("System Manager") ||
		roles.includes("Healthcare Administrator")
	);
}

function add_process_button(frm) {
	if (frm.is_new()) return;
	if (frm.doc.template_dt !== "Observation Template") return;
	if (frm.doc.status === "Completed" || frm.doc.status === "Revoked") return;
	if (!user_is_radiology_tech()) return;

	frm.add_custom_button(__("Process Request"), () => open_process_dialog(frm), null);
	frm.change_custom_button_type(__("Process Request"), null, "primary");
}

function open_process_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Process Imaging Request — Tooth {0}", [frm.doc.dental_tooth || "—"]),
		size: "large",
		fields: [
			{
				fieldname: "file_url",
				label: __("X-Ray Image"),
				fieldtype: "Attach Image",
				reqd: 1,
				description: __("Drag and drop or click to upload."),
			},
			{
				fieldname: "findings",
				label: __("Findings / Notes (optional)"),
				fieldtype: "Small Text",
			},
		],
		primary_action_label: __("Complete & Notify Dentist"),
		primary_action(values) {
			if (!values.file_url) {
				frappe.show_alert({ message: __("Please upload an image first."), indicator: "orange" });
				return;
			}
			frappe.call({
				method: "corex_healthcare.api.process_imaging_request",
				args: {
					service_request: frm.doc.name,
					file_url: values.file_url,
					findings: values.findings || "",
				},
				freeze: true,
				freeze_message: __("Saving observation and notifying dentist…"),
				callback: (r) => {
					if (r.message) {
						frappe.show_alert({
							message: __("Imaging completed. Observation: {0}", [r.message.observation]),
							indicator: "green",
						});
						d.hide();
						frm.reload_doc();
					}
				},
			});
		},
	});
	d.show();
}
