"""Practice page: record, verify, score, listen."""
from dash import dcc, html
import dash_bootstrap_components as dbc

from backend.config import DEFAULT_MODEL, DEFAULT_THRESHOLD, MODELS
from backend.evaluation import tuned_thresholds
from ui.theme import ACCENT, header, metric, section


def layout(settings: dict | None = None) -> html.Div:
    settings = settings or {}
    model = settings.get("model", DEFAULT_MODEL)
    tuned = tuned_thresholds()
    threshold = tuned.get(model, settings.get("threshold", DEFAULT_THRESHOLD))

    mic_panel = html.Div([
        html.Div([
            html.Div(className="rec-dot", id="rec-dot"),
            html.Div("Ready", id="rec-status", style={"color": "#e6eaf2", "fontWeight": "600"}),
            html.Div("00:00", id="rec-timer", className="rec-time", style={"marginLeft": "auto"}),
        ], className="rec-banner"),
        html.Div([
            html.Button([html.I(className="bi bi-mic-fill"), " Start recording"], id="rec-start", className="btn btn-primary", n_clicks=0),
            html.Button([html.I(className="bi bi-stop-fill"), " Stop"], id="rec-stop", className="btn btn-danger", n_clicks=0, disabled=True),
            html.Button([html.I(className="bi bi-arrow-counterclockwise"), " Clear"], id="rec-clear", className="btn btn-ghost", n_clicks=0),
            html.Span(id="mic-note", style={"color": "#64748b", "fontSize": "0.78rem", "marginLeft": "4px"}),
        ], style={"display": "flex", "gap": "10px", "marginTop": "14px", "flexWrap": "wrap", "alignItems": "center"}),
        dcc.Textarea(id="mic-result", style={"display": "none"}),
    ])

    upload = dcc.Upload(
        id="audio-upload",
        children=html.Div([
            html.I(className="bi bi-cloud-arrow-up upload-icon"),
            html.H4("Drop a recording here", style={"color": "#fff", "margin": "4px 0", "fontWeight": "650", "fontSize": "1rem"}),
            html.P("or click to browse", style={"color": "#8b98ad", "margin": "0", "fontSize": ".85rem"}),
            html.Div([html.I(className="bi bi-filetype-wav", style={"marginRight": "7px"}),
                      html.Span("WAV or FLAC, 16 kHz mono recommended")],
                     style={"color": "#64748b", "fontSize": ".78rem", "marginTop": "10px"}),
        ]),
        className="upload-area", multiple=False, accept=".wav,.flac,.ogg",
    )

    setup = html.Div([
        html.Div([
            html.Label("Acoustic model", className="form-label"),
            dcc.Dropdown(
                id="practice-model",
                options=[{"label": f"{m['label']} · {k}", "value": k} for k, m in MODELS.items()],
                value=model, clearable=False, className="dark-select",
                style={"color": "#111"},
            ),
        ], style={"marginBottom": "16px"}),
        html.Div([
            html.Label(["GOP threshold  ", html.Span(id="threshold-label",
                                                   style={"color": ACCENT, "fontFamily": "JetBrains Mono"})],
                       className="form-label"),
            dcc.Slider(id="practice-threshold", min=-2, max=8, step=0.2, value=threshold,
                       marks={-2: "-2", 2: "2", 4: "4", 8: "8"}, tooltip={"placement": "bottom"}),
            html.Div("Lower = stricter. Starts at the validation-tuned value for the chosen model.",
                     style={"color": "#64748b", "fontSize": ".75rem", "marginTop": "4px"}),
        ], style={"marginBottom": "18px"}),
        html.Div([
            html.Label("Transcriber", className="form-label"),
            dcc.Dropdown(id="practice-asr",
                         options=[{"label": "Whisper base (recommended)", "value": "base"},
                                  {"label": "Whisper tiny (fastest)", "value": "tiny"},
                                  {"label": "Whisper small (most accurate)", "value": "small"}],
                         value="base", clearable=False, className="dark-select"),
        ]),
    ])

    return html.Div([
        header("Pronunciation Lab", "Record a sentence, check the transcript, then score every word"),
        dbc.Row([
            dbc.Col(section("1 · Your voice", "mic-fill", [mic_panel,
                                                           html.Div("or", style={"textAlign": "center", "color": "#475569",
                                                                                 "fontSize": ".72rem", "margin": "14px 0"}),
                                                           upload,
                                                           html.Div(id="audio-status")]), md=7),
            dbc.Col(section("2 · Scoring setup", "sliders", setup), md=5),
        ]),
        dcc.Loading(html.Div(id="transcript-card"), type="circle", color=ACCENT),
        dcc.Loading(html.Div(id="result-card"), type="circle", color=ACCENT),
    ])