/** @odoo-module **/
/**
 * fan_warranty/static/src/js/warranty_dashboard.js
 *
 * OWL Dashboard Component for Fan Manufacturing & Warranty KPIs.
 *
 * Odoo 17 OWL Patterns used
 * ──────────────────────────
 * • useService('orm')          — replaces this._rpc(), talks to Python models
 * • useService('notification') — toast messages for errors
 * • useService('action')       — programmatic navigation to other views
 * • useState()                 — reactive state; UI re-renders on mutation
 * • onWillStart()              — async data fetch before first render
 *                                (preferred over onMounted for initial data
 *                                 because it blocks render until resolved,
 *                                 preventing a flash of empty cards)
 * • Component.props            — typed props for child KPI cards
 *
 * Architecture
 * ────────────
 * WarrantyDashboard          root component, owns all state & data fetching
 *   └─ KpiCard               pure presentational child, receives props only
 *
 * Data is fetched in parallel via Promise.all() to minimise load time.
 * A dedicated _fetchData() method keeps the lifecycle hook clean and makes
 * the logic independently testable.
 */

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

// ─────────────────────────────────────────────────────────────────────────────
//  KpiCard — pure presentational child component
// ─────────────────────────────────────────────────────────────────────────────

class KpiCard extends Component {
    static template = "fan_warranty.KpiCard";

    static props = {
        title:     { type: String },
        value:     { type: [Number, String] },
        suffix:    { type: String,  optional: true },
        icon:      { type: String },
        colorClass:{ type: String },
        loading:   { type: Boolean },
        onClick:   { type: Function, optional: true },
        subtitle:  { type: String, optional: true },
    };

    static defaultProps = {
        suffix:    "",
        subtitle:  "",
        onClick:   null,
    };
}

// ─────────────────────────────────────────────────────────────────────────────
//  WarrantyDashboard — root component
// ─────────────────────────────────────────────────────────────────────────────

export class WarrantyDashboard extends Component {
    static template = "fan_warranty.WarrantyDashboard";
    static components = { KpiCard };

    setup() {
        this.orm          = useService("orm");
        this.notification = useService("notification");
        this.action       = useService("action");

        // Single reactive state object.
        // OWL re-renders whenever any property is mutated.
        this.state = useState({
            loading: true,

            // KPI values
            moFinishedToday:    0,
            moInProgress:       0,
            qcPassRate:         0,
            qcChecksToday:      0,
            activeWarranties:   0,
            expiringSoon:       0,   // expiring within 30 days

            // Trend data for sparklines (last 7 days MO completions)
            moTrend: [],

            // Timestamp of last refresh
            lastRefreshed: null,
        });

        // Bind refresh so it can be passed to the template without losing context
        this.refresh = this.refresh.bind(this);

        // onWillStart: blocks render until data is ready — no empty-card flash
        onWillStart(async () => {
            await this._fetchData();
        });
    }

    // ── Data fetching ─────────────────────────────────────────────────────────

    async _fetchData() {
        this.state.loading = true;
        try {
            await Promise.all([
                this._fetchMoStats(),
                this._fetchQcStats(),
                this._fetchWarrantyStats(),
            ]);
            this.state.lastRefreshed = new Date().toLocaleTimeString();
        } catch (e) {
            this.notification.add(
                "Failed to load dashboard data. Please refresh.",
                { type: "danger", title: "Dashboard Error" }
            );
            console.error("WarrantyDashboard._fetchData error:", e);
        } finally {
            this.state.loading = false;
        }
    }

    async _fetchMoStats() {
        const today = this._todayStr();
        const tomorrow = this._offsetDateStr(1);

        // Count MOs finished today (state = 'done', date_finished today)
        const [doneTodayCount, inProgressCount] = await Promise.all([
            this.orm.searchCount("mrp.production", [
                ["state", "=", "done"],
                ["date_finished", ">=", today],
                ["date_finished", "<", tomorrow],
            ]),
            this.orm.searchCount("mrp.production", [
                ["state", "in", ["confirmed", "progress"]],
            ]),
        ]);

        // Trend: MO completions per day for the last 7 days
        const trend = await this._fetchMoTrend();

        this.state.moFinishedToday = doneTodayCount;
        this.state.moInProgress    = inProgressCount;
        this.state.moTrend         = trend;
    }

    async _fetchMoTrend() {
        // WHY 7 x searchCount instead of readGroup:
        // ─────────────────────────────────────────
        // orm.readGroup() with a date:day groupby returns the key as a
        // locale-formatted string (e.g. "04/07/2026"), NOT as ISO "2026-04-07".
        // Matching those keys back to our ISO-date slots is locale-dependent
        // and brittle.  orm.readGroup() also returns __count (not fieldname_count)
        // in Odoo 17 — both issues would cause silent zero-counts or thrown errors.
        //
        // 7 parallel searchCount calls are unambiguous, cheap (indexed queries),
        // and safe across all locales.
        const counts = await Promise.all(
            Array.from({ length: 7 }, (_, i) => {
                const dayStart = this._offsetDateStr(i - 6);
                const dayEnd   = this._offsetDateStr(i - 5);
                return this.orm.searchCount("mrp.production", [
                    ["state", "=", "done"],
                    ["date_finished", ">=", dayStart],
                    ["date_finished", "<",  dayEnd],
                ]);
            })
        );

        return counts.map((count, i) => ({
            day:   this._offsetDateStr(i - 6),
            count,
        }));
    }

