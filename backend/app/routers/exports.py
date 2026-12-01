from io import BytesIO
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from ..auth import get_current_admin
from ..database import get_sync_db
from ..engine.time_utils import get_shift_teaching_periods
from ..models.common import DAYS_OF_WEEK, serialize_docs

router = APIRouter(prefix="/api/exports", tags=["Reports & Exports"], dependencies=[Depends(get_current_admin)])


def _load_export_data(
    db,
    version_id: Optional[str],
    view_type: str,
    target_id: Optional[str],
):
    ver = (
        db.timetable_versions.find_one({"_id": version_id})
        if version_id
        else db.timetable_versions.find_one({"is_active": True}, sort=[("created_at", -1)])
    )
    if not ver:
        ver = db.timetable_versions.find_one({}, sort=[("created_at", -1)])
    if not ver:
        raise HTTPException(status_code=404, detail="No generated timetable found to export")

    vid = str(ver["_id"])
    filt: Dict[str, Any] = {"version_id": vid}
    title_scope = "Complete Department"

    dept = db.departments.find_one({}) or {"name": "Artificial Intelligence and Data Science", "code": "AIDS"}
    years = {str(y["_id"]): y for y in db.academic_years.find({})}
    divs = {str(d["_id"]): d for d in db.divisions.find({})}
    teachers = {str(t["_id"]): t for t in db.teachers.find({})}
    classrooms = {str(c["_id"]): c for c in db.classrooms.find({})}
    labs = {str(l["_id"]): l for l in db.laboratories.find({})}
    batches = {str(b["_id"]): b for b in db.batches.find({})}
    shifts = {str(s["_id"]): s for s in db.shifts.find({})}

    if view_type == "year" and target_id:
        filt["academic_year_id"] = target_id
        y = years.get(target_id, {})
        title_scope = f"Year: {y.get('name', target_id)} (Sem {y.get('semester', '')})"
    elif view_type == "division" and target_id:
        filt["division_id"] = target_id
        d = divs.get(target_id, {})
        y = years.get(d.get("academic_year_id"), {})
        title_scope = f"Division: {d.get('code', target_id)} | {y.get('name', '')} (Sem {y.get('semester', '')})"
    elif view_type == "teacher" and target_id:
        filt["teacher_ids"] = target_id
        t = teachers.get(target_id, {})
        title_scope = f"Teacher: {t.get('name', target_id)}"
    elif view_type == "classroom" and target_id:
        filt["room_id"] = target_id
        c = classrooms.get(target_id, {})
        title_scope = f"Classroom: {c.get('name', target_id)} ({c.get('room_code', '')})"
    elif view_type == "laboratory" and target_id:
        filt["room_id"] = target_id
        l = labs.get(target_id, {})
        title_scope = f"Laboratory: {l.get('name', target_id)} ({l.get('lab_code', '')})"
    elif view_type == "batch" and target_id:
        filt["batch_id"] = target_id
        b = batches.get(target_id, {})
        title_scope = f"Practical Batch: {b.get('code', target_id)}"

    sessions = serialize_docs(list(db.timetable_sessions.find(filt).sort([("day", 1), ("period_number", 1)])))
    return ver, dept, title_scope, sessions, divs, shifts, years


def _build_grid_rows(sessions: List[Dict[str, Any]], shifts: Dict[str, Any]):
    """Group sessions into (time_label, day -> cell_text) rows sorted by start_time."""
    time_keys = sorted({(s["start_time"], s["end_time"], s["period_number"]) for s in sessions})
    if not time_keys:
        # fallback using shifts
        for sh in shifts.values():
            for p, ps in get_shift_teaching_periods(sh).items():
                time_keys.append((ps["start_time"], ps["end_time"], p))
        time_keys = sorted(set(time_keys))

    # Map each session to all time slots it spans
    cell_map: Dict[tuple, List[str]] = {}
    for s in sessions:
        sh = shifts.get(s.get("shift_id"), {})
        teaching = get_shift_teaching_periods(sh) if sh else {}
        p_start = int(s["period_number"])
        dur = int(s.get("duration_periods", 1))
        batch_tag = f" [{s['batch_name']}]" if s.get("batch_name") else ""
        type_tag = s.get("session_type", "theory").upper()
        txt = (
            f"{s.get('subject_code', '')} - {s.get('subject_name', '')}{batch_tag}\n"
            f"{', '.join(s.get('teacher_names', []))}\n"
            f"{s.get('division_name', '')} | {s.get('room_code') or s.get('room_name', '')} ({type_tag})"
        )
        for offset in range(dur):
            p = p_start + offset
            ps = teaching.get(p)
            if ps:
                tk = (ps["start_time"], ps["end_time"], p)
            elif offset == 0:
                tk = (s["start_time"], s["end_time"], p)
            else:
                continue
            cell_map.setdefault((tk, s["day"]), []).append(txt)

    rows = []
    for tk in time_keys:
        row = [f"P{tk[2]}\n{tk[0]} - {tk[1]}"]
        for d in DAYS_OF_WEEK:
            entries = cell_map.get((tk, d), [])
            row.append("\n---\n".join(entries) if entries else "-")
        rows.append(row)
    return rows


