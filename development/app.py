"""SpeakTrainer: English pronunciation error detection dashboard."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path

import dash
import dash_bootstrap_components as dbc
import numpy as np
import plotly.graph_objects as go
from dash import ALL, Input, Output, State, callback_context, dcc, html, no_update

from backend.audio import decode_audio_bytes
from backend.config import DEFAULT_MODEL, DEFAULT_THRESHOLD, MODELS, RESULTS_DIR, ROOT
from backend.dataset import dataset_summary
from backend.evaluation import read_results, read_status, tuned_thresholds
from backend.g2p import phonemize_text
from backend.gop import score_utterance
from backend.history import get_assessment, list_assessments, save_assessment
from backend.tuning import read_status as read_tuning_status, read_tuning
from backend.tts import speech_file
from ui.pages import comparison, dataset, misc, practice, tuning as tuning_page
from ui.theme import STYLE_CSS, shell

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.DARKLY],
    suppress_callback_exceptions=True,
    title="SpeakTrainer · Pronunciation Lab",
    meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}],
)
server = app.server

app.index_string = """<!DOCTYPE html>
<html>
<head>
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.css">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>__STYLE__</style>
</head>
<body>
    {%app_entry%}
    <footer>{%config%}{%scripts%}{%renderer%}</footer>
</body>
</html>""".replace("__STYLE__", STYLE_CSS)

app.layout = html.Div([
    dcc.Store(id="settings-store", storage_type="local", data={"model": DEFAULT_MODEL, "threshold": DEFAULT_THRESHOLD, "asr": "base"}),
    dcc.Store(id="result-store", storage_type="session", data={}),
    dcc.Store(id="session-store", storage_type="session", data={}),
    dcc.Interval(id="eval-poll", interval=2000, n_intervals=0),
    html.Div(id="reload-dummy", style={"display": "none"}),
    shell(html.Div()),
])

PAGES = {
    "/practice": ("nav-practice", None),
    "/sessions": ("nav-sessions", None),
    "/comparison": ("nav-compare", None),
    "/dataset": ("nav-dataset", None),
    "/settings": ("nav-settings", None),
    "/about": ("nav-about", None),
}


def _settings(store):
    s = {"model": DEFAULT_MODEL, "threshold": DEFAULT_THRESHOLD, "asr": "base"}
    s.update(store or {})
    return s


# ---------------------------------------------------------------- routing
@app.callback(
    Output("page-content", "children"),
    Output("nav-practice", "className"), Output("nav-sessions", "className"),
    Output("nav-compare", "className"), Output("nav-tuning", "className"),
    Output("nav-dataset", "className"),
    Output("nav-settings", "className"), Output("nav-about", "className"),
    Input("url", "pathname"),
    State("settings-store", "data"),
)
def route(pathname, settings):
    path = pathname or "/"
    if path == "/":
        path = "/practice"
    settings = _settings(settings)
    nav_keys = ("nav-practice", "nav-sessions", "nav-compare", "nav-tuning",
                "nav-dataset", "nav-settings", "nav-about")
    classes = {k: "sidebar-item" for k in nav_keys}
    active = "nav-practice"

    try:
        if path == "/comparison":
            page, active = comparison.layout(read_results(), read_status()), "nav-compare"
        elif path == "/tuning":
            page, active = tuning_page.layout(read_tuning(), read_tuning_status()), "nav-tuning"
        elif path == "/dataset":
            page = dataset.layout(dataset_summary("train"), dataset_summary("test"),
                                  read_results(), read_status())
            active = "nav-dataset"
        elif path.startswith("/sessions/"):
            try:
                sid = int(path.rsplit("/", 1)[-1])
            except ValueError:
                sid = 0
            page = misc.session_detail_layout(get_assessment(sid) if sid else None, sid)
            active = "nav-sessions"
        elif path == "/sessions":
            page, active = misc.sessions_layout(list_assessments()), "nav-sessions"
        elif path == "/settings":
            page, active = misc.settings_layout(settings), "nav-settings"
        elif path == "/about":
            page, active = misc.about_layout(), "nav-about"
        else:
            page, active = practice.layout(settings), "nav-practice"
    except Exception as exc:
        traceback.print_exc()
        page = html.Div([html.H1("Something broke while drawing this page", className="page-title"),
                         html.Pre(str(exc), style={"color": "#ff8080", "whiteSpace": "pre-wrap"})])

    classes[active] = "sidebar-item active"
    return (page, classes["nav-practice"], classes["nav-sessions"], classes["nav-compare"],
            classes["nav-tuning"], classes["nav-dataset"], classes["nav-settings"], classes["nav-about"])


# ---------------------------------------------------------------- settings
@app.callback(
    Output("settings-store", "data"),
    Output("settings-msg", "children"),
    Input("save-settings", "n_clicks"),
    State("settings-model", "value"), State("settings-threshold", "value"),
    State("settings-asr", "value"),
    prevent_initial_call=True,
)
def save_settings(n_clicks, model, threshold, asr):
    if not n_clicks:
        return no_update, no_update
    data = {"model": model or DEFAULT_MODEL, "threshold": threshold if threshold is not None else DEFAULT_THRESHOLD,
            "asr": asr or "base"}
    msg = html.Div([html.I(className="bi bi-check-circle-fill"), html.Span("Saved. New sessions use these defaults.")],
                   className="alert-custom")
    return data, msg


@app.callback(
    Output("practice-threshold", "value"),
    Input("practice-model", "value"),
    prevent_initial_call=True,
)
def sync_threshold(model):
    return tuned_thresholds().get(model, DEFAULT_THRESHOLD)


@app.callback(
    Output("threshold-label", "children"),
    Input("practice-threshold", "value"),
)
def show_threshold(value):
    return f"{value:.1f}" if value is not None else ""


# ---------------------------------------------------------------- audio ingest
def _waveform_figure(audio: np.ndarray) -> go.Figure:
    n = 600
    if len(audio) > n:
        idx = np.linspace(0, len(audio) - 1, n).astype(int)
        env = np.abs(audio[idx])
    else:
        env = np.abs(audio)
    fig = go.Figure(go.Scatter(x=np.arange(len(env)) / 16000 * (len(audio) / max(len(env), 1)),
                               y=env, fill="tozeroy", line=dict(color="#22d3ee", width=1),
                               fillcolor="rgba(34,211,238,0.14)"))
    fig.update_layout(height=90, margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      xaxis=dict(visible=False), yaxis=dict(visible=False, range=[0, max(float(env.max()), 0.05) * 1.15]))
    return fig


def _ingest(data_url: str, filename: str, asr: str, settings: dict) -> tuple:
    from backend.asr import transcribe

    try:
        if not data_url:
            return no_update, no_update, no_update
        header, _, payload = data_url.partition(",")
        raw = base64.b64decode(payload)

        # Report the original format, then normalise to 16 kHz mono.
        import io

        import soundfile as sf

        try:
            info = sf.info(io.BytesIO(raw))
            source_format = f"{info.samplerate} Hz, {info.channels} channel(s)"
            converted = info.samplerate != 16000 or info.channels != 1
        except Exception:
            source_format, converted = "unknown", False

        audio = decode_audio_bytes(raw)
        out = transcribe(audio, asr)
        if not out["words"]:
            msg = html.Div([html.I(className="bi bi-exclamation-triangle-fill"),
                            html.Span("I could not hear any words in that clip. Try again a little closer to the mic.")],
                           className="alert-custom alert-danger")
            return no_update, msg, no_update

        words = [{"word": w["word"].lower().strip(".,!?"), "start": w["start"], "end": w["end"]}
                 for w in out["words"]]
        text = " ".join(w["word"] for w in words)

        # Keep a playable copy so the user can hear what was scored.
        rec_dir = ROOT / "assets" / "uploads"
        rec_dir.mkdir(parents=True, exist_ok=True)
        rec_name = hashlib.sha1(raw).hexdigest()[:12] + ".wav"
        (rec_dir / rec_name).write_bytes(raw)
        audio_url = f"/assets/uploads/{rec_name}"

        store = {
            "audio_b64": base64.b64encode(raw).decode(),
            "filename": filename or "recording.wav",
            "whisper_text": text,
            "words": words,
            "transcribe_s": out["elapsed_s"],
            "asr": out["model"],
            "duration": round(len(audio) / 16000, 2),
            "audio_url": audio_url,
        }
        card = html.Div([
            html.H2([html.I(className="bi bi-chat-left-text"), html.Span("3 · Check the transcript"),
                     html.Span(f"{out['elapsed_s']}s · {out['model']} · {len(words)} words", className="hint")],
                    className="section-title"),
            html.Audio(src=audio_url, controls=True, style={"width": "100%", "height": "34px", "marginTop": "6px"}),
            dcc.Graph(figure=_waveform_figure(audio), config={"displayModeBar": False}),
            html.Label("Whisper heard this. Fix any word before scoring; the phonemes are rebuilt from this text.",
                       className="form-label", style={"marginTop": "14px"}),
            dbc.Textarea(id="transcript-text", value=text, rows=2,
                         style={"background": "#0a101b", "color": "#e6eaf2", "border": "1px solid rgba(34,211,238,0.2)"}),
            html.Div([
                html.Button([html.I(className="bi bi-check2-circle"), " Confirm & score"], id="score-btn",
                            className="btn btn-primary", n_clicks=0),
                html.Span(f"{store['duration']}s of audio", style={"color": "#64748b", "fontSize": ".8rem",
                                                                   "alignSelf": "center"}),
            ], style={"display": "flex", "gap": "14px", "marginTop": "14px", "alignItems": "center"}),
        ], className="section-card")
        conversion_note = (f"Converted from {source_format} to 16 kHz mono."
                           if converted else "Already 16 kHz mono.")
        status = html.Div([html.I(className="bi bi-soundwave"),
                           html.Span(f"{store['duration']}s captured ({source_format}), "
                                     f"{len(words)} words recognised. {conversion_note}")],
                          className="alert-custom")
        return store, card, status
    except Exception as exc:
        traceback.print_exc()
        msg = html.Div([html.I(className="bi bi-exclamation-triangle-fill"), html.Span(str(exc))],
                       className="alert-custom alert-danger")
        return no_update, msg, no_update


@app.callback(
    Output("session-store", "data", allow_duplicate=True),
    Output("transcript-card", "children", allow_duplicate=True),
    Output("audio-status", "children", allow_duplicate=True),
    Input("audio-upload", "contents"),
    State("audio-upload", "filename"),
    State("practice-asr", "value"),
    State("settings-store", "data"),
    prevent_initial_call=True,
)
def on_upload(contents, filename, asr, settings):
    return _ingest(contents, filename, asr or "base", _settings(settings))


@app.callback(
    Output("session-store", "data"),
    Output("transcript-card", "children"),
    Output("audio-status", "children"),
    Input("mic-result", "value"),
    State("practice-asr", "value"),
    State("settings-store", "data"),
    prevent_initial_call=True,
)
def on_mic(data_url, asr, settings):
    if not data_url:
        return no_update, no_update, no_update
    return _ingest(data_url, "microphone.wav", asr or "base", _settings(settings))


# ---------------------------------------------------------------- scoring
@app.callback(
    Output("result-card", "children"),
    Output("result-store", "data"),
    Input("score-btn", "n_clicks"),
    State("transcript-text", "value"),
    State("session-store", "data"),
    State("practice-model", "value"),
    State("practice-threshold", "value"),
    prevent_initial_call=True,
)
def score(n_clicks, transcript, session, model, threshold):
    if not n_clicks or not session or not session.get("audio_b64"):
        return no_update, no_update
    text = (transcript or "").strip()
    if not text:
        return html.Div("The transcript is empty.", className="alert-custom alert-danger"), no_update

    try:
        audio = decode_audio_bytes(base64.b64decode(session["audio_b64"]))
        words = phonemize_text(text)
        # Attach Whisper timestamps where the words still line up.
        timings = session.get("words") or []
        for i, w in enumerate(words):
            if i < len(timings):
                w["start"], w["end"] = timings[i].get("start"), timings[i].get("end")

        model = model or DEFAULT_MODEL
        threshold = DEFAULT_THRESHOLD if threshold is None else float(threshold)
        result = score_utterance(audio, words, model, threshold)
        result["transcript"] = text
        if result.get("error"):
            return html.Div([html.I(className="bi bi-exclamation-triangle-fill"), html.Span(result["error"])],
                            className="alert-custom alert-danger"), result

        save_assessment(result, text, source="mic", audio_url=session.get("audio_url"))
        return render_result(result, transcript), result
    except Exception as exc:
        traceback.print_exc()
        return html.Div([html.I(className="bi bi-exclamation-triangle-fill"), html.Span(f"Scoring failed: {exc}")],
                        className="alert-custom alert-danger"), no_update


def render_result(result: dict, transcript: str) -> html.Div:
    words = result.get("words") or []
    clarity = result.get("clarity") or 0
    flagged = [w for w in words if w and w.get("status") == "scored" and not w["correct"]]
    color = "#22e6a1" if clarity >= 70 else "#ffc400" if clarity >= 50 else "#ff8080"

    chips = []
    for w in words:
        if not w:
            continue
        if w.get("status") != "scored":
            chips.append(html.Span([html.Span(w["text"])], className="word-chip todo",
                                   title="Not in CMUdict, skipped"))
            continue
        cls = "ok" if w["correct"] else "bad"
        chips.append(html.Span([html.Span(w["text"]), html.Span(str(round(w["gop"], 1)), className="sc")],
                               id={"type": "word-chip", "index": w["index"]}, className=f"word-chip {cls}",
                               n_clicks=0))

    return html.Div([
        html.H2([html.I(className="bi bi-clipboard-check"), html.Span("4 · Result"),
                 html.Span(f"{result.get('elapsed_s')}s scoring · {result.get('model')}", className="hint")],
                className="section-title"),
        html.Div([
            html.Div([
                html.Div(f"{clarity:.0f}", style={"fontSize": "2.8rem", "fontWeight": "800", "color": color,
                                                  "fontFamily": "JetBrains Mono", "lineHeight": "1"}),
                html.Div("clarity", className="metric-label", style={"marginTop": "4px"}),
            ], style={"minWidth": "110px"}),
            html.Div([
                html.Div(f"{len(flagged)} of {result.get('n_scored')} words flagged",
                         style={"fontSize": "1.05rem", "fontWeight": "600", "color": "#e6eaf2"}),
                html.Div(f"mean GOP {result.get('mean_gop')} · threshold {result.get('threshold')}",
                         style={"color": "#8b98ad", "fontSize": ".82rem", "marginTop": "4px"}),
                html.Div("Tap a word to see which phoneme slipped and hear the correct form.",
                         style={"color": "#64748b", "fontSize": ".78rem", "marginTop": "6px"}),
            ], style={"flex": "1"}),
        ], style={"display": "flex", "gap": "22px", "alignItems": "center", "marginBottom": "18px"}),
        html.Div(chips),
        dcc.Graph(figure=_gop_figure(result), config={"displayModeBar": False},
                  style={"marginTop": "10px"}),
        html.Div(id="word-detail", style={"marginTop": "6px"}),
    ], className="section-card")


def _gop_figure(result: dict) -> go.Figure:
    scored = [w for w in result.get("words", []) if w and w.get("status") == "scored"]
    fig = go.Figure(go.Bar(
        x=[w["text"] for w in scored],
        y=[w["gop"] for w in scored],
        marker_color=["#ff5c5c" if not w["correct"] else "#22e6a1" for w in scored],
        text=[f"{w['gop']:.1f}" for w in scored], textposition="outside",
        textfont=dict(size=9, color="#8b98ad"),
    ))
    fig.add_hline(y=result.get("threshold", -2.5), line_dash="dot", line_color="#ffc400",
                  annotation_text="threshold", annotation_font_color="#ffc400")
    fig.update_layout(height=230, margin=dict(l=40, r=10, t=24, b=40), showlegend=False,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#8b98ad", size=10),
                      yaxis=dict(gridcolor="rgba(255,255,255,0.05)", title="word GOP", range=[-9, 2]),
                      xaxis=dict(gridcolor="rgba(255,255,255,0.03)"))
    return fig


@app.callback(
    Output("word-detail", "children"),
    Input({"type": "word-chip", "index": ALL}, "n_clicks"),
    State("result-store", "data"),
    prevent_initial_call=True,
)
def show_word(clicks, result):
    if not clicks or not result or not any(clicks):
        return no_update
    trigger = callback_context.triggered[0]["prop_id"].split(".")[0]
    idx = json.loads(trigger)["index"]
    words = result.get("words") or []
    if idx >= len(words) or not words[idx]:
        return no_update
    word = words[idx]

    rows = []
    for ph in word.get("phonemes", []):
        c = "#22e6a1" if ph["clarity"] >= 60 else "#ffc400" if ph["clarity"] >= 40 else "#ff5c5c"
        rows.append(html.Div([
            html.Div(ph["phone"], className="phone-name"),
            html.Div(html.Div(style={"width": f"{max(3, ph['clarity'])}%", "background": c}), className="phone-bar"),
            html.Div(str(round(ph["gop"], 2)), className="phone-score"),
        ], className="phone-row"))

    tts_path = speech_file(word["text"]) if not word.get("correct") else None
    audio = html.Div([
        html.Div("Hear the target pronunciation", className="metric-label", style={"marginBottom": "6px"}),
        html.Audio(src=f"/assets/tts/{tts_path.name}", controls=True, style={"width": "100%", "height": "36px"})
        if tts_path else
        html.Div("Correctly pronounced, no example needed." if word.get("correct")
                 else "Audio unavailable for this word.", style={"color": "#64748b", "fontSize": ".8rem"}),
    ], style={"marginTop": "14px"})

    return html.Div([
        html.H3([html.I(className=f"bi {'check-circle' if word['correct'] else 'x-circle'}"),
                 html.Span(f" {word['text']} "),
                 html.Span(f"GOP {word['gop']}", style={"fontFamily": "JetBrains Mono", "fontSize": ".85rem",
                                                        "color": "#8b98ad", "fontWeight": "400"})],
                style={"fontSize": "1.05rem", "color": "#fff", "marginBottom": "12px"}),
        html.Div(rows) if rows else html.Div("Character-level model: no phoneme breakdown.",
                                             style={"color": "#64748b", "fontSize": ".82rem"}),
        audio,
    ], className="section-card", style={"marginTop": "10px", "background": "#0c1220"})


# ---------------------------------------------------------------- evaluation runs
def _launch_eval(n_val: int, n_test: int) -> None:
    cmd = [sys.executable, "-m", "eval.run_evaluation", "--val", str(n_val), "--test", str(n_test), "--asr", "10"]
    log_path = ROOT / "data" / "logs" / "eval.log"
    log = open(log_path, "ab")
    subprocess.Popen(cmd, cwd=str(ROOT), stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)


def _status_component(status: dict) -> html.Div:
    state = status.get("state", "idle")
    if state == "running":
        return html.Div([html.I(className="bi bi-arrow-repeat"),
                         html.Span(status.get("stage", "working") + " …")], className="alert-custom")
    if state == "complete":
        return html.Div([html.I(className="bi bi-check-circle-fill"),
                         html.Span(f"Finished in {status.get('elapsed_s', 0)}s."),
                         html.Button([html.I(className="bi bi-arrow-clockwise"), " Show results"],
                                     id="reload-page", className="btn btn-secondary",
                                     style={"marginLeft": "auto"})],
                        className="alert-custom", style={"alignItems": "center"})
    if state == "failed":
        return html.Div([html.I(className="bi bi-exclamation-triangle-fill"),
                         html.Span(status.get("message", "Evaluation failed."))], className="alert-custom alert-danger")
    return html.Div()


def _normalise_numbers(n_val, n_test):
    return int(n_val or 100), int(n_test or 100)


@app.callback(
    Output("eval-status", "children"),
    Input("eval-poll", "n_intervals"),
    Input("run-eval", "n_clicks"),
    State("eval-n-val", "value"),
    State("eval-n-test", "value"),
    prevent_initial_call=False,
)
def eval_status_compare(n, clicks, n_val, n_test):
    triggered = callback_context.triggered[0]["prop_id"].split(".")[0] if callback_context.triggered else ""
    if triggered == "run-eval" and clicks:
        _launch_eval(*_normalise_numbers(n_val, n_test))
        return html.Div([html.I(className="bi bi-arrow-repeat"),
                         html.Span("Evaluation started in the background. This can take several minutes on CPU.")],
                        className="alert-custom")
    return _status_component(read_status())


@app.callback(
    Output("eval-status-dataset", "children"),
    Input("eval-poll", "n_intervals"),
    Input("run-eval-dataset", "n_clicks"),
    State("eval-n-val", "value"),
    State("eval-n-test", "value"),
    prevent_initial_call=False,
)
def eval_status_dataset(n, clicks, n_val, n_test):
    triggered = callback_context.triggered[0]["prop_id"].split(".")[0] if callback_context.triggered else ""
    if triggered == "run-eval-dataset" and clicks:
        _launch_eval(*_normalise_numbers(n_val, n_test))
        return html.Div([html.I(className="bi bi-arrow-repeat"),
                         html.Span("Evaluation started in the background. This can take several minutes on CPU.")],
                        className="alert-custom")
    return _status_component(read_status())


app.clientside_callback(
    "function(n){ if(n){ window.location.reload(); } return ''; }",
    Output("reload-dummy", "children"),
    Input("reload-page", "n_clicks"),
    prevent_initial_call=True,
)

app.clientside_callback(
    "function(n){ if(n){ window.location.reload(); } return ''; }",
    Output("reload-dummy", "children", allow_duplicate=True),
    Input("reload-tune", "n_clicks"),
    prevent_initial_call=True,
)


@app.callback(
    Output("feature-block", "style"),
    Output("asr-block", "style"),
    Input("compare-view", "value"),
)
def switch_compare_view(view):
    if view == "asr":
        return {"display": "none"}, {}
    return {}, {"display": "none"}


def _launch_tuning() -> None:
    cmd = [sys.executable, "-m", "eval.run_tuning", "--n", "100"]
    log = open(ROOT / "data" / "logs" / "tuning.log", "ab")
    subprocess.Popen(cmd, cwd=str(ROOT), stdout=log, stderr=log,
                     creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)


@app.callback(
    Output("tuning-status", "children"),
    Input("eval-poll", "n_intervals"),
    Input("run-tuning", "n_clicks"),
    prevent_initial_call=False,
)
def tuning_status(n, clicks):
    triggered = callback_context.triggered[0]["prop_id"].split(".")[0] if callback_context.triggered else ""
    if triggered == "run-tuning" and clicks:
        _launch_tuning()
        return html.Div([html.I(className="bi bi-arrow-repeat"),
                         html.Span("Tuning started. Ten configurations, about five minutes on CPU.")],
                        className="alert-custom")
    status = read_tuning_status()
    if status.get("state") == "running":
        return html.Div([html.I(className="bi bi-arrow-repeat"),
                         html.Span(status.get("stage", "working") + " …")], className="alert-custom")
    if status.get("state") == "complete":
        return html.Div([html.I(className="bi bi-check-circle-fill"),
                         html.Span(f"Finished in {status.get('elapsed_s', 0)}s."),
                         html.Button([html.I(className="bi bi-arrow-clockwise"), " Show results"],
                                     id="reload-tune", className="btn btn-secondary",
                                     style={"marginLeft": "auto"})],
                        className="alert-custom", style={"alignItems": "center"})
    if status.get("state") == "failed":
        return html.Div([html.I(className="bi bi-exclamation-triangle-fill"),
                         html.Span(status.get("message", "Tuning failed."))],
                        className="alert-custom alert-danger")
    return html.Div()


def _warm_up() -> None:
    """Load the default acoustic model and transcriber so the first score is fast."""
    try:
        from backend.models import get_model

        get_model(DEFAULT_MODEL)
        print("[WARMUP] acoustic model ready", flush=True)
    except Exception as exc:
        print(f"[WARMUP] model failed: {exc}", flush=True)
    try:
        from backend.asr import get_whisper

        get_whisper("base")
        print("[WARMUP] whisper base ready", flush=True)
    except Exception as exc:
        print(f"[WARMUP] whisper failed: {exc}", flush=True)


if __name__ == "__main__":
    import threading

    print("[SERVER] SpeakTrainer on http://127.0.0.1:8051", flush=True)
    threading.Thread(target=_warm_up, daemon=True).start()
    app.run(host="127.0.0.1", port=8051, debug=False, threaded=True)