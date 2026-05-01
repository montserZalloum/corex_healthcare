// Patient Encounter — Dental customizations
// - Tooth chart in dental_chart_html
// - Recent imaging strip in dental_imaging_html
// - Tooth click → procedure / imaging / history dialog
// - Realtime subscription for imaging updates

frappe.provide("corex");

frappe.ui.form.on("Patient Encounter", {
	refresh(frm) {
		corex.dental.maybe_render(frm);
	},
	medical_department(frm) {
		corex.dental.maybe_render(frm);
	},
	practitioner(frm) {
		setTimeout(() => corex.dental.maybe_render(frm), 200);
	},
	custom_dental_procedures(frm) {
		corex.dental.refresh_chart_annotations(frm);
	},
	onload_post_render(frm) {
		corex.dental.subscribe_realtime(frm);
	},
});

corex.dental = {
	is_dental(frm) {
		return frm.doc.medical_department === "Dental";
	},

	async maybe_render(frm) {
		if (!this.is_dental(frm)) return;
		if (!frm.fields_dict.dental_chart_html) return;

		if (!this._teeth_cache) {
			const r = await frappe.call({
				method: "corex_healthcare.api.get_teeth",
			});
			this._teeth_cache = r.message || [];
		}

		const wrapper = $(frm.fields_dict.dental_chart_html.wrapper);
		const annotations = this.compute_annotations(frm);

		if (!frm._dental_chart) {
			frm._dental_chart = new corex.DentalToothChart({
				container: wrapper.get(0),
				teeth: this._teeth_cache,
				annotations: annotations,
				selected: this.compute_selected_fdis(frm),
				onToothClick: (tooth) => corex.dental.open_tooth_dialog(frm, tooth),
			});
		} else {
			frm._dental_chart.setContainer(wrapper.get(0));
			frm._dental_chart.setTeeth(this._teeth_cache);
			frm._dental_chart.setAnnotations(annotations);
			frm._dental_chart.setSelected(this.compute_selected_fdis(frm));
		}
		frm._dental_chart.render();

		this.render_recent_imaging(frm);
	},

	compute_annotations(frm) {
		// Multi-status per tooth: a tooth can show both procedure + imaging dots.
		// Order matters — chart caps at 3 indicators, so list the most important first.
		const buckets = {};
		const push = (fdi, status) => {
			if (!fdi || !status) return;
			(buckets[fdi] = buckets[fdi] || new Set()).add(status);
		};

		(frm.doc.custom_dental_procedures || []).forEach((row) => {
			if (row.tooth) push(this.tooth_to_number(row.tooth), "procedure");
		});
		(frm._imaging_state || []).forEach((entry) => {
			if (entry.tooth) push(this.tooth_to_number(entry.tooth), entry.state);
		});

		const ORDER = ["procedure", "imaging-pending", "imaging-completed"];
		const out = {};
		Object.keys(buckets).forEach((fdi) => {
			out[fdi] = ORDER.filter((s) => buckets[fdi].has(s));
		});
		return out;
	},

	compute_selected_fdis(frm) {
		// A tooth is "selected" (filled solid) when at least one procedure entry
		// references it in the current session.
		const set = new Set();
		(frm.doc.custom_dental_procedures || []).forEach((row) => {
			if (row.tooth) set.add(this.tooth_to_number(row.tooth));
		});
		return [...set];
	},

	tooth_to_number(tooth_name) {
		// Tooth doc name == tooth_number (autoname=field:tooth_number)
		return tooth_name;
	},

	refresh_chart_annotations(frm) {
		if (frm._dental_chart) {
			frm._dental_chart.setAnnotations(this.compute_annotations(frm));
			frm._dental_chart.setSelected(this.compute_selected_fdis(frm));
		}
	},

	async render_recent_imaging(frm) {
		const wrapper = $(frm.fields_dict.dental_imaging_html.wrapper);
		if (!frm.doc.patient) {
			wrapper.html(`<div class="dental-empty-state">${__("Save the encounter to view imaging.")}</div>`);
			return;
		}
		const r = await frappe.call({
			method: "corex_healthcare.api.get_recent_imaging_for_patient",
			args: { patient: frm.doc.patient, limit: 10 },
		});
		const imagings = r.message || [];

		// Track imaging state (pending = SR not yet observed; completed = observation exists)
		// Pending requests come from a separate query
		const r2 = await frappe.call({
			method: "corex_healthcare.api.get_pending_imaging_requests",
			args: { encounter: frm.doc.name },
		});
		const pending = r2.message || [];

		frm._imaging_state = [
			...pending.map((sr) => ({ tooth: sr.dental_tooth, state: "imaging-pending" })),
			...imagings.map((o) => ({ tooth: o.dental_tooth, state: "imaging-completed" })),
		];
		this.refresh_chart_annotations(frm);

		if (!imagings.length) {
			wrapper.html(`<div class="dental-empty-state">${__("No imaging yet.")}</div>`);
			return;
		}
		const items = imagings.map((o) => {
			const file = o.result_attach || "";
			const tooth = o.dental_tooth || "—";
			const ago = frappe.datetime.comment_when(o.creation);
			const safe_file = frappe.utils.escape_html(file);
			return `
				<div class="dental-imaging-thumb" data-name="${o.name}" data-file="${safe_file}">
					<img src="${file || "/assets/frappe/images/default-image.png"}" alt="X-ray" />
					<div class="meta">
						<div class="tooth-num">${__("Tooth")} ${tooth}</div>
						<div class="when">${ago}</div>
					</div>
				</div>
			`;
		});
		wrapper.html(`<div class="dental-imaging-strip">${items.join("")}</div>`);
		wrapper.find(".dental-imaging-thumb").on("click", function () {
			const file = $(this).data("file");
			if (file) corex.dental.show_image_fullscreen(file);
		});
	},

	show_image_fullscreen(file_url) {
		const d = new frappe.ui.Dialog({
			title: __("Image"),
			size: "extra-large",
		});
		d.$body.html(`
			<div style="text-align: center;">
				<img src="${frappe.utils.escape_html(file_url)}"
					 style="max-width: 100%; max-height: 70vh; border-radius: 6px;" />
			</div>
		`);
		d.show();
	},

	subscribe_realtime(frm) {
		if (frm._dental_realtime_bound) return;
		frm._dental_realtime_bound = true;
		frappe.realtime.on("dental_imaging_updated", (payload) => {
			if (!payload || payload.patient !== frm.doc.patient) return;
			frappe.show_alert({
				message: __("X-ray ready for tooth {0}", [payload.tooth || "—"]),
				indicator: "green",
			});
			corex.dental.render_recent_imaging(frm);
		});
	},

	async open_tooth_dialog(frm, tooth) {
		// Defined in dental_dialog.js (Phase 4)
		if (corex.dental_dialog && corex.dental_dialog.open) {
			corex.dental_dialog.open(frm, tooth);
		} else {
			frappe.msgprint(__("Tooth selected: {0}", [tooth.tooth_number]));
		}
	},
};
