"""Independent branch unit allocation planning; no truck scheduling or stock posting."""
from __future__ import annotations

import re
import os
import secrets
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .branch_request import finite_number, resolve_ads, projected_doi


def clean(value):
    return "" if value is None else str(value).strip()


def source_locations():
    values = ["GREATWALL", "GENSAN"]
    for raw in os.getenv("SCM_EXTRA_SOURCES", "").split(","):
        name = raw.strip().upper()
        if name and name not in values:
            if not re.fullmatch(r"[A-Z0-9][A-Z0-9 ._/-]{0,59}",name) or len(",".join(values+[name]))>250:
                raise ValueError("Invalid SCM_EXTRA_SOURCES. Use short location names up to 250 combined characters.")
            values.append(name)
    return values


def source_name(value):
    name = clean(value)
    if name.upper() in source_locations():
        return name.upper()
    return name[:150]


def key(branch, model, brand=""):
    return json.dumps([clean(branch).upper(), clean(model).upper(), clean(brand).upper()], ensure_ascii=False, separators=(",", ":"))


def catalog(records):
    result = {}
    for r in records:
        k = key(r["branch"], r["model"], r.get("brand"))
        if k in result and result[k]["rank"] <= r.get("rank", 999999):
            continue
        ads, _ = resolve_ads(r.get("imported_ads", r.get("avg_daily_sale")), r.get("sales_3m"))
        result[k] = {
            "key": k, "branch": r["branch"], "model": r["model"], "brand": clean(r.get("brand")),
            "area": clean(r.get("area")), "class": r.get("class") or "",
            "rank": r.get("rank", 999999), "stock_status": clean(r.get("stock_status")),
            "inventory": r.get("inventory"), "suggested_transfer": r.get("suggested_transfer"),
            "doi": r.get("doi") if ads and ads > 0 else None, "ads": ads, "sales_3m": r.get("sales_3m"),
            "matched": True,
        }
    return result


def import_signature(rows):
    """Compare planned quantities and attributes independent of row order and random IDs."""
    fields = ("branch","model","brand","source","allocation_date","quantity","area","class","priority","remarks")
    return revision(sorted([[clean(r.get(k)).casefold() for k in fields] for r in rows]))


def priority(value):
    token = clean(value).lower()
    if token in ("yes","y","true","1","high","priority","priority allocation","★ priority allocation","urgent","rush"):
        return True
    if token in ("","normal","standard","no","false","0","n"):
        return False
    raise ValueError("Use Priority or Normal in the Priority column.")


def normalize_rows(rows, references, infer=False):
    if not isinstance(rows, list) or len(rows) > 20000:
        raise ValueError("Allocation requires a list of at most 20,000 rows.")
    by_pair = defaultdict(list)
    areas, brands, branches, models = defaultdict(set), defaultdict(set), {}, {}
    for ref in references.values():
        if infer:
            b, m = ref["branch"].upper(), ref["model"].upper()
            branches[b], models[m] = ref["branch"], ref["model"]
            if ref["area"]: areas[b].add(ref["area"])
            if ref["brand"]: brands[m].add(ref["brand"])
        by_pair[key(ref["branch"], ref["model"])].append(ref)
    out, seen = [], set()
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Line {i}: invalid allocation row.")
        branch, model, brand = (clean(row.get(f)) for f in ("branch", "model", "brand"))
        area = clean(row.get("area"))
        if len(area) > 100:
            raise ValueError(f"Line {i}: Area must be at most 100 characters.")
        remarks = clean(row.get("remarks"))
        cls = clean(row.get("class")).upper().replace("CLASS ", "")
        qty = finite_number(row.get("quantity"))
        if not branch or not model or qty is None or qty <= 0 or not qty.is_integer() or qty > 1000000:
            raise ValueError(f"Line {i}: Branch, Model and positive whole Quantity (max 1,000,000) are required.")
        if any(len(v) > 250 for v in (branch, model, brand)) or len(remarks) > 1000:
            raise ValueError(f"Line {i}: name or remarks exceed allowed length.")
        if cls not in ("", "A", "B", "C"):
            raise ValueError(f"Line {i}: Class must be A, B, C or blank.")
        ref = references.get(key(branch, model, brand))
        if not ref and not brand:
            options = by_pair[key(branch, model)]
            if len(options) > 1:
                raise ValueError(f"Line {i}: multiple brands match {branch} / {model}; specify Brand.")
            ref = options[0] if options else None
        if ref:
            branch, model, brand = ref["branch"], ref["model"], ref["brand"]
        elif infer:
            branch = branches.get(branch.upper(), branch)
            model = models.get(model.upper(), model)
            choices = brands[model.upper()]
            if not brand and len(choices) == 1:
                brand = next(iter(choices))
            if not brand and len(choices) > 1:
                raise ValueError(f"Line {i}: specify Brand for {model}.")
            if not area and len(areas[branch.upper()]) == 1:
                area = next(iter(areas[branch.upper()]))
        k = key(branch, model, brand)
        line_id=clean(row.get('line_id'))
        if line_id:
            if not re.fullmatch('[0-9a-f]{20}',line_id):raise ValueError('Invalid distribution line.')
            k+=':'+line_id
        if k in seen:
            raise ValueError(f"Line {i}: duplicate branch/model/brand ({branch} / {model}). Combine quantities into one line.")
        seen.add(k)
        out.append({"key": k, "priority": priority(row.get("priority")), **({"area": area} if area else {}), "branch": branch, "model": model, "brand": brand,
                    "class": cls, "quantity": int(qty), "remarks": remarks,
                    "source":source_name(row.get("source")),"allocation_date":allocation_date(row.get("allocation_date"), i),
                    **({"line_id":line_id} if line_id else {})})
    return out


