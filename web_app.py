from __future__ import annotations

import sys
import tempfile
from datetime import datetime
from pathlib import Path

import streamlit as st


APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "app_data"
DATA_DIR.mkdir(exist_ok=True)
LEGACY_PATH = DATA_DIR / "legacy_reference.xlsx"
METER_PATH = DATA_DIR / "meter_reference.xlsx"
LATEST_PATH = DATA_DIR / "latest_report.xlsx"
LOGO_PATH = APP_DIR / "xlab_logo.png"

sys.path.insert(0, str(APP_DIR))
import modem_text_processor as processor  # noqa: E402


st.set_page_config(page_title="XLab Technology | تقارير العدادات", page_icon=":material/hub:", layout="wide")
st.html(
    """
    <style>
    .stApp { direction: rtl; }
    [data-testid="stMarkdownContainer"], label, p, h1, h2, h3 { text-align: right; }
    div[data-testid="stFileUploaderDropzone"] { direction: rtl; }
    @keyframes xlab-enter { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
    .st-key-brand_banner { border-top: 4px solid #1748B8; box-shadow: 0 12px 30px rgba(12, 43, 92, .10); animation: xlab-enter .55s ease-out both; }
    .st-key-reference_section, .st-key-chat_section, .st-key-results_section { animation: xlab-enter .45s ease-out both; }
    .st-key-generate_reports button { transition: transform .18s ease, box-shadow .18s ease; }
    .st-key-generate_reports button:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(23, 72, 184, .20); }
    @media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation-duration: .01ms !important; transition-duration: .01ms !important; } }
    </style>
    """
)

with st.container(key="brand_banner", border=True):
    brand_text, brand_logo = st.columns([3, 1], vertical_alignment="center")
    with brand_text:
        st.caption("XLab Technology")
        st.title("نظام تقارير العدادات", icon=":material/hub:")
        st.write("ارفع تصدير الشات، وهيتجهز تقرير العدادات والتحديثات والنشر تلقائيًا.")
    with brand_logo:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), width=185, alt="شعار شركة XLab Technology")
st.caption("شيتا Update Daily Report وcustomer PUBLISH يحتفظان بالسجلات السابقة ويضيفان سجلات كل شات جديد بتاريخها. للوضع الداكن، افتح قائمة الإعدادات أعلى الصفحة ثم Theme واختار Dark.")

with st.container(key="reference_section", border=True):
    with st.expander("ملفات المرجع المحفوظة على هذا الجهاز", expanded=True, icon=":material/folder_open:"):
        st.write("ارفع ملفي المرجع أول مرة. التطبيق يحتفظ بهما محليًا لاستخدامهما في التشغيلات التالية.")
        c1, c2 = st.columns(2)
        with c1:
            legacy_upload = st.file_uploader("ملف legacy (.xlsx)", type=["xlsx"], key="legacy")
            if legacy_upload:
                LEGACY_PATH.write_bytes(legacy_upload.getvalue())
                st.success("تم حفظ ملف legacy المرجعي", icon=":material/check_circle:")
            elif LEGACY_PATH.exists():
                st.badge("ملف legacy محفوظ وجاهز", icon=":material/check_circle:", color="green")
        with c2:
            meter_upload = st.file_uploader("ملف Meter.xlsx (.xlsx)", type=["xlsx"], key="meter")
            if meter_upload:
                METER_PATH.write_bytes(meter_upload.getvalue())
                st.success("تم حفظ ملف Meter.xlsx المرجعي", icon=":material/check_circle:")
            elif METER_PATH.exists():
                st.badge("ملف Meter.xlsx محفوظ وجاهز", icon=":material/check_circle:", color="green")

with st.container(key="chat_section", border=True):
    st.subheader("تشغيل شات جديد", icon=":material/cloud_upload:")
    chat_upload = st.file_uploader("تصدير الشات النصي (.txt)", type=["txt"], key="chat")
    previous_upload = st.file_uploader(
        "تقرير سابق (اختياري — ارفعه لو عدّلت شيت المراجعة يدويًا)", type=["xlsx"], key="previous"
    )
    use_latest = st.checkbox(
        "استخدم آخر تقرير محفوظ للتحديث التراكمي (أزل العلامة لإعادة التجهيز من الصفر)",
        value=LATEST_PATH.exists(),
        disabled=not LATEST_PATH.exists() or previous_upload is not None,
    )

