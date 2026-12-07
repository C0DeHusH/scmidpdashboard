from __future__ import annotations

import os
import tempfile
import unittest
import zipfile
import json
import urllib.parse
from unittest.mock import patch
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from dashboard.delivery import DeliveryStore
from dashboard.cloud_state import VercelBlobState
from dashboard.metrics import DashboardStore, TARGET_KPIS
from dashboard.xlsx_reader import XlsxReader
from dashboard.xlsx_export import build_delivery_plan_xlsx
from dashboard.aging.exporter import build_aging_report_xlsx, build_aging_source_format_xlsx, AGING_SOURCE_HEADERS


ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "data" / "MC_Dashboard_IMPORT.xlsx"
MASTER = ROOT / "data" / "delivery_master.json"


class DashboardCoreSmokeTests(unittest.TestCase):
    def test_bundled_workbook_contract(self):
        result = DashboardStore.validate(WORKBOOK)
        self.assertTrue(result.ok, result.message)

        store = DashboardStore(WORKBOOK)
        self.assertGreater(len(store.raw_records), 0)
        self.assertGreater(len(store.branches), 0)
        self.assertEqual(set(store.kpis), set(TARGET_KPIS))

        payload = store.bootstrap("guest")
        self.assertTrue(payload["has_data"])
        self.assertIn("status_summary", payload)
        self.assertIn("reorder_card", payload)

    def test_management_multiple_model_names(self):
        store = DashboardStore(WORKBOOK)
        rows = store.management_dashboard()["rows"]
        first = rows[0]
        second = next(r for r in rows if r["brand"] != first["brand"] and r["model"].casefold() != first["model"].casefold())
        names = [first["model"], second["model"]]
        expected = [r for r in rows if r["model"].casefold() in {n.casefold() for n in names}]
        result = store.management_dashboard(models=names)
        self.assertEqual(result["rows"], expected)
        self.assertEqual(result["selected"]["models"], names)
        self.assertEqual(result["summary"]["models"], len(expected))
        scoped = store.management_dashboard(brand=first["brand"], class_key=first["class"], status=first["stock_status"], models=names)
        self.assertEqual(scoped["rows"], [r for r in expected if r["brand"] == first["brand"] and r["class"] == first["class"] and r["stock_status"] == first["stock_status"]])
        self.assertEqual(store.management_dashboard(models=[])["rows"], rows)
        self.assertEqual(store.management_dashboard(models=["not an existing model"])["rows"], [])
        self.assertEqual(store.management_dashboard(models=[first["model"].lower()])["rows"], [r for r in rows if r["model"].casefold() == first["model"].casefold()])

    def test_request_and_management_filter_refinement(self):
        template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        self.assertNotIn('id="printManagementBtn"', template)
        self.assertNotIn('id="printRequest"', template)
        self.assertIn('id="simBrand"', template)
        self.assertIn('id="simModelDropdown"', template)
        self.assertIn('id="managementModelDropdown"', template)
        self.assertEqual(template.count('role="combobox"'), 2)
        self.assertNotIn('<select id="managementModelDropdown"', template)
        self.assertNotIn('<select id="simModelDropdown"', template)
        self.assertIn("initModelCombo", js)
        self.assertIn("minimumFractionDigits:2,maximumFractionDigits:2", js)
        self.assertIn('id="simModel"', template)
        self.assertIn('id="managementModelFilter"', template)
        self.assertIn('refreshSimDropdown', js)
        self.assertIn('refreshManagementDropdown', js)
        self.assertIn("brand=${encodeURIComponent(brand)}", js)

        store = DashboardStore(WORKBOOK)
        branch = store.branches[0]
        catalog = store.branch_model_catalog(branch)
        if catalog["brands"]:
            brand = catalog["brands"][0]
            scoped = store.branch_model_catalog(branch, brand)
            self.assertTrue(set(scoped["models"]).issubset(set(catalog["models"])))


    def test_presentation_export_is_simple_and_image_free(self):
        from pptx import Presentation
        from dashboard.ppt_export import build_presentation

        payload = {
            "export_generated_at": "2026-10-05T12:00:00+08:00",
            "kpis": {
                "Sample": {
                    "meta": {"label": "Sample KPI", "unit": "percent", "good": "low"},
                    "ytd": {"labels": ["Sep 2026"], "values": [10], "trend": [9], "latest": 10, "delta": -1},
                    "weekly": {"labels": ["Week 1"], "values": [8], "trend": [7], "latest": 8, "delta": -2},
                }
            },
            "reorder_card": {"title": "Reorder", "rows": []},
            "aging_summary": None,
        }
        ppt = build_presentation(payload, {"ranking": []}, {}, [])
        prs = Presentation(BytesIO(ppt))
        self.assertGreaterEqual(len(prs.slides), 3)
        self.assertEqual(sum(1 for slide in prs.slides for shape in slide.shapes if shape.shape_type == 13), 0)

    def test_branch_request_export_date_only_and_no_signatures(self):
        from dashboard.xlsx_export import build_branch_request_xlsx
        payload = [{
            "model": "TEST MODEL", "class": "Class A", "inventory": 2, "requested_qty": 1,
            "stock_status": "Re-order", "doi": 10, "new_doi": 15, "remarks": "Test", "sales_3m": 27, "avg_daily_sale": 0.312345,
        }]
        wb = load_workbook(BytesIO(build_branch_request_xlsx("TEST BRANCH", "AREA I", payload)), data_only=True)
        ws = wb.active
        self.assertEqual(ws["D7"].value, "3 MONTHS SALES (QTY)")
        self.assertEqual(ws["D8"].value, 27)
        self.assertEqual(ws["E7"].value, "Avg. Daily Sale (Qty)")
        self.assertEqual(ws["E8"].value, 0.312345)
        self.assertEqual(ws["E8"].number_format, "#,##0.00")
        generated = str(ws["H4"].value or "")
        self.assertNotIn(":", generated)
        values = [str(cell.value or "") for row in ws.iter_rows() for cell in row]
        self.assertFalse(any("Reviewed" in value for value in values))
        self.assertFalse(any("Approved By" in value for value in values))

    def test_management_export_imported_three_month_sales(self):
        from dashboard.xlsx_export import build_management_order_xlsx
        store = DashboardStore(WORKBOOK)
        source = load_workbook(WORKBOOK, read_only=True, data_only=True)
        sheet = source[store.management_sheet_name]
        source_rows = sheet.iter_rows(values_only=True)
        for row in source_rows:
            if "3Mo Sales Qty Total" in row and "Standard Description" in row:
                h = list(row)
                break
        expected = {(str(r[h.index("Brand")] or "Unspecified").strip(), str(r[h.index("Standard Description")] or "").strip()): r[h.index("3Mo Sales Qty Total")] for r in source_rows if r[h.index("Standard Description")]}
        source.close()
        data = store.management_dashboard()
        rows = data["rows"]
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(r["sales_3m"], expected[(r["brand"], r["model"])])
            r["allocation"] = 2
            r["total_amount"] = 2 * r["unit_cost"]
        wb = load_workbook(BytesIO(build_management_order_xlsx(data)), data_only=True)
        actual_count = 0
        by_model = {(r["brand"], r["model"]): r for r in rows}
        for ws in wb:
            self.assertEqual(ws["D6"].value, "CLASS")
            self.assertEqual(ws["E6"].value, "3Mo Sales Qty Total")
            self.assertEqual(ws["F6"].value, "Avg. Daily Sale (Qty)")
            self.assertEqual(ws["L6"].value, "ORDER QTY")
            self.assertEqual(ws["N6"].value, "TOTAL AMOUNT")
            for r in ws.iter_rows(min_row=7, max_row=ws.max_row-1, values_only=True):
                self.assertEqual(r[4], expected[(r[1], r[2])])
                original = by_model[(r[1], r[2])]
                self.assertEqual(r[3] or "", original["class"] or "")
                self.assertAlmostEqual(r[5], original["avg_daily_sale"])
                self.assertEqual(r[11], 2)
                actual_count += 1
            self.assertEqual(ws.cell(ws.max_row, 12).value, 2 * (ws.max_row-7))
            self.assertAlmostEqual(ws.cell(ws.max_row, 14).value, sum(ws.cell(i, 14).value for i in range(7, ws.max_row)))
            self.assertIn("$O$", str(ws.print_area))
            self.assertEqual(ws["F7"].number_format, "#,##0.00")
        self.assertEqual(actual_count, len(rows))
        sample = {"rows": [{"brand": "Test", "model": "Missing", "sales_3m": None}, {"brand": "Test", "model": "Zero", "sales_3m": 0}]}
        ws = load_workbook(BytesIO(build_management_order_xlsx(sample)), data_only=True).active
        self.assertIsNone(ws["E7"].value)
        self.assertEqual(ws["E8"].value, 0)
        template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("3Mo Sales Qty Total</th>", template)

    def test_management_layout_matches_order_export(self):
        from dashboard.xlsx_export import build_management_order_xlsx
        template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        table = template.split('class="management-order-table', 1)[1].split('</table>', 1)[0]
        self.assertEqual(table.count('<col style='), 14)
        self.assertIn('colspan="10"', table)
        self.assertLess(table.index('id="managementTotalAllocation"'), table.index('id="managementGrandTotal"'))
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        row_renderer = js.split('body.innerHTML=rows.map((r,idx)=>', 1)[1].split('mobile.innerHTML=', 1)[0]
        self.assertEqual(row_renderer.count('<td '), 14)
        self.assertLess(row_renderer.index('data-management-doi'), row_renderer.index('data-management-total'))
        self.assertLess(row_renderer.index('data-management-total'), row_renderer.index("managementInput(key,'remarks'"))
        row = dict(brand="Example", model="Model A", **{"class": "B"}, sales_3m=23,
                   avg_daily_sale=0.2567, unit_cost=1250.50, inventory=10, doi=39,
                   stock_status="Reorder", po_balance=3, allocation=4, new_doi=67,
                   total_amount=5002, remarks="Planning note")
        ws = load_workbook(BytesIO(build_management_order_xlsx({"rows": [row]})), data_only=True).active
        self.assertEqual([c.value for c in ws[7]], [1, "Example", "Model A", "B", 23, 0.2567, 1250.5, 10, 39, "Reorder", 3, 4, 67, 5002, "Planning note"])
        self.assertEqual(ws["F7"].number_format, "#,##0.00")
        self.assertEqual(ws["L8"].value, 4)
        self.assertEqual(ws["N8"].value, 5002)

    def test_empty_kpi_series_are_not_shared(self):
        kpis = DashboardStore._empty_kpis()
        first, second = TARGET_KPIS[:2]
        kpis[first]["ytd"]["labels"].append("Jan")
        self.assertEqual(kpis[second]["ytd"]["labels"], [])
        self.assertEqual(kpis[first]["weekly"]["labels"], [])

    def test_xlsx_reader_reuses_sheet_parse(self):
        reader = XlsxReader(WORKBOOK)
        first = reader.read_sheet("Raw")
        second = reader.read_sheet("Raw")
        self.assertIs(first, second)
        self.assertGreater(len(first.rows), 2)


    def test_kpi_period_columns_are_dynamic_and_accept_text_dates(self):
        store = DashboardStore(None)
        target = "MUTI MC : Stock Outrate - Overall after PO Balance"
        rows = [
            [target, None, 0.10, 0.20, 0.30, 0.40],
            [None, None, 46053, 46081, "09/21/2026", "2026-10-31"],
        ]
        series = store._extract_kpi(rows, target)
        self.assertEqual(len(series["labels"]), 4)
        self.assertEqual(series["labels"][-2:], ["Sep 21, 2026", "Oct 31, 2026"])
        self.assertEqual(series["values"][-2:], [30.0, 40.0])

        # The supplied v2.49.5 baseline includes all 11 monthly periods through November.
        bundled = DashboardStore(WORKBOOK)
        for payload in bundled.kpis.values():
            self.assertEqual(payload["ytd"]["labels"][-1], "Nov 30, 2026")
            self.assertGreaterEqual(len(payload["ytd"]["labels"]), 9)

    def test_delivery_state_round_trip(self):
        store = DashboardStore(WORKBOOK)
        with tempfile.TemporaryDirectory() as temp_dir:
            delivery = DeliveryStore(MASTER, temp_dir)
            delivery.sync_dashboard_branches(store.raw_records)
            payload = delivery.bootstrap("Whole Week", store.raw_records)
            self.assertEqual(payload["days"], ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
            self.assertIn("summary", payload["analysis"])

            # Verify state writes remain readable after atomic replace.
            delivery.replace_allocations([
                {"model": "TEST MODEL", "branch": store.branches[0], "quantity": 1, "class": "A", "remarks": "smoke"}
            ])
            reloaded = DeliveryStore(MASTER, temp_dir)
            self.assertEqual(len(reloaded.allocations), 1)
            self.assertEqual(reloaded.allocations[0]["quantity"], 1.0)


    def test_delivery_workspace_retired(self):
        template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        aging = (ROOT / "templates" / "aging" / "base.html").read_text(encoding="utf-8")
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        self.assertNotIn('id="deliveryTab"', template)
        self.assertNotIn('data-tab="delivery"', template)
        self.assertNotIn('tab=delivery', aging)
        self.assertNotIn('loadDelivery(', js)

    def test_area_drilldown_reconciles_and_sales_import(self):
        store = DashboardStore(WORKBOOK)
        area = store.areas[0]
        data = store.area_dashboard(area)
        self.assertTrue(data['model_details'])
        self.assertEqual({r['branch'] for r in data['model_details']} - {r['branch'] for r in data['branch_class_a']}, set())
        for cls in 'ABC':
            rows = [r for r in data['model_details'] if r['class'] == cls and r['stock_status']]
            self.assertEqual(sum(r['is_stockout'] for r in rows), data['summary']['counts'][cls]['stockout'])
            self.assertEqual(len(rows), data['summary']['counts'][cls]['status_count'])
        self.assertEqual(store.area_dashboard()['model_details'], [])
        raw = next(r for r in store.raw_records if r['sales_3m'] is not None)
        lookup = store.model_lookup(raw['branch'], raw['model'], raw['brand'])
        self.assertEqual(lookup['sales_3m'], raw['sales_3m'])
        management = store.management_dashboard()
        options = {r['key']:r for r in management['filters']['model_options']}
        for row in management['rows']:
            self.assertEqual(options[row['key']]['sales_3m'], row['sales_3m'])
            self.assertEqual(options[row['key']]['class'], row['class'])
        first = management['rows'][0]
        result = store.management_dashboard(brand=first['brand'], model=first['model'])
        self.assertTrue(all(r['model'] == first['model'] for r in result['rows']))

    def test_model_aging_summary_has_professional_sort_controls(self):
        template = (ROOT / "templates" / "aging" / "_results_region.html").read_text(encoding="utf-8")
        aging_js = (ROOT / "static" / "aging" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="modelAgingSummaryTable"', template)
        self.assertEqual(template.count('class="table-sort-button'), 10)
        for index in range(1, 11):
            self.assertIn(f'data-sort-index="{index}"', template)
        self.assertIn('id="modelSortDesc"', template)
        self.assertIn('Highest → Lowest', template)
        self.assertIn('id="modelSortAsc"', template)
        self.assertIn('id="modelSortField"', template)
        self.assertIn('id="modelTableSearch"', template)
        self.assertIn('data-model-sort-preset="risk"', template)
        self.assertIn("sortRows('aged90','descending',{announce:false})", aging_js)
        self.assertIn("config[key].type==='number'?'descending':'ascending'", aging_js)

    def test_aging_model_risk_uses_same_exposure_thresholds(self):
        from dashboard.aging.analytics import _risk_level
        self.assertEqual(_risk_level(40)[0], "High")
        self.assertEqual(_risk_level(20)[0], "Watch")
        self.assertEqual(_risk_level(19.9)[0], "Controlled")


    def test_admin_access_session_contract(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        aging_js = (ROOT / "static" / "js" / "aging-shell.js").read_text(encoding="utf-8")
        unified_js = (ROOT / "static" / "js" / "unified-import.js").read_text(encoding="utf-8")

        self.assertIn('SESSION_COOKIE_NAME"] = str(os.environ.get("SCM_SESSION_COOKIE_NAME") or "scm_idp_admin")', app_source)
        self.assertIn('@app.get("/api/session")', app_source)
        self.assertIn('"reauth_required": True', app_source)
        self.assertIn('session.permanent = True', app_source)
        self.assertIn("credentials:'same-origin'", js)
        self.assertIn("verifyAdminSession()", js)
        self.assertIn("/api/export/management", js)
        self.assertIn("/api/export/request", js)
        self.assertNotIn("/admin/delivery/plan", js)
        self.assertNotIn("window.location=`/admin/export/delivery", js)
        self.assertIn("credentials: 'same-origin'", aging_js)
        self.assertIn("xhr.withCredentials=true", unified_js)

    def test_delivery_export_builds_complete_week_workbook(self):
        store = DashboardStore(WORKBOOK)
        with tempfile.TemporaryDirectory() as temp_dir:
            delivery = DeliveryStore(MASTER, temp_dir)
            delivery.sync_dashboard_branches(store.raw_records)
            bundle = delivery.analysis_bundle(store.raw_records)
            workbook = build_delivery_plan_xlsx(
                "Whole Week", bundle["weekly"], bundle["daily"], delivery.schedule
            )

        with zipfile.ZipFile(BytesIO(workbook), "r") as archive:
            names = set(archive.namelist())
            for i in range(1, 8):
                self.assertIn(f"xl/worksheets/sheet{i}.xml", names)
            workbook_xml = archive.read("xl/workbook.xml").decode("utf-8")
            for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]:
                self.assertIn(f'name="{day}"', workbook_xml)
            self.assertIn('name="Weekly Schedule"', workbook_xml)
            self.assertNotIn("<pane", archive.read("xl/worksheets/sheet1.xml").decode("utf-8"))

    def test_unified_import_tolerates_sheet_name_and_header_spacing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            candidate = Path(temp_dir) / "renamed.xlsx"
            wb = load_workbook(WORKBOOK)
            wb["KPI_YTD_Input"].title = "KPI YTD Input"
            wb["KPI_WEEKLY_Input"].title = "KPI-WEEKLY-Input"
            wb["Raw"].insert_rows(1)
            wb["Raw"]["A1"] = "SCM CONTROL TOWER"
            wb["Aging"].insert_rows(1)
            wb["Aging"]["A1"] = "MOTORCYCLE AGING"
            wb.save(candidate)
            wb.close()

            result = DashboardStore.validate(candidate)
            self.assertTrue(result.ok, result.message)
            store = DashboardStore(candidate)
            self.assertGreater(len(store.raw_records), 0)
            self.assertGreater(len(store.management_records), 0)

    def test_unified_import_recovery_contract(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        import_js = (ROOT / "static" / "js" / "unified-import.js").read_text(encoding="utf-8")
        self.assertIn("candidate_store = DashboardStore(None)", app_source)
        self.assertIn("store.adopt_from(candidate_store, active)", app_source)
        self.assertIn("unified_import_errors.log", app_source)
        self.assertIn('"reference": reference', app_source)
        self.assertIn("parseXhrResponse", import_js)
        self.assertIn("Reference:", import_js)
        self.assertNotIn("xhr.responseType='json'", import_js)


    def test_delivery_cloud_persist_callback_contract(self):
        captured = []
        with tempfile.TemporaryDirectory() as temp_dir:
            def persist(path, payload):
                captured.append((Path(path).name, bytes(payload)))

            delivery = DeliveryStore(MASTER, temp_dir, persist_callback=persist)
            captured.clear()
            delivery.replace_allocations([
                {"model": "TEST MODEL", "branch": "TEST BRANCH", "quantity": 2, "class": "A"}
            ])
            self.assertTrue(captured)
            self.assertEqual(captured[-1][0], "delivery_allocations.json")
            self.assertIn(b"TEST MODEL", captured[-1][1])

    def test_cloud_core_revision_manifest_is_last_write(self):
        class MemoryBlobState(VercelBlobState):
            def __init__(self):
                super().__init__()
                self.objects = {}
                self.put_order = []

            @property
            def enabled(self):
                return True

            def _put_bytes(self, key, payload, *, content_type=None):
                full = self._key(key)
                self.objects[full] = bytes(payload)
                self.put_order.append(full)

            def get_bytes(self, key):
                return self.objects.get(self._key(key))

            def delete(self, key):
                self.objects.pop(self._key(key), None)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            workbook = root / "active_import.xlsx"
            aging = root / "aging.db"
            workbook.write_bytes(b"xlsx-state")
            aging.write_bytes(b"sqlite-state")

            cloud = MemoryBlobState()
            manifest = cloud.publish_core(workbook, aging, "IMP-TEST-001")

            self.assertEqual(cloud.put_order[-1], cloud._key(cloud.core_manifest_key))
            self.assertEqual(manifest["revision"], "IMP-TEST-001")

            runtime = root / "runtime"
            hydrated = cloud.hydrate_core(runtime)
            self.assertEqual(hydrated["revision"], "IMP-TEST-001")
            self.assertEqual((runtime / "active_import.xlsx").read_bytes(), b"xlsx-state")
            self.assertEqual((runtime / "aging" / "aging.db").read_bytes(), b"sqlite-state")

    def test_vercel_oidc_request_auth_is_supported_without_static_token(self):
        env = {
            "VERCEL": "1",
            "BLOB_STORE_ID": "store_abc123",
            "BLOB_READ_WRITE_TOKEN": "",
            "VERCEL_OIDC_TOKEN": "",
        }
        with patch.dict(os.environ, env, clear=False):
            cloud = VercelBlobState()
            self.assertFalse(cloud.enabled)
            cloud.bind_request_oidc("oidc-runtime-token")
            self.assertTrue(cloud.enabled)
            self.assertEqual(cloud.auth_mode, "oidc-request")
            headers = cloud._api_headers(content_type="application/json")
            self.assertEqual(headers["Authorization"], "Bearer oidc-runtime-token")
            self.assertEqual(headers["x-vercel-blob-store-id"], "abc123")
            self.assertEqual(headers["x-api-version"], "12")



    def test_vercel_session_readiness_contract(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        login = (ROOT / "templates" / "login.html").read_text(encoding="utf-8")
        dashboard_js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        self.assertIn('SESSION_KEY_SOURCE = "unknown"', app_source)
        self.assertIn('SERVERLESS_SESSION_READY', app_source)
        self.assertIn('"configuration_required": True', app_source)
        self.assertIn('"session_key_source": SESSION_KEY_SOURCE', app_source)
        self.assertIn('Deployment setup required.', login)
        self.assertIn('d.configuration_required', dashboard_js)

    def test_vercel_blob_http_probe_contract(self):
        objects = {}
        seen = []

        class Response:
            def __init__(self, payload=b"{}"):
                self.payload = payload
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return self.payload

        def fake_urlopen(req, timeout=45):
            seen.append(req)
            method = req.get_method()
            parsed = urllib.parse.urlparse(req.full_url)
            if method == "PUT":
                pathname = urllib.parse.parse_qs(parsed.query)["pathname"][0]
                objects[pathname] = bytes(req.data or b"")
                return Response(b'{"ok":true}')
            if method == "GET":
                pathname = urllib.parse.unquote(parsed.path.lstrip("/"))
                return Response(objects[pathname])
            if method == "POST" and parsed.path.endswith("/delete"):
                payload = json.loads(bytes(req.data or b"{}").decode("utf-8"))
                for pathname in payload.get("urls", []):
                    objects.pop(pathname, None)
                return Response(b"{}")
            raise AssertionError(f"Unexpected request: {method} {req.full_url}")

        env = {
            "VERCEL": "1",
            "BLOB_STORE_ID": "store_abc123",
            "BLOB_READ_WRITE_TOKEN": "",
            "VERCEL_OIDC_TOKEN": "",
        }
        with patch.dict(os.environ, env, clear=False):
            cloud = VercelBlobState()
            cloud.bind_request_oidc("oidc-runtime-token")
            with patch("dashboard.cloud_state.urllib.request.urlopen", side_effect=fake_urlopen):
                result = cloud.probe()

        self.assertTrue(result["ok"])
        self.assertEqual(objects, {})
        self.assertEqual([req.get_method() for req in seen], ["PUT", "GET", "POST"])
        put_headers = {k.lower(): v for k, v in seen[0].header_items()}
        self.assertEqual(put_headers["authorization"], "Bearer oidc-runtime-token")
        self.assertEqual(put_headers["x-vercel-blob-store-id"], "abc123")
        self.assertEqual(put_headers["x-vercel-blob-access"], "private")
        self.assertEqual(put_headers["x-allow-overwrite"], "1")


    def test_vercel_runtime_fallback_does_not_require_blob(self):
        env = {
            "VERCEL": "1",
            "BLOB_STORE_ID": "",
            "BLOB_READ_WRITE_TOKEN": "",
            "VERCEL_OIDC_TOKEN": "",
            "SCM_REQUIRE_DURABLE_STORAGE": "0",
        }
        with patch.dict(os.environ, env, clear=False):
            cloud = VercelBlobState()
            cloud.bind_request_oidc("oidc-runtime-token")
            self.assertFalse(cloud.enabled)
            self.assertFalse(cloud.durable_required)
            self.assertTrue(cloud.allow_ephemeral)
            self.assertEqual(cloud.persistence_mode, "runtime-fallback")
            status = cloud.status()
            self.assertEqual(status.provider, "vercel-runtime-fallback")
            self.assertEqual(status.auth_mode, "runtime-fallback")

    def test_legacy_strict_storage_flags_do_not_block_universal_runtime(self):
        env = {
            "VERCEL": "1",
            "BLOB_STORE_ID": "",
            "BLOB_READ_WRITE_TOKEN": "",
            "VERCEL_OIDC_TOKEN": "",
            "SCM_REQUIRE_DURABLE_STORAGE": "1",
            "SCM_REQUIRE_BLOB_STORAGE": "1",
        }
        with patch.dict(os.environ, env, clear=False):
            cloud = VercelBlobState()
            cloud.bind_request_oidc("oidc-runtime-token")
            self.assertFalse(cloud.enabled)
            self.assertFalse(cloud.durable_required)
            self.assertTrue(cloud.allow_ephemeral)
            self.assertEqual(cloud.status().provider, "vercel-runtime-fallback")

    def test_vercel_persistent_storage_contract(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        cloud_source = (ROOT / "dashboard" / "cloud_state.py").read_text(encoding="utf-8")
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

        # Vercel must always use the writable system temp area, even when an old
        # SCM_DATA_DIR environment variable survives from a previous deployment.
        self.assertIn('if IS_VERCEL:\n    os.environ["SCM_DATA_DIR"] = str(Path(tempfile.gettempdir()) / "scm-idp-dashboard")', app_source)
        self.assertIn('IMPORT_TMP_DIR = Path(tempfile.gettempdir()) / "scm-idp-dashboard-imports"', app_source)
        self.assertIn('dir=IMPORT_TMP_DIR', app_source)
        self.assertNotIn('dir=UPLOAD_DIR)\n    os.close(fd)\n    path = Path(raw_path)\n    try:\n        file_storage.save(path)', app_source)

        self.assertIn('request.headers.get("x-vercel-oidc-token", "")', app_source)
        self.assertIn('cloud_state.probe()', app_source)
        self.assertIn('cloud_state.publish_core(active, aging_cloud_snapshot, reference)', app_source)
        self.assertNotIn('error_stage="checking Vercel storage"', app_source)
        self.assertIn('runtime-fallback', app_source)
        self.assertIn('strict_durable_storage', app_source)
        self.assertIn('cloud_state.publish_empty_core(reset_reference)', app_source)
        self.assertIn('persist_callback=_persist_small_state if cloud_state.enabled else None', app_source)
        self.assertIn('delivery_store.set_persist_callback(_persist_small_state)', app_source)

        self.assertIn('x-vercel-oidc-token', cloud_source)
        self.assertIn('BLOB_STORE_ID', cloud_source)
        self.assertIn('x-vercel-blob-store-id', cloud_source)
        self.assertIn('x-vercel-blob-access', cloud_source)
        self.assertIn('core/current.json', cloud_source)
        # v2.46.7 keeps the Blob HTTP API directly, removing SDK-version coupling.
        self.assertNotIn('vercel>=', requirements.lower())


    def test_aging_unit_traceability_has_filters_and_full_dataset_export(self):
        template = (ROOT / "templates" / "aging" / "_unit_trace.html").read_text(encoding="utf-8")
        routes = (ROOT / "dashboard" / "aging" / "routes.py").read_text(encoding="utf-8")
        aging_js = (ROOT / "static" / "aging" / "js" / "app.js").read_text(encoding="utf-8")
        for element_id in ["unitTrace", "unitTraceForm", "unitTraceSearch", "unitAgeFilter", "unitSortFilter"]:
            self.assertEqual(template.count(f'id="{element_id}"'), 1, element_id)
        self.assertIn('data-unit-band="critical"', template)
        self.assertIn('Highest Value → Lowest', template)
        self.assertIn('@aging_bp.get("/export.xlsx")', routes)
        self.assertIn('apply_unit_filters(rows, unit_filters)', routes)
        # v2.48.5 keeps Unit-Level Traceability focused on view controls only.
        self.assertNotIn('data-aging-export-mode="unit"', template)
        self.assertNotIn('Export Excel', template)
        self.assertIn('Reset Unit View', template)
        self.assertIn("buildLiveExportUrl", aging_js)
        self.assertIn("/aging/partial/units", aging_js)
        self.assertNotIn("requestSubmit()", aging_js)

    def test_main_aging_export_uses_import_style_detail_rows(self):
        units = [{
            "branch_name": "GREATWALL", "branch_original": "GREATWALL", "incoming_date": "2026-08-31",
            "created_on": "2026-08-31", "barcode": "KA0071", "description": "CT125AE CT125A (BLACK/BLUE)",
            "qty": 1, "standard_description": "CT125", "amount": 59246, "company": "MUTI",
            "engine_no": "ENG-1", "chassis": "CH-1", "location": "M-HO/Stock", "brand": "KAWASAKI",
            "color": "BLACK/GRAY",
        }]
        payload = build_aging_source_format_xlsx(unit_rows=units, as_of="2026-09-21")
        with tempfile.NamedTemporaryFile(suffix=".xlsx") as temp:
            temp.write(payload); temp.flush()
            wb = load_workbook(temp.name, read_only=False, data_only=True)
            self.assertEqual(wb.sheetnames, ["Aging"])
            ws = wb["Aging"]
            self.assertEqual([ws.cell(1, c).value for c in range(1, 22)], AGING_SOURCE_HEADERS)
            self.assertEqual(ws.max_row, 2)
            self.assertEqual(ws["A2"].value, "GREATWALL")
            self.assertEqual(ws["G2"].value, "CT125")
            self.assertEqual(ws["J2"].value, "ENG-1")
            self.assertEqual(ws["K2"].value, "CH-1")
            self.assertEqual(ws["R2"].value, 21)
            self.assertEqual(ws["T2"].value, "1-30 DAYS")
            self.assertEqual(ws.auto_filter.ref, "A1:U2")
            self.assertEqual(ws.freeze_panes, "A2")
            wb.close()

        routes = (ROOT / "dashboard" / "aging" / "routes.py").read_text(encoding="utf-8")
        aging_js = (ROOT / "static" / "aging" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("build_aging_source_format_xlsx", routes)
        self.assertIn('filename = f"Aging_Report_Filtered_', routes)
        self.assertIn("const isUnit=anchor.dataset.agingExportMode==='unit'", aging_js)
        self.assertIn("isUnit?globalParams():new URLSearchParams(new FormData($('#filterForm')))" , aging_js)

        dashboard_template = (ROOT / "templates" / "aging" / "dashboard.html").read_text(encoding="utf-8")
        live_filter_head = dashboard_template.split('<div class="filter-grid', 1)[0]
        self.assertNotIn('Export Aging Excel', live_filter_head)
        self.assertNotIn('CSV Data', live_filter_head)
        self.assertIn('class="aging-export-center mt-3"', dashboard_template)
        self.assertEqual(dashboard_template.count('id="agingExportXlsx"'), 1)
        self.assertEqual(dashboard_template.count('id="agingExportCsv"'), 1)
        self.assertEqual(dashboard_template.count('id="agingExportRowCount"'), 1)
        self.assertIn("exportCount.innerHTML", aging_js)
        self.assertIn('Aging unit details', dashboard_template)
        self.assertIn('Raw unit details', dashboard_template)

    def test_aging_export_builds_professional_multisheet_workbook(self):
        summary = {
            "total_qty": 10, "total_value": 500000, "avg_age": 150, "aged_90": 5, "aged_90_pct": 50.0,
            "aged_90_value": 250000, "aged_180": 3, "aged_365": 1, "healthy_qty": 5, "oldest": 430,
            "branch_count": 2, "area_count": 1, "risk_level": "High", "risk_message": "Test exposure",
            "detailed_bucket_labels": ["0-30 DAYS", "31-60 DAYS", "61-90 DAYS", "91-180 DAYS", "181-365 DAYS", "366+ DAYS"],
            "detailed_bucket_values": [1, 2, 2, 2, 2, 1],
            "top_area": {"name": "AREA I", "aged_90": 5, "aged_90_pct": 50, "aged_value": 250000, "oldest": 430, "branch_count": 2},
            "area_ranking_all": [{"name": "AREA I", "risk_level": "High", "branch_count": 2, "qty": 10, "value": 500000, "avg_age": 150, "aged_90": 5, "aged_90_pct": 50, "aged_value": 250000, "aged_180": 3, "aged_365": 1, "oldest": 430}],
            "top_branch": {"name": "BRANCH A", "area": "AREA I", "aged_90": 3, "aged_90_pct": 60, "aged_value": 150000, "oldest": 430},
            "top_model": {"standard_description": "MODEL X", "aged_90": 4, "aged_90_pct": 80, "aged_value": 200000, "oldest": 430, "branch_count": 2, "area_count": 1},
            "model_summary_all": [{"standard_description": "MODEL X", "risk_level": "High", "qty": 5, "avg_age": 220, "aged_90": 4, "aged_90_pct": 80, "aged_value": 200000, "oldest": 430, "branch_count": 2, "area_count": 1}],
        }
        units = [{"branch_name": "BRANCH A", "area": "AREA I", "standard_description": "MODEL X", "brand": "HONDA", "engine_no": "E1", "chassis": "C1", "created_on": "2025-07-18", "incoming_date": "2025-07-10", "age_days": 430, "qty": 1, "amount": 50000, "inventory_value": 50000, "location": "SHOWROOM", "barcode": "BC1"}]
        payload = build_aging_report_xlsx(summary=summary, unit_rows=units, as_of="2026-09-21", basis="branch", filters={}, unit_filters={"age": "all", "sort": "oldest", "q": ""}, source_filename="MC.xlsx")
        with zipfile.ZipFile(BytesIO(payload), "r") as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("xl/worksheets/sheet5.xml", archive.namelist())
        with tempfile.NamedTemporaryFile(suffix=".xlsx") as temp:
            temp.write(payload); temp.flush()
            wb = load_workbook(temp.name, read_only=False)
            self.assertEqual(wb.sheetnames, ["Executive Summary", "Area Intelligence", "Model Intelligence", "Unit Detail", "Data Dictionary"])
            self.assertEqual(wb["Area Intelligence"].freeze_panes, "C6")
            self.assertEqual(wb["Area Intelligence"].auto_filter.ref, "A5:M6")
            self.assertEqual(wb["Area Intelligence"]["B6"].value, "AREA I")
            self.assertEqual(wb["Model Intelligence"].freeze_panes, "C5")
            self.assertEqual(wb["Unit Detail"].freeze_panes, "C6")
            self.assertEqual(wb["Unit Detail"].auto_filter.ref, "A5:Q6")
            self.assertEqual(wb["Unit Detail"]["D6"].value, None)
            self.assertEqual(wb["Unit Detail"]["K6"].value, "Critical review / liquidation plan")
            wb.close()


    def test_ytd_chart_keeps_months_compact_and_marks_latest_date(self):
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        self.assertIn("i===labels.length-1?shortCurrentPeriodLabel(label):monthOnly(label)", js)
        self.assertIn("Latest data", js)
        self.assertIn("longPeriodLabel(d.labels[d.labels.length-1])", js)
        bundled = DashboardStore(WORKBOOK)
        latest = next(iter(bundled.kpis.values()))["ytd"]["labels"][-1]
        self.assertEqual(latest, "Nov 30, 2026")

    def test_v2474_theme_readability_guard_is_loaded_everywhere(self):
        guard = (ROOT / "static" / "css" / "v2474-theme-readability.css").read_text(encoding="utf-8")
        for rel in ["templates/index.html", "templates/aging/base.html", "templates/login.html"]:
            self.assertIn("v2474-theme-readability.css", (ROOT / rel).read_text(encoding="utf-8"), rel)
        self.assertIn('html[data-theme="light"] [class~="text-slate-500"]', guard)
        self.assertIn('html[data-theme="light"] .bg-blue-600', guard)
        self.assertIn('.kpi-latest-date', guard)

    def test_v2475_theme_visibility_guard_and_custom_trend_legend(self):
        guard = (ROOT / "static" / "css" / "v2475-visibility-fix.css").read_text(encoding="utf-8")
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        for rel in ["templates/index.html", "templates/aging/base.html", "templates/login.html"]:
            self.assertIn("v2475-visibility-fix.css", (ROOT / rel).read_text(encoding="utf-8"), rel)
        self.assertIn('body.aging-module .kpi-value{color:#0b1f3a!important}', guard)
        self.assertIn('.kpi-legend-line.trend', guard)
        self.assertIn("const trendIcon=trendDirection==='up'?'↗':trendDirection==='down'?'↘':'→'", js)
        self.assertIn('data-kpi-chart-legend', js)
        self.assertIn("legend:{display:false}", js)
        self.assertIn("trend:'#0369a1'", js)

    def test_aging_filters_use_component_refresh_without_page_navigation(self):
        aging_js = (ROOT / "static" / "aging" / "js" / "app.js").read_text(encoding="utf-8")
        routes = (ROOT / "dashboard" / "aging" / "routes.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "aging" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('@aging_bp.get("/partial")', routes)
        self.assertIn('@aging_bp.get("/partial/units")', routes)
        self.assertIn('id="agingSummaryRegion"', template)
        self.assertIn('id="agingResultsRegion"', template)
        self.assertIn("/aging/partial", aging_js)
        self.assertIn("/aging/partial/units", aging_js)
        self.assertIn("summaryRegion.innerHTML=data.summary_html", aging_js)
        self.assertIn("resultsRegion.innerHTML=data.results_html", aging_js)
        self.assertIn("section.innerHTML=next.innerHTML", aging_js)
        self.assertIn("history.replaceState", aging_js)
        self.assertIn("window.scrollBy({top:delta,left:0,behavior:'auto'})", aging_js)
        self.assertIn("focus({preventScroll:true})", aging_js)
        self.assertNotIn("requestSubmit()", aging_js)

    def test_filter_refresh_loading_guard_and_dynamic_rebinding(self):
        css = (ROOT / "static" / "css" / "v2476-partial-filter.css").read_text(encoding="utf-8")
        base = (ROOT / "templates" / "aging" / "base.html").read_text(encoding="utf-8")
        aging_js = (ROOT / "static" / "aging" / "js" / "app.js").read_text(encoding="utf-8")
        unified_js = (ROOT / "static" / "js" / "unified-import.js").read_text(encoding="utf-8")
        self.assertIn("v2476-partial-filter.css", base)
        self.assertIn("is-partial-refreshing", css)
        self.assertIn("AbortController", aging_js)
        self.assertIn("initAgingUnitFilters", aging_js)
        self.assertIn("initModelSummarySorting", aging_js)
        self.assertIn("data-open-unified-import", unified_js)
        self.assertIn("closest?.('[data-open-unified-import]')", unified_js)


    def test_main_dashboard_filters_are_component_scoped(self):
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        self.assertIn("$('#areaFilter').onchange=e=>selectArea(e.target.value)", js)
        self.assertIn("$('#branchFilter').onchange=async e=>{try{const d=await fetchJson('/api/branch", js)
        self.assertIn(".forEach(sel=>$(sel).onchange=loadStatusSummary)", js)
        # v2.49.4 routes Management changes through the multi-select filter helper.
        self.assertIn("['#managementBrandFilter','#managementClassFilter','#managementStatusFilter'].forEach(sel=>$(sel).onchange=()=>{", js)
        self.assertIn("modelCombos.get('managementModelFilter')?.close();managementFiltersChanged()", js)
        self.assertIn("else loadManagement()", js)
        self.assertNotIn("$('#deliveryDayFilter')", js)
        # Page navigation remains reserved for explicit actions such as logout/clear-data, not filtering.
        self.assertNotIn("location.reload()", js[js.index("$('#periodFilter').onchange"):js.index("const clearDataModal")])

    def test_direct_print_parity_and_multi_branch_selector(self):
        template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "static" / "js" / "dashboard-app.js").read_text(encoding="utf-8")
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        for element_id in ["requestOutputBranch", "downloadRequest"]:
            self.assertEqual(template.count(f'id="{element_id}"'), 1, element_id)
        self.assertNotIn('id="printManagementBtn"', template)
        self.assertNotIn('id="printRequest"', template)
        self.assertIn("Multiple branches are in the request queue", template)
        self.assertIn("state.requests.filter(x=>x.branch===branch)", js)
        self.assertNotIn("$('#printRequest')", js)
        self.assertNotIn("$('#printManagementBtn')", js)
        self.assertIn("managementOutputPayload()", js)
        self.assertIn('@app.post("/admin/print/request")', app_source)
        self.assertIn('@app.post("/admin/print/management")', app_source)
        self.assertIn("_prepare_management_output", app_source)
        self.assertIn("_prepare_branch_request_output", app_source)

        branch_print = app_source[app_source.index("def _branch_request_print_html"):app_source.index('@app.post("/admin/export/request")')]
        for unwanted in ["Prepared / Reviewed By", "Approved By", "Direct Print", "request line(s)"]:
            self.assertNotIn(unwanted, branch_print)

    def test_direct_print_html_uses_same_business_columns_as_excel(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        branch_section = app_source[app_source.index("def _branch_request_print_html"):app_source.index('@app.post("/admin/export/request")')]
        management_section = app_source[app_source.index("def _management_print_html"):app_source.index('@app.post("/admin/export/management")')]
        for heading in ["BRANCH REQUEST STATUS REPORT", "REQUEST QTY", "CURRENT DoI", "NEW DoI", "REMARKS"]:
            self.assertIn(heading, branch_section)
        for unwanted in ["Prepared / Reviewed By", "Approved By", "Direct Print", "request line(s)"]:
            self.assertNotIn(unwanted, branch_section)
        for heading in ["MANAGEMENT ORDER PLAN", "UNIT COST", "ORDER QTY", "TOTAL AMOUNT", "GRAND TOTAL"]:
            self.assertIn(heading, management_section)
        self.assertIn("window.print()", app_source)


    def test_direct_print_matches_excel_page_geometry_and_date_only(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        branch_section = app_source[app_source.index("def _branch_request_print_html"):app_source.index('@app.post("/admin/export/request")')]
        management_section = app_source[app_source.index("def _management_print_html"):app_source.index('@app.post("/admin/export/management")')]
        self.assertIn('strftime("%d %b %Y")', branch_section)
        self.assertNotIn('%I:%M %p', branch_section)
        self.assertIn('excel_widths = [5.5, 20.0, 8.0, 14.0, 14.0, 9.0, 10.0, 13.0, 10.0, 10.0, 22.0]', branch_section)
        self.assertIn('excel_widths = [10.0, 13.0, 18.0, 8.0, 21.0, 15.0, 15.0, 9.0, 8.0, 13.0, 18.0, 12.0, 10.0, 19.0, 30.0]', management_section)
        self.assertIn('orientation="portrait"', management_section)
        self.assertIn('page_margin=".08in"', management_section)
        self.assertIn('grand-blank', management_section)

    def test_theme_contrast_guard_is_loaded_for_main_aging_and_login(self):
        guard = (ROOT / "static" / "css" / "v2471-theme-contrast.css").read_text(encoding="utf-8")
        for rel in ["templates/index.html", "templates/aging/base.html", "templates/login.html"]:
            self.assertIn("v2471-theme-contrast.css", (ROOT / rel).read_text(encoding="utf-8"), rel)
        self.assertIn('html[data-theme="dark"] [class*="text-slate-600"]', guard)
        self.assertIn('html[data-theme="light"] [class*="text-amber-300"]', guard)
        self.assertIn('.sidebar-logo-img,.sidebar-logo-mini', guard)
        self.assertIn('filter:none!important', guard)

if __name__ == "__main__":
    unittest.main()