@router.get("/pdf")
def export_pdf(
    version_id: Optional[str] = Query(None),
    view_type: str = Query("department"),
    target_id: Optional[str] = Query(None),
):
    db = get_sync_db()
    ver, dept, title_scope, sessions, divs, shifts, years = _load_export_data(db, version_id, view_type, target_id)

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=24,
        rightMargin=24,
        topMargin=24,
        bottomMargin=24,
    )
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"<b>Department of {dept.get('name', 'AI & DS')}</b>", styles["Title"]))
    elements.append(
        Paragraph(
            f"<b>{ver.get('name', 'Timetable')}</b> | {title_scope} | Generated: {ver.get('created_at', '')[:10]}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 12))

    # If department-wide, export one table per division for crisp readability
    if view_type == "department" and not target_id:
        div_list = sorted(divs.values(), key=lambda x: x.get("code", ""))
        for div in div_list:
            did = str(div["_id"])
            div_sessions = [s for s in sessions if s.get("division_id") == did]
            if not div_sessions:
                continue
            y = years.get(div.get("academic_year_id"), {})
            elements.append(
                Paragraph(
                    f"<b>Division {div.get('code')}</b> — {y.get('name', '')} (Semester {y.get('semester', '')})",
                    styles["Heading3"],
                )
            )
            elements.append(Spacer(1, 4))
            grid_rows = _build_grid_rows(div_sessions, shifts)
            table_data = [["Period / Time"] + DAYS_OF_WEEK] + grid_rows
            tbl = Table(table_data, colWidths=[78] + [118] * 6, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 7),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ]
                )
            )
            elements.append(tbl)
            elements.append(Spacer(1, 14))
    else:
        grid_rows = _build_grid_rows(sessions, shifts)
        table_data = [["Period / Time"] + DAYS_OF_WEEK] + (grid_rows or [["-", "-", "-", "-", "-", "-", "-"]])
        tbl = Table(table_data, colWidths=[78] + [118] * 6, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ]
            )
        )
        elements.append(tbl)

    doc.build(elements)
    buf.seek(0)
    filename = f"timetable_{view_type}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/excel")
def export_excel(
    version_id: Optional[str] = Query(None),
    view_type: str = Query("department"),
    target_id: Optional[str] = Query(None),
):
    db = get_sync_db()
    ver, dept, title_scope, sessions, divs, shifts, years = _load_export_data(db, version_id, view_type, target_id)

    wb = openpyxl.Workbook()
    # Remove default sheet later after creating sheets
    default_ws = wb.active

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    title_font = Font(bold=True, size=12, color="0F172A")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    def write_sheet(sheet_name: str, subtitle: str, sheet_sessions: List[Dict[str, Any]]):
        ws = wb.create_sheet(title=sheet_name[:31])
        ws["A1"] = f"Department of {dept.get('name', 'AI & DS')} — {ver.get('name', 'Timetable')}"
        ws["A1"].font = title_font
        ws["A2"] = f"{subtitle} | Generated: {ver.get('created_at', '')[:10]}"
        ws.merge_cells("A1:G1")
        ws.merge_cells("A2:G2")

        headers = ["Period / Time"] + DAYS_OF_WEEK
        ws.append([])
        ws.append(headers)
        header_row = 4
        for col_idx in range(1, 8):
            cell = ws.cell(row=header_row, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = thin_border

        grid_rows = _build_grid_rows(sheet_sessions, shifts)
        for r_idx, row_vals in enumerate(grid_rows, start=5):
            ws.append(row_vals)
            ws.row_dimensions[r_idx].height = 54
            for col_idx in range(1, 8):
                c = ws.cell(row=r_idx, column=col_idx)
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                c.border = thin_border

        ws.column_dimensions["A"].width = 18
        for col_letter in ["B", "C", "D", "E", "F", "G"]:
            ws.column_dimensions[col_letter].width = 28

    if view_type == "department" and not target_id:
        for div in sorted(divs.values(), key=lambda x: x.get("code", "")):
            did = str(div["_id"])
            div_sessions = [s for s in sessions if s.get("division_id") == did]
            if div_sessions:
                y = years.get(div.get("academic_year_id"), {})
                write_sheet(div.get("code", did), f"Division {div.get('code')} ({y.get('name', '')}, Sem {y.get('semester', '')})", div_sessions)
    else:
        write_sheet(view_type.title(), title_scope, sessions)

    if len(wb.sheetnames) > 1:
        wb.remove(default_ws)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"timetable_{view_type}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