if st.button("جهّز التقارير", type="primary", width="stretch", key="generate_reports", icon=":material/auto_awesome:"):
    missing = []
    if not chat_upload:
        missing.append("تصدير الشات")
    if not LEGACY_PATH.exists():
        missing.append("ملف legacy")
    if not METER_PATH.exists():
        missing.append("ملف Meter.xlsx")
    if missing:
        st.error("ارفع أو احفظ الملفات المطلوبة: " + "، ".join(missing))
    else:
        with st.spinner("بجهز الشيتات…"):
            try:
                with tempfile.TemporaryDirectory(prefix="meter_web_") as tmp:
                    tmpdir = Path(tmp)
                    chat_path = tmpdir / chat_upload.name
                    chat_path.write_bytes(chat_upload.getvalue())
                    if previous_upload is not None:
                        previous_path = tmpdir / previous_upload.name
                        previous_path.write_bytes(previous_upload.getvalue())
                    elif use_latest and LATEST_PATH.exists():
                        previous_path = LATEST_PATH
                    else:
                        previous_path = None

                    messages = processor.parse_chat(chat_path.read_text(encoding="utf-8-sig", errors="replace"))
                    initial, cutoff = processor.read_previous(previous_path) if previous_path else (None, None)
                    previous_review, manual_fixes = processor.read_previous_review(previous_path, initial or {}) if previous_path else ([], {})
                    previous_reports = processor.read_previous_reports(previous_path) if previous_path else None
                    previous_ids = {meter for rec in (initial or {}).values() for meter in rec["meters"]}
                    daily_cutoff = processor.first_run_daily_cutoff(messages, cutoff)
                    fresh_ids, batch_date = processor.collect_chat_updates(messages, daily_cutoff)
                    new_ids = fresh_ids - previous_ids
                    new_ids.update(manual_fixes)
                    report_update_ids = set(fresh_ids) | set(manual_fixes)
                    notes = processor.collect_correction_notes(messages, daily_cutoff)
                    notes.update({meter: "تم تحديد المودم من شيت المراجعة" for meter in manual_fixes})
                    additions = processor.collect_unassigned_additions(messages, daily_cutoff)
                    devices = processor.process_messages(messages, initial, cutoff)
                    processor.apply_manual_fixes(devices, manual_fixes, batch_date)

                    output_path = tmpdir / "Meter_Details.xlsx"
                    out, meter_count, counts = processor.make_workbook(
                        devices,
                        chat_path,
                        output_path,
                        LEGACY_PATH,
                        METER_PATH,
                        new_ids,
                        batch_date,
                        notes,
                        additions,
                        previous_review,
                        previous_reports,
                        report_update_ids,
                    )
                    workbook_bytes = out.read_bytes()
                    LATEST_PATH.write_bytes(workbook_bytes)
                    label_date = (batch_date or datetime.now()).strftime("%d-%m-%Y")
                    st.session_state["result_bytes"] = workbook_bytes
                    st.session_state["result_name"] = f"Meter_Details_{label_date}.xlsx"
                    st.session_state["result_summary"] = {
                        "meters": meter_count,
                        "new": counts["new_daily_rows"],
                        "legacy_models": counts["added_models"],
                        "legacy_rows": counts["added_rows"],
                        "matched_ids": counts["meter_ids_matched"],
                        "missing_ids": counts["meter_ids_missing"],
                    }
            except Exception as exc:
                st.error(f"ماقدرتش أجهز الملف: {exc}")

if "result_bytes" in st.session_state:
    with st.container(key="results_section", border=True):
        st.success("التقارير جاهزة", icon=":material/task_alt:")
        summary = st.session_state["result_summary"]
        a, b, c = st.columns(3)
        a.metric("صفوف العدادات", summary["meters"], border=True)
        b.metric("إضافات اليوم", summary["new"], border=True)
        c.metric("مطابقات ID", summary["matched_ids"], border=True)
        st.caption(f"موديمات legacy جديدة: {summary['legacy_models']} | صفوف legacy الجديدة: {summary['legacy_rows']} | ID بلا مطابقة: {summary['missing_ids']}")
        st.download_button(
            "تحميل ملف Excel",
            data=st.session_state["result_bytes"],
            file_name=st.session_state["result_name"],
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
            width="stretch",
            icon=":material/download:",
        )

st.caption("إذا عدّلت مودمًا في شيت Needs Review، ارفع نسخة التقرير المعدّلة في خانة التقرير السابق عند التشغيل التالي.")
