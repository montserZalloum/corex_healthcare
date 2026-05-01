// Dental Tooth Chart — anatomical SVG renderer (FDI numbering)
//
// Layout: 32 permanent teeth (+ 20 primary teeth in DOM, hidden by CSS)
// arranged in four curved quadrants around vertical/horizontal midlines.
// Internally each tooth carries both Palmer and FDI codes; the visible label
// is FDI by default. Switch via `labelMode: "PALMER"` if needed.
//
// Backwards compatibility:
//   - Accepts either `container` (DOM node) or `wrapper` (jQuery) at construct time.
//   - Annotation values may be a single status string OR an array of statuses.
//   - `updateAnnotations()` is preserved as an alias for `setAnnotations()`.
//   - Exposed as both `corex.DentalToothChart` and `window.DentalToothChart`.
//
// Usage:
//   const chart = new corex.DentalToothChart({
//       wrapper: $element,                        // jQuery (legacy) OR
//       container: domNode,                       // raw DOM (new)
//       teeth: [...],                             // get_teeth payload (must include tooth_name_ar)
//       onToothClick: (tooth, fdi, el) => {...},  // tooth = original metadata row
//       annotations: { "36": ["procedure"] },     // OR { "36": "procedure" }
//       showPrimary: false,                       // optional, default false
//       labelMode: "FDI",                         // "FDI" or "PALMER"
//   });
//   chart.render();
//   chart.setAnnotations({ "21": ["imaging-pending"] });
//   chart.setSelected(["36", "46"]);

frappe.provide("corex");