    async _fetchQcStats() {
        const today    = this._todayStr();
        const tomorrow = this._offsetDateStr(1);

        const [totalChecks, passedChecks, todayChecks] = await Promise.all([
            this.orm.searchCount("fan.qc.check", []),
            this.orm.searchCount("fan.qc.check", [["qc_passed", "=", true]]),
            this.orm.searchCount("fan.qc.check", [
                ["inspection_date", ">=", today],
                ["inspection_date", "<",  tomorrow],
            ]),
        ]);

        this.state.qcPassRate    = totalChecks > 0
            ? Math.round((passedChecks / totalChecks) * 100)
            : 0;
        this.state.qcChecksToday = todayChecks;
    }

    async _fetchWarrantyStats() {
        const today       = this._todayStr();
        const in30Days    = this._offsetDateStr(30);

        const [activeCount, expiringCount] = await Promise.all([
            this.orm.searchCount("fan.warranty", [
                ["state", "=", "active"],
            ]),
            this.orm.searchCount("fan.warranty", [
                ["state", "=", "active"],
                ["end_date", ">=", today],
                ["end_date", "<=", in30Days],
            ]),
        ]);

        this.state.activeWarranties = activeCount;
        this.state.expiringSoon     = expiringCount;
    }

    // ── Navigation actions ────────────────────────────────────────────────────

    openMoList() {
        const today    = this._todayStr();
        const tomorrow = this._offsetDateStr(1);
        this.action.doAction({
            type:      "ir.actions.act_window",
            name:      "MOs Finished Today",
            res_model: "mrp.production",
            views: [[false, "list"], [false, "form"]],
            domain: [
                ["state", "=", "done"],
                ["date_finished", ">=", today],
                ["date_finished", "<",  tomorrow],
            ],
        });
    }

    openInProgressMoList() {
        this.action.doAction({
            type:      "ir.actions.act_window",
            name:      "Manufacturing Orders In Progress",
            res_model: "mrp.production",
            views: [[false, "list"], [false, "form"]],
            domain:    [["state", "in", ["confirmed", "progress"]]],
        });
    }

    openQcList() {
        this.action.doAction({
            type:      "ir.actions.act_window",
            name:      "QC Checks",
            res_model: "fan.qc.check",
            views: [[false, "list"], [false, "form"]],
            domain:    [],
        });
    }

    openWarrantyList() {
        this.action.doAction({
            type:      "ir.actions.act_window",
            name:      "Active Warranties",
            res_model: "fan.warranty",
            views: [[false, "list"], [false, "form"]],
            domain:    [["state", "=", "active"]],
        });
    }

    openExpiringSoonList() {
        const today    = this._todayStr();
        const in30Days = this._offsetDateStr(30);
        this.action.doAction({
            type:      "ir.actions.act_window",
            name:      "Warranties Expiring Soon",
            res_model: "fan.warranty",
            views: [[false, "list"], [false, "form"]],
            domain: [
                ["state", "=", "active"],
                ["end_date", ">=", today],
                ["end_date", "<=", in30Days],
            ],
        });
    }

    // ── Manual refresh ────────────────────────────────────────────────────────

    async refresh() {
        await this._fetchData();
    }

    // ── Sparkline SVG helper ──────────────────────────────────────────────────

    /**
     * Generates a minimal SVG polyline path string from trend data.
     * Returns null when there is no data (template hides the SVG).
     */
    get sparklinePath() {
        const data = this.state.moTrend;
        if (!data || data.length === 0) return null;

        const max = Math.max(...data.map((d) => d.count), 1);
        const W = 120, H = 32, pad = 2;

        const points = data.map((d, i) => {
            const x = pad + (i / (data.length - 1)) * (W - pad * 2);
            const y = H - pad - ((d.count / max) * (H - pad * 2));
            return `${x.toFixed(1)},${y.toFixed(1)}`;
        });

        return points.join(" ");
    }

    // ── QC pass-rate colour ───────────────────────────────────────────────────

    get qcRateColorClass() {
        const r = this.state.qcPassRate;
        if (r >= 90) return "text-success";
        if (r >= 70) return "text-warning";
        return "text-danger";
    }

    // ── Date utilities ────────────────────────────────────────────────────────

    _todayStr() {
        return new Date().toISOString().slice(0, 10);
    }

    /** Returns YYYY-MM-DD string offset by `days` from today. */
    _offsetDateStr(days) {
        const d = new Date();
        d.setDate(d.getDate() + days);
        return d.toISOString().slice(0, 10);
    }
}

// ── Register as a client action ───────────────────────────────────────────────
// The tag must match the `tag` field of the ir.actions.client XML record.
registry.category("actions").add("fan_warranty_dashboard", WarrantyDashboard);
