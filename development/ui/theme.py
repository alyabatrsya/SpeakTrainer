"""Visual shell: dark cockpit styling adapted for SpeakTrainer."""
from dash import dcc, html

ACCENT = "#22d3ee"
STYLE_CSS = r"""
:root { --accent: #22d3ee; --accent-deep: #0e7490; --panel: #0f1523; --panel-2: #0b101b; --line: rgba(34,211,238,0.12); }
* { box-sizing: border-box; }
html { color-scheme: dark; }
body {
    background-color: #070b14 !important; color: #e6eaf2 !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    margin: 0; padding: 0; overflow-x: hidden; color-scheme: dark;
}
body::before {
    content: ''; position: fixed; inset: 0;
    background-image: linear-gradient(rgba(34,211,238,0.025) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(34,211,238,0.025) 1px, transparent 1px);
    background-size: 56px 56px; pointer-events: none; z-index: 0;
}
.sidebar { background: linear-gradient(180deg,#0c1220 0%,#070a12 100%); border-right: 1px solid var(--line); height: 100vh; position: fixed; left: 0; top: 0; width: 258px; z-index: 100; box-shadow: 4px 0 24px rgba(0,0,0,0.55); display: flex; flex-direction: column; }
.sidebar-brand { padding: 24px 20px 20px; border-bottom: 1px solid var(--line); background: linear-gradient(135deg, rgba(34,211,238,0.09), rgba(14,116,144,0.04)); }
.sidebar-brand h2 { font-size: 1.22rem; font-weight: 800; margin: 0; color: #fff; display: flex; align-items: center; gap: 10px; letter-spacing: 0.3px; }
.sidebar-brand h2 i { color: var(--accent); font-size: 1.5rem; filter: drop-shadow(0 0 10px rgba(34,211,238,0.55)); }
.sidebar-brand .subtitle { color: #64748b; font-size: 0.66rem; margin-top: 6px; text-transform: uppercase; letter-spacing: 2.2px; font-weight: 600; }
.sidebar-section { padding: 18px 0 4px; }
.sidebar-section-title { color: #55657e; font-size: 0.65rem; text-transform: uppercase; letter-spacing: 2px; padding: 0 26px; margin-bottom: 8px; font-weight: 700; }
.sidebar-item, .sidebar-item:visited { padding: 11px 15px; margin: 2px 12px; border-radius: 9px; display: flex; align-items: center; color: #93a1b8 !important; font-size: 0.88rem; font-weight: 500; position: relative; text-decoration: none !important; transition: all .22s cubic-bezier(.4,0,.2,1); }
.sidebar-item i { font-size: 1.05rem; margin-right: 13px; width: 20px; text-align: center; }
.sidebar-item:hover { background: rgba(34,211,238,0.07); color: var(--accent) !important; transform: translateX(3px); }
.sidebar-item.active { background: linear-gradient(90deg, rgba(34,211,238,0.16), rgba(34,211,238,0.04)); color: var(--accent) !important; border-left: 3px solid var(--accent); font-weight: 650; }
.sidebar-item.active i { filter: drop-shadow(0 0 6px rgba(34,211,238,0.6)); }
.sidebar-foot { margin-top: auto; padding: 16px 20px 20px; border-top: 1px solid var(--line); color: #55657e; font-size: 0.7rem; line-height: 1.6; }
.sidebar-foot b { color: #93a1b8; font-weight: 600; }
.main-content { margin-left: 258px; padding: 28px 38px 60px; min-height: 100vh; position: relative; z-index: 1; max-width: 1500px; }
.page-header { display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; margin-bottom: 26px; padding-bottom: 18px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.page-title { font-size: 1.72rem; font-weight: 800; color: #fff; margin: 0; letter-spacing: -0.4px; }
.page-subtitle { color: #8b98ad; font-size: 0.87rem; margin-top: 4px; }
.status-badge { display: inline-flex; align-items: center; gap: 8px; padding: 6px 14px; background: rgba(0,255,168,0.07); border: 1px solid rgba(0,255,168,0.25); border-radius: 20px; color: #22e6a1; font-size: 0.76rem; font-weight: 650; }
.status-dot { width: 8px; height: 8px; background: #22e6a1; border-radius: 50%; animation: pulse 2.4s infinite; }
.status-badge.warn { background: rgba(255,196,0,0.08); border-color: rgba(255,196,0,0.3); color: #ffc400; }
.status-badge.warn .status-dot { background: #ffc400; }
@keyframes pulse { 0%,100% { opacity:1; box-shadow: 0 0 0 0 rgba(34,230,161,.6);} 50% { opacity:.65; box-shadow: 0 0 0 8px rgba(34,230,161,0);} }
.metric-card { background: linear-gradient(135deg,#111827 0%,#0b111d 100%); border: 1px solid var(--line); border-radius: 13px; padding: 20px 22px; position: relative; overflow: hidden; transition: all .28s ease; height: 100%; }
.metric-card::before { content:''; position:absolute; top:0; left:0; right:0; height:3px; background: linear-gradient(90deg, var(--accent-color, #22d3ee), transparent); opacity:.7; }
.metric-card:hover { transform: translateY(-2px); border-color: rgba(34,211,238,0.28); }
.metric-icon { width: 38px; height: 38px; border-radius: 9px; display: flex; align-items: center; justify-content: center; font-size: 1.15rem; margin-bottom: 13px; background: rgba(34,211,238,0.09); color: var(--accent-color, #22d3ee); }
.metric-label { color: #8b98ad; font-size: 0.68rem; text-transform: uppercase; letter-spacing: 1.5px; font-weight: 700; margin-bottom: 6px; }
.metric-value { font-size: 1.75rem; font-weight: 750; color: #fff; margin: 0; font-family: 'JetBrains Mono', monospace; line-height: 1.1; }
.metric-delta { font-size: 0.76rem; margin-top: 6px; color: #6f7e95; }
.section-card { background: linear-gradient(135deg,#111827 0%,#0a0f1a 100%); border: 1px solid var(--line); border-radius: 13px; padding: 22px 24px; margin-bottom: 18px; }
.section-title { color: #fff; font-size: 1.02rem; font-weight: 700; margin: 0 0 16px; padding-bottom: 13px; border-bottom: 1px solid var(--line); display: flex; align-items: center; gap: 10px; }
.section-title i { color: var(--accent); font-size: 1.05rem; }
.section-title .hint { margin-left: auto; font-size: 0.72rem; color: #64748b; font-weight: 500; letter-spacing: 0.2px; }
.upload-area { border: 2px dashed rgba(34,211,238,0.26); border-radius: 12px; padding: 34px 30px; text-align: center; background: rgba(34,211,238,0.025); cursor: pointer; transition: all .25s ease; }
.upload-area:hover { background: rgba(34,211,238,0.07); border-color: var(--accent); }
.upload-icon { font-size: 2.6rem; color: var(--accent); margin-bottom: 12px; filter: drop-shadow(0 0 10px rgba(34,211,238,0.4)); }
.btn { border-radius: 9px !important; font-weight: 650 !important; letter-spacing: .2px; transition: all .22s ease !important; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
.btn-primary { background: linear-gradient(135deg,#22d3ee,#0891b2) !important; border: none !important; color: #04121a !important; padding: 12px 24px !important; box-shadow: 0 4px 18px rgba(34,211,238,0.22); }
.btn-primary:hover { transform: translateY(-1px); box-shadow: 0 8px 26px rgba(34,211,238,0.35); color:#04121a !important; }
.btn-primary:disabled { opacity: .45; transform:none !important; box-shadow:none; }
.btn-secondary { background: transparent !important; border: 1px solid rgba(34,211,238,0.35) !important; color: var(--accent) !important; padding: 8px 16px !important; }
.btn-secondary:hover { background: rgba(34,211,238,0.09) !important; color: #67e8f9 !important; }
.btn-ghost { background: rgba(255,255,255,0.03) !important; border: 1px solid rgba(255,255,255,0.08) !important; color: #b6c2d4 !important; padding: 9px 16px !important; }
.btn-danger { background: rgba(255,68,68,0.1) !important; border: 1px solid rgba(255,68,68,0.35) !important; color: #ff8080 !important; }
.rec-banner { display:flex; align-items:center; gap:16px; padding: 16px 20px; border:1px solid var(--line); border-radius: 11px; background: rgba(34,211,238,0.03); }
.rec-dot { width: 12px; height: 12px; border-radius: 50%; background: #ff4d4d; box-shadow: 0 0 12px rgba(255,77,77,.7); }
.rec-time { font-family: 'JetBrains Mono', monospace; font-size: 1.3rem; color: #fff; }
.word-chip { display:inline-flex; align-items:center; gap:6px; padding: 7px 11px; margin: 4px 5px 4px 0; border-radius: 8px; cursor: pointer; font-size: 0.94rem; border: 1px solid transparent; transition: all .18s ease; user-select:none; }
.word-chip.ok { background: rgba(34,230,161,0.07); border-color: rgba(34,230,161,0.22); color: #c9f7e6; }
.word-chip.bad { background: rgba(255,77,77,0.11); border-color: rgba(255,77,77,0.4); color: #ffd0d0; }
.word-chip.todo { background: rgba(255,255,255,0.04); border-color: rgba(255,255,255,0.07); color: #9aa8bd; }
.word-chip:hover { transform: translateY(-1px); border-color: rgba(34,211,238,0.5); }
.word-chip .sc { font-family:'JetBrains Mono', monospace; font-size: .7rem; opacity:.75; }
.phone-row { display:grid; grid-template-columns: 70px 1fr 54px; gap: 12px; align-items:center; margin-bottom: 9px; }
.phone-name { font-family:'JetBrains Mono', monospace; font-size: .82rem; color:#c7d2e0; }
.phone-bar { height: 8px; background: rgba(255,255,255,0.05); border-radius: 4px; overflow: hidden; }
.phone-bar > div { height: 100%; border-radius: 4px; }
.phone-score { font-family:'JetBrains Mono', monospace; font-size: .78rem; color:#8b98ad; text-align:right; }
.table-dark { width: 100%; border-collapse: collapse; font-size: .85rem; }
.table-dark thead th { color: #7dd3fc; text-transform: uppercase; font-size: .68rem; letter-spacing: 1.2px; font-weight: 700; padding: 10px 10px; text-align: left; border-bottom: 1px solid rgba(34,211,238,0.18); }
.table-dark td { padding: 10px; color: #c7d2e0; border-bottom: 1px solid rgba(255,255,255,0.04); vertical-align: middle; }
.table-dark tbody tr:hover td { background: rgba(34,211,238,0.045); }
.tag { display:inline-block; padding: 2px 8px; border-radius: 5px; font-size: .68rem; font-weight: 700; letter-spacing:.4px; }
.tag.best { background: rgba(34,230,161,.12); color:#22e6a1; border:1px solid rgba(34,230,161,.3); }
.tag.base { background: rgba(148,163,184,.1); color:#94a3b8; border:1px solid rgba(148,163,184,.2); }
.alert-custom { background: rgba(34,211,238,0.06); border: 1px solid rgba(34,211,238,0.18); border-radius: 10px; padding: 13px 17px; color: #dbe4f0; display:flex; gap: 12px; align-items:flex-start; font-size:.87rem; line-height:1.5; margin-top: 12px; }
.alert-custom i { color: var(--accent); font-size: 1.15rem; margin-top:2px; }
.alert-danger { background: rgba(255,77,77,0.07); border-color: rgba(255,77,77,0.28); }
.alert-danger i { color:#ff8080; }
.empty-state { text-align:center; padding: 46px 20px; color:#64748b; }
.empty-state i { font-size: 3rem; color: rgba(34,211,238,0.25); display:block; margin-bottom:14px; }
.form-control, .dark-select, textarea { background:#0a101b !important; border:1px solid rgba(34,211,238,0.18) !important; color:#e6eaf2 !important; border-radius:8px !important; font-size:.9rem !important; }
.form-control:focus, .dark-select:focus, textarea:focus { border-color: var(--accent) !important; box-shadow: 0 0 0 3px rgba(34,211,238,0.12) !important; outline:none; }
.form-label { color:#8b98ad !important; font-size:.7rem !important; text-transform:uppercase; letter-spacing:1.3px; font-weight:700; margin-bottom:7px !important; }
.dark-select option { background:#111827; color:#e6eaf2; }
::-webkit-scrollbar { width:9px; height:9px; }
::-webkit-scrollbar-track { background:#070b14; }
::-webkit-scrollbar-thumb { background: rgba(34,211,238,0.22); border-radius:5px; }
::-webkit-scrollbar-thumb:hover { background: rgba(34,211,238,0.4); }
.dash-slider-container .dash-range-slider-input { background:#0a101b !important; color:#e6eaf2 !important; border:1px solid rgba(34,211,238,0.22) !important; border-radius:6px !important; font-family:'JetBrains Mono', monospace; }
.dash-slider-track { background: rgba(255,255,255,0.08) !important; }
.dash-slider-range { background: var(--accent) !important; opacity: .55; }
.dash-slider-thumb { background: var(--accent) !important; border: 2px solid #0a101b !important; box-shadow: 0 0 10px rgba(34,211,238,.5) !important; }
.dash-slider-mark-label { color: #64748b !important; font-size: .7rem; }
.dash-slider-tooltip { background:#111827 !important; color:#e6eaf2 !important; border:1px solid rgba(34,211,238,.3) !important; }
.kv { display:flex; justify-content:space-between; gap:16px; padding: 8px 0; border-bottom: 1px dashed rgba(255,255,255,0.06); font-size:.86rem; }
.kv span:first-child { color:#8b98ad; }
.kv span:last-child { color:#e6eaf2; font-family:'JetBrains Mono', monospace; font-size:.8rem; text-align:right; word-break: break-all; }
@media (max-width: 900px) {
  .sidebar { width: 72px; }
  .sidebar-brand h2 span, .sidebar-item span, .sidebar-section-title, .sidebar-brand .subtitle, .sidebar-foot { display:none; }
  .main-content { margin-left: 72px; padding: 20px; }
}
"""