(function () {
	const SVG_NS = "http://www.w3.org/2000/svg";
	const MID_X = 250;
	const MID_Y = 350;

	// Upper Right quadrant — canonical geometry. Other 3 quadrants are mirrored.
	// viewBox is 0 0 500 700.
	const UR_PERMANENT = [
		{ palmer: "1", x: 222, y: 48, w: 30, h: 34 },
		{ palmer: "2", x: 178, y: 62, w: 30, h: 34 },
		{ palmer: "3", x: 138, y: 92, w: 32, h: 36 },
		{ palmer: "4", x: 108, y: 130, w: 34, h: 36 },
		{ palmer: "5", x: 90, y: 175, w: 36, h: 38 },
		{ palmer: "6", x: 84, y: 223, w: 40, h: 40 },
		{ palmer: "7", x: 88, y: 275, w: 40, h: 40 },
		{ palmer: "8", x: 96, y: 325, w: 38, h: 40 },
	];

	const UR_PRIMARY = [
		{ palmer: "A", x: 236, y: 118, w: 22, h: 24 },
		{ palmer: "B", x: 213, y: 138, w: 22, h: 24 },
		{ palmer: "C", x: 194, y: 163, w: 24, h: 26 },
		{ palmer: "D", x: 184, y: 195, w: 26, h: 28 },
		{ palmer: "E", x: 184, y: 233, w: 28, h: 30 },
	];

	const PALMER_TO_FDI = {
		UR1: "11", UR2: "12", UR3: "13", UR4: "14", UR5: "15", UR6: "16", UR7: "17", UR8: "18",
		UL1: "21", UL2: "22", UL3: "23", UL4: "24", UL5: "25", UL6: "26", UL7: "27", UL8: "28",
		LL1: "31", LL2: "32", LL3: "33", LL4: "34", LL5: "35", LL6: "36", LL7: "37", LL8: "38",
		LR1: "41", LR2: "42", LR3: "43", LR4: "44", LR5: "45", LR6: "46", LR7: "47", LR8: "48",
		URA: "51", URB: "52", URC: "53", URD: "54", URE: "55",
		ULA: "61", ULB: "62", ULC: "63", ULD: "64", ULE: "65",
		LLA: "71", LLB: "72", LLC: "73", LLD: "74", LLE: "75",
		LRA: "81", LRB: "82", LRC: "83", LRD: "84", LRE: "85",
	};

	const Q_NAMES = {
		UR: "Upper right",
		UL: "Upper left",
		LR: "Lower right",
		LL: "Lower left",
	};

	const mirrorX = (t) => ({ ...t, x: 2 * MID_X - t.x });
	const mirrorY = (t) => ({ ...t, y: 2 * MID_Y - t.y });
	const mirrorXY = (t) => mirrorY(mirrorX(t));

	function resolveContainer(opts) {
		// Accept either `container` (raw DOM) or legacy `wrapper` (jQuery / DOM)
		if (opts.container) {
			return opts.container.jquery ? opts.container.get(0) : opts.container;
		}
		if (opts.wrapper) {
			return opts.wrapper.jquery ? opts.wrapper.get(0) : opts.wrapper;
		}
		return null;
	}

	function normalizeAnnotations(input) {
		// Accept { tooth: "status" } OR { tooth: ["s1", "s2"] }; coerce to arrays.
		const out = {};
		Object.keys(input || {}).forEach((k) => {
			const v = input[k];
			if (v == null) return;
			out[k] = Array.isArray(v) ? v.filter(Boolean) : [v];
		});
		return out;
	}

	class DentalToothChart {
		constructor(opts) {
			opts = opts || {};
			this.container = resolveContainer(opts);
			this.teeth = opts.teeth || [];
			this.onToothClick = opts.onToothClick || (() => {});
			this.annotations = normalizeAnnotations(opts.annotations);
			this.selectedFdis = new Set(opts.selected || []);
			this.showPrimary = opts.showPrimary === true;
			this.labelMode = opts.labelMode === "PALMER" ? "PALMER" : "FDI";

			this._toothByFdi = {};
			this.teeth.forEach((t) => {
				if (t && t.tooth_number) this._toothByFdi[t.tooth_number] = t;
			});

			this.$root = null;
			this.$tooltip = null;
		}

		render() {
			if (!this.container) return;

			// Allow legacy callers to swap the wrapper between renders
			if (!this.container.parentNode && this._lastWrapperRef) {
				this.container = this._lastWrapperRef;
			}

			// Empty existing content
			while (this.container.firstChild) {
				this.container.removeChild(this.container.firstChild);
			}
			this.container.classList.add("dental-chart");

			const card = document.createElement("div");
			card.className = "dental-chart__card";
			const svg = this._buildSvg();
			card.appendChild(svg);
			this.container.appendChild(card);

			this.$root = svg;
			this.$tooltip = this._ensureTooltip();

			this._attachEvents();
			this._applyAnnotations();
			this._applySelection();
		}

		_buildSvg() {
			const svg = document.createElementNS(SVG_NS, "svg");
			svg.setAttribute("viewBox", "0 0 500 700");
			svg.setAttribute("class", "dental-chart__svg");
			svg.setAttribute("xmlns", SVG_NS);
			svg.setAttribute("role", "img");
			svg.setAttribute("aria-label", __("Dental chart"));

			// Midlines (vertical split around center to leave room for quadrant labels)
			svg.appendChild(this._line(250, 20, 250, 340, "midline"));
			svg.appendChild(this._line(250, 360, 250, 685, "midline"));
			svg.appendChild(this._line(30, 350, 470, 350, "midline"));

			// Quadrant labels (centered around midlines)
			svg.appendChild(this._text("UR", 180, 270, "q-label"));
			svg.appendChild(this._text("UL", 320, 270, "q-label"));
			svg.appendChild(this._text("LR", 180, 445, "q-label"));
			svg.appendChild(this._text("LL", 320, 445, "q-label"));

			// Corner labels (bilingual via translation)
			svg.appendChild(this._text(__("Upper"), 20, 32, "corner-label"));
			svg.appendChild(this._text(__("right"), 20, 48, "corner-label"));
			const tul1 = this._text(__("Upper"), 480, 32, "corner-label");
			tul1.setAttribute("text-anchor", "end");
			svg.appendChild(tul1);
			const tul2 = this._text(__("left"), 480, 48, "corner-label");
			tul2.setAttribute("text-anchor", "end");
			svg.appendChild(tul2);
			svg.appendChild(this._text(__("Lower"), 20, 664, "corner-label"));
			svg.appendChild(this._text(__("right"), 20, 680, "corner-label"));
			const tll1 = this._text(__("Lower"), 480, 664, "corner-label");
			tll1.setAttribute("text-anchor", "end");
			svg.appendChild(tll1);
			const tll2 = this._text(__("left"), 480, 680, "corner-label");
			tll2.setAttribute("text-anchor", "end");
			svg.appendChild(tll2);

			// Teeth group
			const g = document.createElementNS(SVG_NS, "g");
			g.setAttribute("class", "teeth");

			const all = [
				...UR_PERMANENT.map((t) => ({ ...t, q: "UR", primary: false })),
				...UR_PERMANENT.map(mirrorX).map((t) => ({ ...t, q: "UL", primary: false })),
				...UR_PERMANENT.map(mirrorY).map((t) => ({ ...t, q: "LR", primary: false })),
				...UR_PERMANENT.map(mirrorXY).map((t) => ({ ...t, q: "LL", primary: false })),
				...UR_PRIMARY.map((t) => ({ ...t, q: "UR", primary: true })),
				...UR_PRIMARY.map(mirrorX).map((t) => ({ ...t, q: "UL", primary: true })),
				...UR_PRIMARY.map(mirrorY).map((t) => ({ ...t, q: "LR", primary: true })),
				...UR_PRIMARY.map(mirrorXY).map((t) => ({ ...t, q: "LL", primary: true })),
			];

			all.forEach((t) => {
				const palmer = `${t.q}${t.palmer}`;
				const fdi = PALMER_TO_FDI[palmer];
				const meta = this._toothByFdi[fdi] || {};
				const nameEn = meta.tooth_name || `${Q_NAMES[t.q]} tooth ${t.palmer}`;
				const nameAr = meta.tooth_name_ar || "";

				const toothG = document.createElementNS(SVG_NS, "g");
				toothG.classList.add("tooth");
				if (t.primary) toothG.classList.add("primary");
				toothG.dataset.fdi = fdi;
				toothG.dataset.palmer = palmer;
				toothG.dataset.nameEn = nameEn;
				toothG.dataset.nameAr = nameAr;
				toothG.setAttribute("tabindex", "0");
				toothG.setAttribute("role", "button");
				toothG.setAttribute("aria-pressed", "false");
				toothG.setAttribute("aria-label", `${fdi} — ${nameEn}${nameAr ? " — " + nameAr : ""}`);

				const rect = document.createElementNS(SVG_NS, "rect");
				rect.setAttribute("x", t.x - t.w / 2);
				rect.setAttribute("y", t.y - t.h / 2);
				rect.setAttribute("width", t.w);
				rect.setAttribute("height", t.h);
				const r = Math.min(t.w, t.h) * 0.32;
				rect.setAttribute("rx", r);
				rect.setAttribute("ry", r);

				const label = document.createElementNS(SVG_NS, "text");
				label.setAttribute("x", t.x);
				label.setAttribute("y", t.y);
				label.textContent = this.labelMode === "PALMER" ? t.palmer : fdi;

				toothG.appendChild(rect);
				toothG.appendChild(label);
				g.appendChild(toothG);
			});

			svg.appendChild(g);
			return svg;
		}

		_line(x1, y1, x2, y2, cls) {
			const l = document.createElementNS(SVG_NS, "line");
			l.setAttribute("x1", x1);
			l.setAttribute("y1", y1);
			l.setAttribute("x2", x2);
			l.setAttribute("y2", y2);
			l.setAttribute("class", cls);
			return l;
		}

		_text(content, x, y, cls) {
			const t = document.createElementNS(SVG_NS, "text");
			t.setAttribute("x", x);
			t.setAttribute("y", y);
			t.setAttribute("class", cls);
			t.textContent = content;
			return t;
		}

		_ensureTooltip() {
			let el = document.getElementById("dental-chart-tooltip");
			if (!el) {
				el = document.createElement("div");
				el.id = "dental-chart-tooltip";
				el.className = "dental-chart__tooltip";
				el.setAttribute("role", "tooltip");
				document.body.appendChild(el);
			}
			return el;
		}

		_attachEvents() {
			const canHover = window.matchMedia && window.matchMedia("(hover: hover)").matches;

			this.$root.querySelectorAll(".tooth").forEach((el) => {
				el.addEventListener("click", () => this._handleClick(el));
				el.addEventListener("keydown", (e) => {
					if (e.key === " " || e.key === "Enter") {
						e.preventDefault();
						this._handleClick(el);
					}
				});

				if (canHover) {
					el.addEventListener("mouseenter", () => this._showTooltip(el));
					el.addEventListener("mouseleave", () => this._hideTooltip());
					el.addEventListener("mousemove", (e) => this._moveTooltip(e));
				}
			});
		}

		_handleClick(el) {
			const fdi = el.dataset.fdi;
			const tooth = this._toothByFdi[fdi] || { tooth_number: fdi };
			try {
				this.onToothClick(tooth, fdi, el);
			} catch (e) {
				console.error("DentalToothChart onToothClick handler error", e);
			}
		}

		_showTooltip(el) {
			if (!this.$tooltip) return;
			const fdi = el.dataset.fdi;
			const en = el.dataset.nameEn || "";
			const ar = el.dataset.nameAr || "";
			this.$tooltip.textContent = ar
				? `${fdi} — ${en} — ${ar}`
				: `${fdi} — ${en}`;
			this.$tooltip.classList.add("show");
		}

		_hideTooltip() {
			if (this.$tooltip) this.$tooltip.classList.remove("show");
		}

		_moveTooltip(e) {
			if (!this.$tooltip) return;
			this.$tooltip.style.left = e.clientX + "px";
			this.$tooltip.style.top = e.clientY + "px";
		}

		_applyAnnotations() {
			if (!this.$root) return;
			this.$root.querySelectorAll(".tooth__indicator").forEach((el) => el.remove());

			Object.keys(this.annotations).forEach((fdi) => {
				const tooth = this.$root.querySelector(`.tooth[data-fdi="${fdi}"]`);
				if (!tooth) return;
				const statuses = (this.annotations[fdi] || []).slice(0, 3);
				const rect = tooth.querySelector("rect");
				if (!rect) return;
				const cx =
					parseFloat(rect.getAttribute("x")) +
					parseFloat(rect.getAttribute("width")) -
					4;
				const cyBase = parseFloat(rect.getAttribute("y")) + 4;

				statuses.forEach((status, i) => {
					const dot = document.createElementNS(SVG_NS, "circle");
					dot.setAttribute("cx", cx);
					dot.setAttribute("cy", cyBase + i * 9);
					dot.setAttribute("r", 4);
					dot.setAttribute("class", `tooth__indicator tooth__indicator--${status}`);
					tooth.appendChild(dot);
				});
			});
		}

		_applySelection() {
			if (!this.$root) return;
			this.$root.querySelectorAll(".tooth").forEach((el) => {
				const isSel = this.selectedFdis.has(el.dataset.fdi);
				el.classList.toggle("selected", isSel);
				el.setAttribute("aria-pressed", String(isSel));
			});
		}

		setAnnotations(annotations) {
			this.annotations = normalizeAnnotations(annotations);
			this._applyAnnotations();
		}

		// Backwards-compat alias used by the existing patient_encounter.js
		updateAnnotations(annotations) {
			this.setAnnotations(annotations);
		}

		setSelected(fdiList) {
			this.selectedFdis = new Set(fdiList || []);
			this._applySelection();
		}

		setTeeth(teeth) {
			this.teeth = teeth || [];
			this._toothByFdi = {};
			this.teeth.forEach((t) => {
				if (t && t.tooth_number) this._toothByFdi[t.tooth_number] = t;
			});
		}

		// Allow legacy callers to swap the destination wrapper before render()
		setContainer(c) {
			this.container = c && c.jquery ? c.get(0) : c;
		}
	}

	// Legacy property: patient_encounter.js sets `.wrapper` directly between renders.
	// Map it through to setContainer().
	Object.defineProperty(DentalToothChart.prototype, "wrapper", {
		get() {
			return this.container;
		},
		set(v) {
			this.setContainer(v);
		},
	});

	corex.DentalToothChart = DentalToothChart;
	window.DentalToothChart = DentalToothChart;
})();