def allocation_date(value, line):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    raw = clean(value)
    if not raw:
        return ""
    for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Line {line}: invalid Allocation Date. Use YYYY-MM-DD or MM/DD/YYYY.")


def normalize_week(value):
    value = clean(value)
    if value:
        try:
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError
        except ValueError:
            raise ValueError("Plan week must be a valid date (YYYY-MM-DD).") from None
    return value


def enrich(rows, references):
    result = []
    branch_areas = defaultdict(set)
    for item in references.values():
        if item.get("area"):
            branch_areas[clean(item["branch"]).upper()].add(item["area"])
    for row in rows:
        ref = references.get(key(row["branch"],row["model"],row.get("brand")))
        areas = branch_areas[clean(row["branch"]).upper()]
        if not row.get("area") and len(areas) == 1:
            row = {**row, "area": next(iter(areas))}
        # An unmatched import remains visible and exportable, never assigned fabricated metrics.
        result.append({**(ref or {"area": "", "matched": False, "inventory": None, "ads": None,
                                    "doi": None, "stock_status": "", "suggested_transfer": None}),
                       **row, "class": row["class"] or (ref or {}).get("class", ""),
                       "projected_doi": projected_doi(ref["inventory"], row["quantity"], ref["ads"]) if ref else None})
    return result