def shell(children):
    return html.Div([
        dcc.Location(id="url"),
        html.Div([
            html.Div([
                html.H2([html.I(className="bi bi-soundwave"), html.Span("SpeakTrainer")]),
                html.Div("PRONUNCIATION LAB", className="subtitle"),
            ], className="sidebar-brand"),
            html.Div([
                html.Div("WORKSPACE", className="sidebar-section-title"),
                nav_item("nav-practice", "bi-mic-fill", "Practice", "/practice"),
                nav_item("nav-sessions", "bi-clock-history", "Sessions", "/sessions"),
            ], className="sidebar-section"),
            html.Div([
                html.Div("INSIGHTS", className="sidebar-section-title"),
                nav_item("nav-compare", "bi-bar-chart-line-fill", "Model Comparison", "/comparison"),
                nav_item("nav-tuning", "bi-sliders2", "Tuning", "/tuning"),
                nav_item("nav-dataset", "bi-database-fill-gear", "Dataset & Evaluation", "/dataset"),
            ], className="sidebar-section"),
            html.Div([
                html.Div("SYSTEM", className="sidebar-section-title"),
                nav_item("nav-settings", "bi-sliders2", "Settings", "/settings"),
                nav_item("nav-about", "bi-info-circle", "How it works", "/about"),
            ], className="sidebar-section"),
            html.Div([
                html.Div([html.B("Local inference"), html.Br(), "Whisper + Wav2Vec2 CTC, no cloud calls"]),
            ], className="sidebar-foot"),
        ], className="sidebar"),
        html.Div(id="page-content", children=children, className="main-content"),
    ])


def nav_item(item_id, icon, label, href):
    return dcc.Link([html.I(className=f"bi {icon}"), html.Span(label)], href=href, id=item_id, className="sidebar-item")


def header(title, subtitle, badge="System online", warn=False):
    return html.Div([
        html.Div([html.H1(title, className="page-title"), html.P(subtitle, className="page-subtitle")]),
        html.Div([html.Div(className="status-dot"), html.Span(badge)],
                 className="status-badge" + (" warn" if warn else "")),
    ], className="page-header")


def metric(label, value, icon, delta="", color=ACCENT):
    return html.Div([
        html.Div(html.I(className=f"bi {icon}"), className="metric-icon"),
        html.Div(label, className="metric-label"),
        html.Div(value, className="metric-value"),
        html.Div(delta, className="metric-delta"),
    ], className="metric-card", style={"--accent-color": color})


def section(title, icon, children, hint=""):
    head = [html.I(className=f"bi {icon}"), html.Span(title)]
    if hint:
        head.append(html.Span(hint, className="hint"))
    return html.Div([html.H2(head, className="section-title")] + (children if isinstance(children, list) else [children]),
                    className="section-card")