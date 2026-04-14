import os
import re
import html
import sys
import tempfile
import base64
import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import importlib
import pipeline
import project_manager
importlib.reload(pipeline)
importlib.reload(project_manager)

from pipeline import AutomationPipeline
from project_manager import ProjectManager

load_dotenv()

st.set_page_config(
    page_title="Sarvatra QA Studio",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# Session state
# ─────────────────────────────────────────────
def initialize_session_state():
    defaults = {
        "active_project": None,
        "active_version": None,
        "analysis_output": "",
        "test_cases_output": "",
        "script_content_output": "",
        "script_path_output": "",
        "case_statuses": {},
        "rejection_reasons": {},
        "base_url": "https://example.com",
        "uploaded_file_name": "",
        "source_link_val": "",
        "source_mode": "Document upload",
        "framework": "Pytest",
        "language": "Python",
        "regen_mode": "Diff only",
        "show_regen_only": False,
        "show_history": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

def reset_project_state():
    st.session_state.active_project = None
    st.session_state.active_version = None
    st.session_state.analysis_output = ""
    st.session_state.test_cases_output = ""
    st.session_state.script_content_output = ""
    st.session_state.script_path_output = ""
    st.session_state.case_statuses = {}
    st.session_state.rejection_reasons = {}
    st.session_state.uploaded_file_name = ""
    st.session_state.show_regen_only = False
    st.session_state.show_history = False

def save_uploaded_file(uploaded_file) -> str:
    suffix = Path(uploaded_file.name).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getbuffer())
        return tmp.name

# ─────────────────────────────────────────────
# Test-case parsing
# ─────────────────────────────────────────────
def split_test_cases(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").strip()
    if not normalized:
        return []
    pattern = re.compile(
        r"(?=^\s*(?:\[\w+\]\s+)?(?:\*\*)?Scenario(?: Outline)?\s*:)",
        re.MULTILINE | re.IGNORECASE,
    )
    parts = pattern.split(normalized)
    scenarios = []
    for part in parts:
        cleaned = part.strip()
        if not cleaned:
            continue
        lines = [l for l in cleaned.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        title_line = lines[0]
        is_generic = re.search(r"Scenario:\s*Scenario$", title_line, re.IGNORECASE)
        if is_generic:
            continue
        if re.match(r"^(?:Feature\s*:|Test Cases\s*:)", cleaned, re.IGNORECASE):
            continue
        scenarios.append(cleaned)
    return scenarios

def parse_test_case(test_case: str):
    normalized = html.unescape(test_case).replace("**", "").replace("\r\n", "\n").strip()
    normalized = re.sub(r"<[^>]*>", " ", normalized)
    lines = [line.strip() for line in normalized.splitlines() if line.strip()]
    title = "Scenario"
    is_outline = False
    steps = []
    examples = None
    in_examples = False
    example_lines = []

    for line in lines:
        if re.search(r"Scenario Outline:", line, re.IGNORECASE):
            is_outline = True
            title = re.sub(r"^.*?Scenario Outline:\s*", "", line, flags=re.IGNORECASE).strip()
            continue
        if re.search(r"Scenario:", line, re.IGNORECASE):
            title = re.sub(r"^.*?Scenario:\s*", "", line, flags=re.IGNORECASE).strip()
            continue
        if re.match(r"^Examples:", line, re.IGNORECASE):
            in_examples = True
            continue
        if in_examples:
            example_lines.append(line)
            continue
        match = re.match(r"^(Given|When|Then|And|But)\s+(.*)$", line, re.IGNORECASE)
        if match:
            steps.append((match.group(1).title(), match.group(2).strip()))

    if example_lines:
        rows = []
        for el in example_lines:
            if re.match(r"^\|", el):
                cells = [c.strip() for c in el.strip().strip("|").split("|")]
                rows.append(cells)
        if len(rows) >= 1:
            examples = {"headers": rows[0], "rows": rows[1:] if len(rows) > 1 else []}

    return title, steps, examples

def _persist_statuses(pm: ProjectManager):
    """Patch only state.json for the active version — never touches metadata.json.
    This preserves file_hash / source_name while persisting the reviewed statuses."""
    proj = st.session_state.get("active_project")
    ver  = st.session_state.get("active_version")
    if not proj or not ver:
        return
    # Resolve the state.json path directly so metadata.json is never touched
    state_path = pm._get_project_path(proj) / ver / "state.json"
    if not state_path.exists():
        return
    with open(state_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["statuses"] = st.session_state.case_statuses
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def update_case_status(index: int, status: str):
    st.session_state.case_statuses[str(index)] = status
    # Persist immediately so the status survives version switches / reloads
    pm_tmp = ProjectManager()
    _persist_statuses(pm_tmp)

def migrate_statuses(old_text: str, old_statuses: dict, new_text: str) -> dict:
    if not old_text or not old_statuses:
        return {}
        
    old_cases = split_test_cases(old_text)
    new_cases = split_test_cases(new_text)
    
    def get_canon(tc: str):
        title, _, _ = parse_test_case(tc)
        clean = re.sub(r"\[\w+\]\s+", "", title)
        clean = clean.split("(ID:")[0].strip().lower()
        return clean
        
    old_map = {}
    for i, tc in enumerate(old_cases, 1):
        cn = get_canon(tc)
        old_map[cn] = old_statuses.get(str(i), "pending")
        
    new_statuses = {}
    for i, tc in enumerate(new_cases, 1):
        if "[UNCHANGED]" in tc:
            cn = get_canon(tc)
            new_statuses[str(i)] = old_map.get(cn, "pending")
        else:
            new_statuses[str(i)] = "pending"
            
    return new_statuses

# ─────────────────────────────────────────────
# Gherkin keyword coloring helpers
# ─────────────────────────────────────────────
KW_COLORS = {
    "Feature":          "#7c6fcd",
    "Scenario":         "#4a9eda",
    "Scenario Outline": "#4a9eda",
    "Given":            "#4a9eda",
    "When":             "#b07d48",
    "Then":             "#8b2020",
    "And":              "#4a9eda",
    "But":              "#b07d48",
    "Examples":         "#7c6fcd",
}

def color_inline(text: str) -> str:
    text = re.sub(
        r'"([^"]*)"',
        lambda m: f'<span style="color:#b07d48">&quot;{html.escape(m.group(1))}&quot;</span>',
        html.escape(text),
    )
    text = re.sub(
        r'&lt;([^&]*)&gt;',
        lambda m: f'<span style="color:#4a9eda">&lt;{m.group(1)}&gt;</span>',
        text,
    )
    return text

def render_examples_table(examples: dict) -> str:
    headers = examples["headers"]
    rows    = examples["rows"]
    all_rows = [headers] + rows
    widths = [max(len(str(r[ci])) if ci < len(r) else 0 for r in all_rows) for ci in range(len(headers))]

    def border_line():
        return "+-" + "-+-".join("-" * w for w in widths) + "-+"

    def fmt_row(cells, is_header=False):
        color = "#e8e8f0" if is_header else "#4a9eda"
        parts = []
        for i, w in enumerate(widths):
            val = cells[i] if i < len(cells) else ""
            padded = str(val).ljust(w)
            parts.append(f'<span style="color:{color};font-weight:{"600" if is_header else "400"}">{html.escape(padded)}</span>')
        return "| " + " | ".join(parts) + " |"

    bl = f'<span style="color:#555">{html.escape(border_line())}</span>'
    lines = [bl, fmt_row(headers, is_header=True), bl]
    for r in rows: lines.append(fmt_row(r))
    lines.append(bl)
    return "\n".join(lines)

def build_gherkin_html(title: str, steps: list, examples, is_outline: bool) -> str:
    lines = []
    kw = "Scenario Outline" if is_outline else "Scenario"
    lines.append(f'<span style="color:#4a9eda;font-weight:600">{kw}:</span> <span style="color:#c9d1d9">{html.escape(title)}</span>')
    for kw_label, text in steps:
        kw_color = KW_COLORS.get(kw_label, "#c9d1d9")
        lines.append(f'    <span style="color:{kw_color};font-weight:600">{kw_label.ljust(5)}</span> <span style="color:#c9d1d9">{color_inline(text)}</span>')
    if examples:
        lines.append(f'\n  <span style="color:#7c6fcd;font-weight:600">Examples:</span>\n{render_examples_table(examples)}')
    return "\n".join(lines)

# ─────────────────────────────────────────────
# Global CSS  ← ONLY THIS SECTION WAS CHANGED
# ─────────────────────────────────────────────
def inject_global_styles():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

        html, body, [class*="css"] { font-family: 'Inter', sans-serif; font-size: 15px !important; color: #c9d1d9; }
        h1, h2, h3, .gts-brand { font-size: 18px !important; font-weight: 600; color: #e6edf3; }

        #MainMenu, footer, header { visibility: hidden; }
        .block-container { padding: 0 !important; max-width: 100% !important; }
        .stApp { background: #0d1117 !important; }

        /* ── Sidebar ── */
        section[data-testid="stSidebar"] {
            background-color: #111318 !important;
            border-right: 1px solid #21262d !important;
            box-shadow: 4px 0 16px rgba(0,0,0,0.4);
        }
        .sidebar-title {
            font-size: 11px; font-weight: 700; color: #4d5566;
            text-transform: uppercase; letter-spacing: 0.12em;
            margin: 24px 0 8px; border-bottom: 1px solid #21262d;
            padding-bottom: 6px;
        }

        /* ── Top bar ── */
        .gts-topbar {
            display: flex; align-items: center; gap: 12px;
            padding: 11px 22px;
            background: #111318;
            border-bottom: 1px solid #21262d;
        }
        .gts-brand { font-size: 15px !important; letter-spacing: -0.01em; }

        /* ── Status chips ── */
        .gts-chip { font-size: 11px !important; font-weight: 600; padding: 3px 12px; border-radius: 4px; border: 1px solid; }
        .gts-chip-acc { background: #0d2416; border-color: #1a4a2e; color: #3fb950; }
        .gts-chip-rej { background: #2a1218; border-color: #4a1e24; color: #f85149; }
        .gts-chip-pen { background: #181c24; border-color: #2d3340; color: #6e7a94; }

        /* ── Primary button → professional slate-indigo ── */
        .stButton > button[kind="primary"],
        button[data-testid="baseButton-primary"] {
            background: #2c3a5c !important;
            color: #c8d6f5 !important;
            border: 1px solid #3d4f78 !important;
            border-radius: 6px !important;
            font-weight: 600 !important;
            font-size: 13px !important;
            letter-spacing: 0.01em !important;
            transition: background 0.18s, border-color 0.18s, box-shadow 0.18s !important;
            box-shadow: 0 1px 3px rgba(0,0,0,0.35) !important;
        }
        .stButton > button[kind="primary"]:hover,
        button[data-testid="baseButton-primary"]:hover {
            background: #364872 !important;
            border-color: #5166a0 !important;
            box-shadow: 0 2px 8px rgba(44,58,92,0.55) !important;
        }
        .stButton > button[kind="primary"]:active {
            background: #253154 !important;
            box-shadow: none !important;
        }
        .stButton > button[kind="primary"]:disabled,
        button[data-testid="baseButton-primary"]:disabled {
            background: #1c2230 !important;
            border-color: #252d3d !important;
            color: #3d4a60 !important;
            box-shadow: none !important;
        }

        /* ── Secondary button ── */
        .stButton > button[kind="secondary"],
        button[data-testid="baseButton-secondary"] {
            background: #161b22 !important;
            color: #a0aec0 !important;
            border: 1px solid #2d3340 !important;
            border-radius: 6px !important;
            font-size: 13px !important;
            font-weight: 500 !important;
            transition: background 0.15s, border-color 0.15s !important;
        }
        .stButton > button[kind="secondary"]:hover,
        button[data-testid="baseButton-secondary"]:hover {
            background: #1c2535 !important;
            border-color: #3d4f78 !important;
            color: #c8d6f5 !important;
        }

        /* ── Scenario cards ── */
        .tc-wrap {
            background: #12161d;
            border: 1px solid #21262d;
            border-radius: 8px;
            margin-bottom: 14px;
            overflow: hidden;
        }
        .tc-top { display: flex; align-items: start; gap: 8px; padding: 12px 14px; }
        .tc-id { font-family: 'JetBrains Mono'; font-size: 11px; color: #4d5566; padding-top: 2px; min-width: 46px; }
        .tc-name { font-size: 14px !important; font-weight: 600; color: #dde4f0; flex: 1; line-height: 1.45; }
        .diff-label { font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 3px; text-transform: uppercase; margin-right: 6px; }
        .diff-new  { background: #0d241622; color: #3fb950; border: 1px solid #1a4a2e; }
        .diff-upd  { background: #9e6a0318; color: #d29922; border: 1px solid #6b4a02; }
        .diff-unc  { background: #1a1e26; color: #6e7a94; border: 1px solid #252d3d; }
        .diff-regen { background: #1e1332; color: #b47aff; border: 1px solid #5b3a9e; }
        .gherkin-block {
            background: #0d1117;
            border-top: 1px solid #1e242e;
            padding: 14px 18px;
            font-family: 'JetBrains Mono';
            font-size: 12px !important;
            line-height: 1.85 !important;
            white-space: pre;
            overflow-x: auto;
        }

        /* ── Stats panel ── */
        .stats-panel {
            background: #12161d;
            border: 1px solid #21262d;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 18px;
        }
        .stat-item { margin-bottom: 10px; display: flex; justify-content: space-between; font-size: 14px; color: #8a96ab; }
        .stat-val  { font-weight: 600; color: #c8d6f5; }

        /* ── File uploader ── */
        [data-testid="stFileUploader"] {
            border: 1px dashed #2d3340 !important;
            border-radius: 8px !important;
            padding: 4px !important;
            background: #12161d !important;
        }

        /* ── Input fields ── */
        .stTextInput > div > div > input {
            background: #12161d !important;
            border: 1px solid #2d3340 !important;
            border-radius: 6px !important;
            color: #c9d1d9 !important;
            font-size: 14px !important;
        }
        .stTextInput > div > div > input:focus {
            border-color: #3d4f78 !important;
            box-shadow: 0 0 0 2px rgba(61,79,120,0.25) !important;
        }

        /* ── Streamlit labels ── */
        .stSelectbox label, .stCheckbox label,
        .stTextInput label, .stFileUploader label, .stRadio label {
            font-size: 11px !important;
            color: #4d5566 !important;
            font-weight: 700 !important;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }

        /* ── Sidebar delete buttons ── */
        [data-testid="stSidebar"] [data-testid="column"]:nth-child(2) [data-testid="stButton"] button {
            background: transparent !important;
            color: #3d4555 !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            font-size: 12px !important;
            height: 38px !important;
            display: flex !important;
            align-items: center !important;
            justify-content: flex-end !important;
            width: 100% !important;
            white-space: nowrap !important;
        }
        [data-testid="stSidebar"] [data-testid="column"]:nth-child(2) [data-testid="stButton"] button:hover {
            color: #f85149 !important;
            background: transparent !important;
        }

        /* ── Radio ── */
        .stRadio > div { gap: 16px !important; }
        .stRadio [data-testid="stMarkdownContainer"] p { font-size: 13px !important; color: #8a96ab; }

        /* ── Scrollbar ── */
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #0d1117; }
        ::-webkit-scrollbar-thumb { background: #2d3340; border-radius: 3px; }
        ::-webkit-scrollbar-thumb:hover { background: #3d4f78; }
        </style>
        """,
        unsafe_allow_html=True,
    )

def _update_rejection_reason(index: int):
    """Callback for rejection-reason text_input on_change."""
    key = f"reason_{index}"
    st.session_state.rejection_reasons[str(index)] = st.session_state.get(key, "")

def render_test_case_card(test_case: str, index: int):
    title, steps, examples = parse_test_case(test_case)
    is_outline = bool(examples) or "Scenario Outline:" in test_case
    status = st.session_state.case_statuses.get(str(index), "pending")
    is_regenerated = "[REGENERATED]" in test_case

    diff_html = ""
    is_replaced = (status == "replaced")
    
    if is_replaced:
        diff_html = '<span class="diff-label" style="background: #161b22; color: #8b949e; border: 1px dashed #30363d;">Replaced</span>'
    elif is_regenerated:
        diff_html = '<span class="diff-label diff-regen">Regenerated</span>'
    elif "[NEW]" in test_case:
        diff_html = '<span class="diff-label diff-new">New</span>'
    elif "[UPDATED]" in test_case:
        diff_html = '<span class="diff-label diff-upd">Updated</span>'
    elif "[UNCHANGED]" in test_case:
        diff_html = '<span class="diff-label diff-unc">Unchanged</span>'

    clean_title = re.sub(r"\[\w+\]\s+", "", title).split("(ID:")[0].strip()
    # Strip "(replaces SC-xxx)" from the display title but keep it visible as a sub-label
    replaces_match = re.search(r"\(replaces (SC-\d+)\)", clean_title)
    replaces_label = ""
    if replaces_match:
        replaces_label = f'<span style="font-size:10px; color:#8b6cc1; margin-left:8px;">↻ replaces {replaces_match.group(1)}</span>'
        clean_title = re.sub(r"\s*\(replaces SC-\d+\)", "", clean_title).strip()

    gherkin_html = build_gherkin_html(clean_title, steps, examples, is_outline)

    border_color = '#238636' if status == 'accepted' else '#da3633' if status == 'rejected' else '#30363d' if is_replaced else '#5b3a9e' if is_regenerated else '#2d3340'
    text_opacity = 'opacity: 0.6;' if is_replaced else 'opacity: 1;'

    st.markdown(
        f"""
        <div class="tc-wrap" style="border-left: 4px solid {border_color}; {text_opacity}">
            <div class="tc-top">
                <span class="tc-id">SC-{index:03d}</span>
                <div class="tc-name">{diff_html}{html.escape(clean_title)}{replaces_label}</div>
            </div>
            <div class="gherkin-block">{gherkin_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns([1, 1, 4])
    if status == "pending":
        c1.button("Accept", key=f"a_{index}", use_container_width=True, on_click=update_case_status, args=(index, "accepted"))
        c2.button("Reject", key=f"r_{index}", use_container_width=True, on_click=update_case_status, args=(index, "rejected"))
    elif status == "rejected":
        c1.button("Undo", key=f"u_{index}", use_container_width=True, on_click=update_case_status, args=(index, "pending"))
        with c3:
            st.text_input(
                "Reason (optional)",
                value=st.session_state.rejection_reasons.get(str(index), ""),
                key=f"reason_{index}",
                placeholder="e.g. too vague, duplicate of SC-003...",
                label_visibility="collapsed",
                on_change=_update_rejection_reason,
                args=(index, ),
            )
    elif status == "replaced":
        c1.button("Restore", key=f"rest_{index}", use_container_width=True, on_click=update_case_status, args=(index, "pending"))
    else:
        c1.button("Undo", key=f"u_{index}", use_container_width=True, on_click=update_case_status, args=(index, "pending"))

def render_app():
    initialize_session_state()
    inject_global_styles()
    pm = ProjectManager()

    with st.sidebar:
        st.markdown('<div class="gts-logo" style="margin-bottom:10px; font-size:18px; font-weight:700;">Sarvatra Technologies</div>', unsafe_allow_html=True)
        if st.button("+ New Project", key="new_proj_btn", use_container_width=True, type="primary"):
            reset_project_state()
            st.rerun()
            
        st.markdown('<div class="sidebar-title">Manage Projects</div>', unsafe_allow_html=True)
        projects = pm.list_projects()
        for p in projects:
            is_active = st.session_state.active_project == p
            pc1, pc2 = st.columns([3, 1])
            if pc1.button(p, key=f"sel_{p}", use_container_width=True, type="secondary" if not is_active else "primary"):
                st.session_state.active_project = p
                versions = pm.list_versions(p)
                if versions:
                    latest = versions[-1]
                    data, meta = pm.load_version(p, latest)
                    st.session_state.active_version = latest
                    st.session_state.analysis_output = data.get("analysis", "")
                    st.session_state.test_cases_output = data.get("test_cases", "")
                    st.session_state.case_statuses = data.get("statuses", {})
                    st.session_state.rejection_reasons = data.get("rejection_reasons", {})
                    st.session_state.script_content_output = data.get("script_content", "")
                    st.session_state.show_regen_only = False
                    st.session_state.show_history = False
                st.rerun()
            
            with pc2:
                if st.button("Delete", key=f"del_proj_{p}", help=f"Delete project {p}"):
                    pm.delete_project(p)
                    if st.session_state.active_project == p:
                        reset_project_state()
                    st.rerun()

        if st.session_state.active_project:
            st.markdown('<div class="sidebar-title">Versions</div>', unsafe_allow_html=True)
            versions = pm.list_versions(st.session_state.active_project)
            for v in reversed(versions):
                c1, c2 = st.columns([3, 1])
                btn_lbl = f"{v} {'(Active)' if v == st.session_state.active_version else ''}"
                if c1.button(btn_lbl, key=f"ver_{v}", use_container_width=True):
                    # Save current statuses before switching away
                    _persist_statuses(pm)
                    data, meta = pm.load_version(st.session_state.active_project, v)
                    st.session_state.active_version = v
                    st.session_state.analysis_output = data.get("analysis", "")
                    st.session_state.test_cases_output = data.get("test_cases", "")
                    st.session_state.case_statuses = data.get("statuses", {})
                    st.session_state.rejection_reasons = data.get("rejection_reasons", {})
                    st.session_state.script_content_output = data.get("script_content", "")
                    st.session_state.show_regen_only = False
                    st.session_state.show_history = False
                    st.rerun()
                
                with c2:
                    if st.button("Delete", key=f"del_{v}", help=f"Delete {v}"):
                        pm.delete_version(st.session_state.active_project, v)
                        if st.session_state.active_version == v:
                            rem_versions = pm.list_versions(st.session_state.active_project)
                            if rem_versions:
                                latest = rem_versions[-1]
                                data, meta = pm.load_version(st.session_state.active_project, latest)
                                st.session_state.active_version = latest
                                st.session_state.analysis_output = data.get("analysis", "")
                                st.session_state.test_cases_output = data.get("test_cases", "")
                                st.session_state.case_statuses = data.get("statuses", {})
                                st.session_state.rejection_reasons = data.get("rejection_reasons", {})
                                st.session_state.script_content_output = data.get("script_content", "")
                                st.session_state.show_regen_only = False
                                st.session_state.show_history = False
                            else:
                                st.session_state.active_version = None
                                st.session_state.test_cases_output = ""
                                st.session_state.rejection_reasons = {}
                                st.session_state.show_history = False
                        st.rerun()

    separated = split_test_cases(st.session_state.test_cases_output)
    acc = sum(1 for s in st.session_state.case_statuses.values() if s == "accepted")
    rej = sum(1 for s in st.session_state.case_statuses.values() if s == "rejected")
    pen = len(separated) - acc - rej
    
    st.markdown(
        f"""
        <div class="gts-topbar">
            <div><span class="gts-brand">{st.session_state.active_project or "Create a New Project"}</span></div>
            <div class="gts-spacer"></div>
            <span class="gts-chip gts-chip-acc">{acc} accepted</span>
            <span class="gts-chip gts-chip-rej">{rej} rejected</span>
            <span class="gts-chip gts-chip-pen">{pen} pending</span>
        </div>
        """, unsafe_allow_html=True
    )

    l_col, r_col = st.columns([6, 4])

    with l_col:
        st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
        with st.container():
            up_file = st.file_uploader("Upload BRD version", type=["pdf", "docx", "txt"])
            p1, p2 = st.columns(2)
            with p1:
                proj_name_input = st.text_input("Project Name", value=st.session_state.active_project or "", placeholder="Enter project title...")
            with p2:
                base_url = st.text_input("Base URL", value=st.session_state.base_url)
            c2, c3 = st.columns([1, 1])
            with c2:
                st.markdown('<div style="font-size:11px; margin-bottom:5px; color:#4d5566; font-weight:700; text-transform:uppercase; letter-spacing:0.06em;">Regeneration Scope</div>', unsafe_allow_html=True)
                st.session_state.regen_mode = st.radio("Scope", ["Diff only", "Full reset"], horizontal=True, label_visibility="collapsed")
            with c3:
                st.markdown('<div style="margin-top:22px"></div>', unsafe_allow_html=True)
                if st.button("Start Analysis & Generation", key="main_gen_btn", type="primary", use_container_width=True):
                    if not up_file:
                        st.error("Please upload a file first.")
                    elif not proj_name_input.strip():
                        st.error("Please provide a project name.")
                    else:
                        temp_p = save_uploaded_file(up_file)
                        f_hash = pm.get_file_hash(temp_p)
                        p_name = proj_name_input.strip()
                        existing_v = pm.find_version_by_hash(p_name, f_hash)
                        if existing_v:
                            st.warning(f"This exact file is already version {existing_v} of {p_name}!")
                        else:
                            with st.spinner("Analyzing requirements and generating scenarios..."):
                                pipeline = AutomationPipeline()
                                prev_gherkin = st.session_state.test_cases_output if st.session_state.regen_mode == "Diff only" else None
                                analysis, scenarios = pipeline.generate_test_cases_only(temp_p, previous_scenarios=prev_gherkin)
                                
                                new_statuses = {}
                                if st.session_state.regen_mode == "Diff only":
                                    new_statuses = migrate_statuses(st.session_state.test_cases_output, st.session_state.case_statuses, scenarios)

                                versions = pm.list_versions(p_name)
                                next_v = f"v{len(versions)+1}"
                                pm.save_version(p_name, next_v, {"analysis":analysis, "test_cases":scenarios, "statuses":new_statuses}, f_hash, up_file.name)
                                st.session_state.active_project = p_name
                                st.session_state.active_version = next_v
                                st.session_state.analysis_output = analysis
                                st.session_state.test_cases_output = scenarios
                                st.session_state.case_statuses = new_statuses
                                st.rerun()

        if separated:
            st.markdown('<div class="sidebar-title">Scenario Review Board</div>', unsafe_allow_html=True)
            ba1, ba2, ba3, ba4, ba5 = st.columns([1, 1, 1.5, 1.5, 1.5])
            if ba1.button("Accept All", key="bulk_acc", use_container_width=True):
                st.session_state.case_statuses = {str(i): "accepted" for i in range(1, len(separated)+1)}
                _persist_statuses(pm)
                st.rerun()
            if ba2.button("Reject All", key="bulk_rej", use_container_width=True):
                st.session_state.case_statuses = {str(i): "rejected" for i in range(1, len(separated)+1)}
                _persist_statuses(pm)
                st.rerun()
            if ba3.button("Regenerate Rejected", key="regen_rej", type="primary", use_container_width=True, disabled=(rej == 0)):
                rejected_cases_list = []
                rejected_indices = []
                result_cases = list(separated)  # Copy current list
                new_statuses = dict(st.session_state.case_statuses)  # Copy current statuses

                for i, tc in enumerate(separated, 1):
                    if st.session_state.case_statuses.get(str(i)) == "rejected":
                        rejected_cases_list.append(tc)
                        rejected_indices.append(i)

                # Collect rejection reasons for the rejected cases
                reasons_for_rejected = {}
                for idx in rejected_indices:
                    reason = st.session_state.rejection_reasons.get(str(idx), "")
                    if reason.strip():
                        reasons_for_rejected[str(idx)] = reason

                with st.spinner("Regenerating alternatives for rejected scenarios..."):
                    pipeline = AutomationPipeline()
                    new_cases_str = pipeline.regenerate_rejected(
                        st.session_state.analysis_output,
                        "\n\n".join(rejected_cases_list),
                        rejection_reasons=reasons_for_rejected if reasons_for_rejected else None,
                    )

                new_separated = split_test_cases(new_cases_str)

                def _ensure_replaces_tag(scenario_text: str, replaced_idx: int) -> str:
                    """Inject '(replaces SC-XXX)' into the first line of a
                    regenerated scenario if the LLM didn't include it."""
                    tag = f"(replaces SC-{replaced_idx:03d})"
                    if tag in scenario_text:
                        return scenario_text  # LLM already included it
                    # Also check for any generic replaces tag and replace with correct one
                    scenario_text = re.sub(
                        r"\(replaces SC-\d+\)", tag, scenario_text
                    )
                    if tag in scenario_text:
                        return scenario_text  # Fixed an incorrect reference
                    # No replaces tag at all — inject into the first line
                    lines = scenario_text.split("\n", 1)
                    id_match = re.search(r"\(ID:\s*SC-\d+\)", lines[0])
                    if id_match:
                        # Insert just before the (ID: ...) part
                        insert_pos = id_match.start()
                        lines[0] = lines[0][:insert_pos].rstrip() + f" {tag} " + lines[0][insert_pos:]
                    else:
                        # No ID tag either — just append to the title line
                        lines[0] = lines[0].rstrip() + f" {tag}"
                    return "\n".join(lines)

                # SOFT DELETE: Mark rejected items as replaced, and append new ones
                regen_iter = iter(new_separated)
                
                final_statuses = dict(st.session_state.case_statuses)
                final_reasons = dict(st.session_state.rejection_reasons)
                
                for orig_idx in rejected_indices:
                    final_statuses[str(orig_idx)] = "replaced"
                    
                    replacement = next(regen_iter, None)
                    if replacement:
                        replacement = _ensure_replaces_tag(replacement, orig_idx)
                        result_cases.append(replacement)
                        final_statuses[str(len(result_cases))] = "pending"
                
                # If there are extra replacements
                for extra in regen_iter:
                    last_rejected = rejected_indices[-1] if rejected_indices else 0
                    extra = _ensure_replaces_tag(extra, last_rejected)
                    result_cases.append(extra)
                    final_statuses[str(len(result_cases))] = "pending"

                st.session_state.test_cases_output = "\n\n".join(result_cases)
                st.session_state.case_statuses = final_statuses
                st.session_state.rejection_reasons = final_reasons

                p_name = st.session_state.active_project
                v_name = st.session_state.active_version
                if p_name and v_name:
                    data, meta = pm.load_version(p_name, v_name)
                    pm.save_version(p_name, v_name, {
                        "analysis": st.session_state.analysis_output,
                        "test_cases": st.session_state.test_cases_output,
                        "statuses": st.session_state.case_statuses,
                        "rejection_reasons": st.session_state.rejection_reasons,
                    }, meta.get("file_hash", ""), meta.get("source_name", ""))

                st.rerun()

            # "Show Regenerated Only" toggle button
            active_indices = [i for i, s in enumerate(separated, 1) if st.session_state.case_statuses.get(str(i)) != "replaced"]
            regen_count = sum(1 for i in active_indices if "[REGENERATED]" in separated[i-1])
            regen_btn_label = "Show All" if st.session_state.show_regen_only else f"Regenerated ({regen_count})"
            if ba4.button(regen_btn_label, key="toggle_regen", use_container_width=True, disabled=(regen_count == 0)):
                st.session_state.show_regen_only = not st.session_state.show_regen_only
                st.rerun()

            # "Show History" toggle button
            rep_count = sum(1 for s in st.session_state.case_statuses.values() if s == "replaced")
            hist_btn_label = "Hide History" if st.session_state.show_history else f"Include Replaced ({rep_count})"
            if ba5.button(hist_btn_label, key="toggle_hist", use_container_width=True, disabled=(rep_count == 0)):
                st.session_state.show_history = not st.session_state.show_history
                st.rerun()

            for i, s in enumerate(separated, 1):
                status = st.session_state.case_statuses.get(str(i), "pending")
                if status == "replaced" and not st.session_state.show_history:
                    continue
                if st.session_state.show_regen_only and "[REGENERATED]" not in s:
                    continue
                render_test_case_card(s, i)

    with r_col:
        st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
        active_indices = [i for i, s in enumerate(separated, 1) if st.session_state.case_statuses.get(str(i)) != "replaced"]
        replaced_count = len(separated) - len(active_indices)
        
        regen_total = sum(1 for i in active_indices if "[REGENERATED]" in separated[i-1])
        new_total = sum(1 for i in active_indices if "[NEW]" in separated[i-1])
        upd_total = sum(1 for i in active_indices if "[UPDATED]" in separated[i-1])
        unc_total = sum(1 for i in active_indices if "[UNCHANGED]" in separated[i-1])

        st.markdown('<div class="stats-panel">', unsafe_allow_html=True)
        st.markdown('<div class="stat-item"><span>Total Active Scenarios</span><span class="stat-val">'+str(len(active_indices))+'</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="stat-item"><span>New</span><span class="stat-val" style="color:#3fb950;">'+str(new_total)+'</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="stat-item"><span>Updated</span><span class="stat-val" style="color:#d29922;">'+str(upd_total)+'</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="stat-item"><span>Unchanged</span><span class="stat-val" style="color:#8b949e;">'+str(unc_total)+'</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="stat-item"><span>Regenerated</span><span class="stat-val" style="color:#b47aff;">'+str(regen_total)+'</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="stat-item"><span>Archived/Replaced</span><span class="stat-val" style="color:#6e7a94;">'+str(replaced_count)+'</span></div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        if st.button("Convert to Pytest Script", key="convert_btn", type="primary", use_container_width=True, disabled=acc==0):
            accepted_cases = []
            for i, tc in enumerate(separated, 1):
                if st.session_state.case_statuses.get(str(i)) == "accepted":
                    tc_synced = re.sub(r"\(ID:\s*[^\)]+\)", f"(ID: SC-{i:03d})", tc)
                    if tc_synced == tc and "(ID:" not in tc:
                        lines = tc.split("\n", 1)
                        if len(lines) > 0:
                            lines[0] = f"{lines[0]} (ID: SC-{i:03d})"
                        tc_synced = "\n".join(lines)
                    accepted_cases.append(tc_synced)

            with st.spinner("Converting accepted scenarios to executable scripts..."):
                pipeline = AutomationPipeline()
                content, path = pipeline.generate_script_only("\n\n".join(accepted_cases), base_url)
                st.session_state.script_content_output = content

                p_name = st.session_state.active_project
                v_name = st.session_state.active_version
                if p_name and v_name:
                    data, meta = pm.load_version(p_name, v_name)
                    pm.save_version(p_name, v_name, {
                        "analysis": st.session_state.analysis_output,
                        "test_cases": st.session_state.test_cases_output,
                        "statuses": st.session_state.case_statuses,
                        "rejection_reasons": st.session_state.rejection_reasons,
                        "script_content": st.session_state.script_content_output,
                    }, meta.get("file_hash", ""), meta.get("source_name", ""))

            st.rerun()

        if st.session_state.script_content_output:
            st.markdown('<div class="sidebar-title" style="margin-top:20px;">Generated Test Script</div>', unsafe_allow_html=True)
            st.code(st.session_state.script_content_output, language="python")

if __name__ == "__main__":
    render_app()