def load_plan(path):
    if not path.exists():
        return {"week_start": "", "rows": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        raise ValueError("The saved allocation file is invalid; restore a backup before saving.")
    return data


def revision(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def save_plan(path, plan):
    data = json.dumps(plan, indent=2, ensure_ascii=False).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        tmp_path.replace(path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return data


def read_import(path, references):
    aliases = {
        "model": {"model", "unit", "item", "standard description", "item description"},
        "branch": {"branch", "branch name", "retail branch"},
        "area": {"area","area name","branch area"},
        "brand": {"brand"}, "class": {"class", "classification", "abc class"},
        "suggestion": {"suggested transfer"},
        "quantity": {"quantity", "qty", "allocation", "allocated qty", "allocated quantity"},
        "source": {"source location","source","from (source location)","from","warehouse"},
        "allocation_date": {"allocation date", "allocationdate", "date allocated"},
        "priority": {"priority","priority allocation","urgent","rush"},
        "remarks": {"remarks", "remark", "notes", "note"},
    }
    workbook = None
    try:
        if path.suffix.lower() == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as f:
                sheets = [list(csv.reader(f))]
        else:
            workbook = load_workbook(path, read_only=True, data_only=True)
            sheets = (ws.values for ws in sorted(workbook, key=lambda w: {"allocation":0, "raw":1}.get(w.title.strip().lower(),2)))
        for sheet in sheets:
            iterator = iter(sheet)
            mapping = None
            for _ in range(20):
                row = next(iterator, None)
                if row is None:
                    break
                found = {}
                for col, value in enumerate(row):
                    h = " ".join(clean(value).lower().replace("_", " ").split())
                    for field, names in aliases.items():
                        if h in names and field not in found:
                            found[field] = col
                if "quantity" not in found and "suggestion" in found:
                    found["quantity"] = found["suggestion"]
                if {"model", "branch", "quantity"} <= found.keys():
                    mapping = found
                    break
            if mapping is None:
                continue
            raw = []
            for row in iterator:
                record = {field: row[col] if col < len(row) else None for field, col in mapping.items()}
                if mapping.get("suggestion") == mapping["quantity"]:
                    number = finite_number(record["quantity"])
                    if number is None or number <= 0:
                        continue
                    record["quantity"] = math.ceil(number)
                    if clean(record.get("class")).upper().replace("CLASS ", "") not in ("A","B","C"):
                        record["class"] = ""
                if any(clean(v) for v in record.values()):
                    raw.append(record)
                    if len(raw) > 20000:
                        raise ValueError("Allocation imports are limited to 20,000 rows.")
            if not raw:
                raise ValueError("The allocation file contains no allocation rows.")
            locations = source_locations()
            for i,record in enumerate(raw,1):
                src=source_name(record.get("source"))
                if src and src not in locations:
                    raise ValueError(f"Line {i}: unknown Source Location. Choose {', '.join(locations)}.")
                record["source"]=src
                # Keep each input line identifiable until the planner previews its merge policy.
                record["line_id"]=secrets.token_hex(10)
            return normalize_rows(raw, references, infer=True)
    finally:
        if workbook:
            workbook.close()
    raise ValueError("Import requires Model, Branch and Quantity columns. Area, Class, Brand, Remarks, Allocation Date and Source Location are optional.")


def _write_rows(ws, headers, rows, widths):
    ws.append(headers)
    for row in rows:
        ws.append(row)
        # Prevent formula injection from imported/user-entered text.
        for cell in ws[ws.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="153B66")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for i, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width


def build_xlsx(rows=None, week_start=""):
    wb = Workbook()
    ws = wb.active
    ws.title = "Allocation"
    headers = ["Model", "Branch", "Class", "Quantity", "Remarks", "Brand", "Allocation Date", "Source Location"]
    widths = [33, 28, 12, 14, 35, 18, 21, 24]
    ws.column_dimensions["G"].number_format = "yyyy-mm-dd"
    if rows is None:
        from openpyxl.worksheet.datavalidation import DataValidation
        from openpyxl.comments import Comment
        _write_rows(ws, headers + ["Area","Priority"], [], widths + [21,24])
        pr = DataValidation(type="list", formula1='"Normal,Priority Allocation"', allow_blank=True, showErrorMessage=True)
        ws.add_data_validation(pr)
        pr.add("J2:J1048576")
        ws["I1"].comment = Comment("Optional. Enter the destination branch area, e.g. AREA III-A. Leave blank to use a matching SCM record.", "SCM")
        ws["I1"].fill = PatternFill("solid", fgColor="00665F")
        ws["G1"].comment = Comment("Enter the original allocation date as an Excel date or YYYY-MM-DD. Optional for legacy records.", "SCM")
        rule = DataValidation(type="date", operator="between", formula1="DATE(1900,1,1)", formula2="DATE(9999,12,31)", allow_blank=True)
        rule.showErrorMessage = True
        rule.error = "Enter a valid Excel date."
        rule.showInputMessage = True
        rule.prompt = "Original allocation date (YYYY-MM-DD)"
        ws.add_data_validation(rule)
        rule.add("G2:G1048576")
    else:
        headers += ["Area", "Stock Status", "Branch Inventory", "Suggested Transfer", "Current DoI", "Projected DoI", "Data Match", "Priority"]
        widths += [17, 20, 16, 17, 14, 14, 17, 24]
        _write_rows(ws, headers, [[r["model"], r["branch"], r["class"], r["quantity"], r["remarks"], r["brand"], date.fromisoformat(r["allocation_date"]) if r.get("allocation_date") else None, r.get("source",""), r.get("area"),
                                  r.get("stock_status"), r.get("inventory"), r.get("suggested_transfer"),
                                  r.get("doi"), r.get("projected_doi"), "Matched" if r["matched"] else "Unmatched", "Priority Allocation" if r.get("priority") else "Normal"]
                                 for r in rows], widths)
        for i,r in enumerate(rows,2):
            if r.get("priority"):
                ws.cell(i,16).fill = PatternFill("solid", fgColor="FFDA74")
        summary = wb.create_sheet("Area Summary")
        groups = defaultdict(lambda: [0, set(), 0])
        for r in rows:
            g = groups[r.get("area") or "Unmatched / unassigned"]
            g[0] += r["quantity"]
            g[1].add(r["branch"])
            g[2] += 1
        _write_rows(summary, ["Area", "Allocated Units", "Branches", "Lines"],
                    [[a, g[0], len(g[1]), g[2]] for a, g in sorted(groups.items())], [29, 19, 14, 14])
        summary.append(["TOTAL", sum(r["quantity"] for r in rows), len({r["branch"] for r in rows}), len(rows)])
        info = wb.create_sheet("Plan Info")
        _write_rows(info, ["Field", "Value"], [["Week starting", week_start], ["Note", "Planning only; branch inventory and projected DoI use the active SCM workbook. No warehouse stock has been reserved."]], [25, 110])
    from openpyxl.worksheet.datavalidation import DataValidation
    source_rule=DataValidation(type="list",formula1='"'+','.join(source_locations())+'"',allow_blank=True,showDropDown=False)
    source_rule.showErrorMessage=True
    source_rule.errorTitle="Unknown warehouse"
    source_rule.error="Select a Source Location from the list."
    source_rule.showInputMessage=True
    source_rule.promptTitle="Source Location"
    source_rule.prompt="Choose the warehouse supplying these units."
    ws.add_data_validation(source_rule)
    source_rule.add("H2:H1048576")
    ws["H1"].fill=PatternFill("solid",fgColor="00665F")
    ws["G1"].fill=PatternFill("solid",fgColor="20599A")
    ws.sheet_properties.tabColor="00665F"
    output = BytesIO()
    wb.save(output)
    return output.getvalue()
