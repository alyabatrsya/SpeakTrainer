"""Sessions, settings and explainer pages."""
from __future__ import annotations

from dash import dcc, html
import dash_bootstrap_components as dbc

from backend.config import DEFAULT_MODEL, DEFAULT_THRESHOLD, MODELS, ROOT
from ui.theme import ACCENT, header, section


def sessions_layout(rows: list[dict]) -> html.Div:
    head = header("Sessions", "Everything you have scored on this machine")
    if not rows:
        return html.Div([head, section("No sessions yet", "clock-history", html.Div([
            html.I(className="bi bi-mic-mute"),
            html.P("Record something in the lab and it will show up here.", style={"margin": 0})
        ], className="empty-state"))])

    body = []
    for r in rows:
        clarity = r.get("clarity") or 0
        color = "#22e6a1" if clarity >= 70 else "#ffc400" if clarity >= 50 else "#ff8080"
        body.append(html.Tr([
            html.Td(dcc.Link(f"#{r['id']}", href=f"/sessions/{r['id']}",
                             style={"color": ACCENT, "fontFamily": "JetBrains Mono", "fontWeight": "600"})),
            html.Td(r["created_at"].replace("T", " ")[:16]),
            html.Td(r["transcript"][:70] + ("…" if len(r["transcript"]) > 70 else "")),
            html.Td(html.Span(f"{clarity:.0f}", style={"color": color, "fontWeight": "700",
                                                       "fontFamily": "JetBrains Mono"})),
            html.Td(f"{r['n_incorrect']}/{r['n_words']} flagged"),
            html.Td(r["model"]),
            html.Td(f"{r['elapsed_s']:.2f}s" if r.get("elapsed_s") else "—"),
            html.Td(dcc.Link("open", href=f"/sessions/{r['id']}", className="btn btn-secondary",
                             style={"padding": "4px 10px", "fontSize": ".75rem"})),
        ]))
    return html.Div([
        head,
        section(f"{len(rows)} recent sessions", "clock-history", html.Table([
            html.Thead(html.Tr([html.Th("#"), html.Th("When (UTC)"), html.Th("Transcript"), html.Th("Clarity"),
                                html.Th("Flags"), html.Th("Model"), html.Th("Time"), html.Th("")])),
            html.Tbody(body)], className="table-dark")),
        html.Div("Open a session to see its word highlighting, phoneme scores and pronunciation audio.",
                 style={"color": "#64748b", "fontSize": ".78rem", "marginTop": "10px"}),
    ])


def session_detail_layout(row: dict | None, session_id: int) -> html.Div:
    from backend.tts import speech_file

    if not row:
        return html.Div([header(f"Session #{session_id}", "Not found"),
                         html.Div("No session with that number.", className="alert-custom alert-danger")])

    payload = row.get("payload") or {}
    words = payload.get("words") or []
    audio_url = payload.get("audio_url")
    clarity = row.get("clarity") or 0
    color = "#22e6a1" if clarity >= 70 else "#ffc400" if clarity >= 50 else "#ff8080"
    scored = [w for w in words if w and w.get("status") == "scored"]
    flagged = [w for w in scored if not w.get("correct")]

    chips = []
    for w in words:
        if not w:
            continue
        if w.get("status") != "scored":
            chips.append(html.Span([html.Span(w.get("text", ""))], className="word-chip todo",
                                   title="Not scored"))
            continue
        chips.append(html.Span([html.Span(w["text"]), html.Span(f"{w['gop']:.1f}", className="sc")],
                               className="word-chip " + ("ok" if w.get("correct") else "bad")))

    word_rows = []
    for w in flagged:
        phones = html.Span(", ".join(f"{p['phone']} {p['gop']:.1f}" for p in w.get("phonemes", [])))
        tts = speech_file(w["text"]) if w.get("text") else None
        word_rows.append(html.Tr([
            html.Td(html.Strong(w["text"])),
            html.Td(f"{w['gop']:.2f}"),
            html.Td(phones, style={"fontFamily": "JetBrains Mono", "fontSize": ".75rem", "color": "#8b98ad"}),
            html.Td(html.Audio(src=f"/assets/tts/{tts.name}", controls=True,
                               style={"height": "30px", "width": "150px"}) if tts else "—"),
        ]))

    return html.Div([
        header(f"Session #{session_id}", f"{row['created_at'].replace('T', ' ')[:16]} UTC · {row['model']}"),
        html.Div([dcc.Link([html.I(className="bi bi-arrow-left"), " Back to sessions"], href="/sessions",
                           className="btn btn-ghost", style={"marginBottom": "14px", "display": "inline-flex"})]),
        html.Div([
            html.Div([
                html.Div(f"{clarity:.0f}", style={"fontSize": "2.8rem", "fontWeight": "800", "color": color,
                                                  "fontFamily": "JetBrains Mono", "lineHeight": "1"}),
                html.Div("clarity", className="metric-label", style={"marginTop": "4px"}),
            ], style={"minWidth": "110px"}),
            html.Div([
                html.Div(row["transcript"], style={"fontSize": "1rem", "color": "#e6eaf2"}),
                html.Div(f"{row['n_incorrect']} of {row['n_words']} words flagged · threshold {row['threshold']} · "
                         f"{row['elapsed_s']:.1f}s", style={"color": "#8b98ad", "fontSize": ".82rem",
                                                            "marginTop": "5px"}),
            ], style={"flex": "1"}),
        ], style={"display": "flex", "gap": "22px", "alignItems": "center", "marginBottom": "16px"}),
        html.Audio(src=audio_url, controls=True, style={"width": "100%", "height": "34px", "marginBottom": "14px"})
        if audio_url else
        html.Div("This session was saved before audio playback was added.", className="alert-custom",
                 style={"marginBottom": "14px"}),
        html.Div(chips),
        section("Flagged words", "exclamation-triangle", html.Table([
            html.Thead(html.Tr([html.Th("Word"), html.Th("GOP"), html.Th("Phones"), html.Th("Pronunciation")])),
            html.Tbody(word_rows or [html.Tr([html.Td("No words were flagged in this session.")])]),
        ], className="table-dark")),
    ])


def settings_layout(settings: dict) -> html.Div:
    head = header("Settings", "Defaults used by every new practice session")
    model_opts = [{"label": m["label"], "value": k} for k, m in MODELS.items()]

    return html.Div([
        head,
        dbc.Row([
            dbc.Col(section("Scoring defaults", "sliders2", [
                html.Label("Acoustic model", className="form-label"),
                html.Div([
                    dbc.RadioItems(
                        id="settings-model",
                        options=[{"label": html.Span([html.Strong(m["label"]),
                                                      html.Div(m["note"], style={"color": "#64748b",
                                                                                 "fontSize": ".73rem"})]),
                                  "value": k} for k, m in MODELS.items()],
                        value=settings.get("model", DEFAULT_MODEL),
                        style={"display": "grid", "gap": "10px"},
                    )
                ]),
                html.Label("Default GOP threshold", className="form-label", style={"marginTop": "20px"}),
                dcc_slider(settings.get("threshold", DEFAULT_THRESHOLD)),
                html.Label("Default transcriber", className="form-label", style={"marginTop": "20px"}),
                dcc_dropdown(settings.get("asr", "base")),
                html.Button([html.I(className="bi bi-check-lg"), " Save settings"], id="save-settings",
                            className="btn btn-primary", style={"marginTop": "20px"}),
                html.Div(id="settings-msg"),
            ]), md=6),
            dbc.Col(section("Environment", "motherboard", [
                kv("Project root", str(ROOT)),
                kv("Dataset path", str(ROOT.parent / "DATASETS")),
                kv("Results", str(ROOT / "data" / "results")),
                kv("Synthesis", "gTTS (cached in assets/tts)"),
                html.Div("Model weights download once from Hugging Face and are cached locally. "
                         "No audio leaves the machine.",
                         style={"color": "#64748b", "fontSize": ".76rem", "marginTop": "14px"}),
            ]), md=6),
        ], className="g-3"),
    ])


def kv(k, v):
    return html.Div([html.Span(k), html.Span(v)], className="kv")


def dcc_slider(value):
    from dash import dcc
    return dcc.Slider(id="settings-threshold", min=-2, max=8, step=0.2, value=value,
                      marks={-2: "-2", 2: "2", 4: "4", 8: "8"}, tooltip={"placement": "bottom"})


def dcc_dropdown(value):
    from dash import dcc
    return dcc.Dropdown(id="settings-asr",
                        options=[{"label": "Whisper base", "value": "base"},
                                 {"label": "Whisper tiny", "value": "tiny"},
                                 {"label": "Whisper small", "value": "small"}],
                        value=value, clearable=False, className="dark-select")


def about_layout() -> html.Div:
    step = lambda n, title, text: html.Div([
        html.Div(str(n), style={"width": "30px", "height": "30px", "borderRadius": "50%", "flexShrink": 0,
                                "background": "linear-gradient(135deg,#22d3ee,#0891b2)", "color": "#04121a",
                                "display": "flex", "alignItems": "center", "justifyContent": "center",
                                "fontWeight": "800", "fontSize": ".85rem"}),
        html.Div([html.Div(title, style={"fontWeight": "650", "color": "#e6eaf2"}),
                  html.Div(text, style={"color": "#8b98ad", "fontSize": ".82rem", "lineHeight": "1.55"})]),
    ], style={"display": "flex", "gap": "14px", "padding": "12px 0", "borderBottom": "1px dashed rgba(255,255,255,0.06)"})

    return html.Div([
        header("How the scoring works", "Whisper finds the words, Wav2Vec2 grades the sounds"),
        section("Pipeline", "diagram-3", [
            step(1, "Transcribe", "Whisper returns the sentence and word-level start/end times. You can edit the text before scoring."),
            step(2, "Phonemise", "CMUdict turns each word into its expected ARPAbet phones, then into the IPA tokens the acoustic model knows."),
            step(3, "Align", "A CTC Viterbi pass matches the expected phone sequence to the frames of your recording."),
            step(4, "Score", "GOP compares the expected phone against its strongest competitor in every aligned frame, averaged per phone and per word."),
            step(5, "Decide", "A word below the threshold is flagged; the word's phonemes are shown so you can see which sound slipped."),
        ]),
        section("The formula", "calculator", [
            html.Div("GOP(q) = 1/N · Σ [ log P(q | oₜ) − max_{p≠q} log P(p | oₜ) ]",
                     style={"fontFamily": "JetBrains Mono", "color": ACCENT, "fontSize": "1rem",
                            "padding": "14px 18px", "background": "#0a101b", "borderRadius": "9px",
                            "border": "1px solid rgba(34,211,238,0.18)", "overflowX": "auto"}),
            html.P("Word score is the mean of its phoneme scores. Values near 0 mean the expected "
                   "phone matched the acoustics; negative values mean another phone explained the audio better.",
                   style={"color": "#8b98ad", "fontSize": ".85rem", "marginTop": "12px"}),
        ]),
        section("The pages", "window", [
            html.Div([html.Strong("Practice", style={"color": "#e6eaf2"}), html.Span(
                " records or uploads audio, shows the Whisper transcript for correction, then scores "
                "every word. Red words fall under the GOP threshold.", style={"color": "#8b98ad"})],
                style={"marginBottom": "10px", "fontSize": ".85rem"}),
            html.Div([html.Strong("Sessions", style={"color": "#e6eaf2"}), html.Span(
                " lists every saved attempt; open one to see the same highlighting, phoneme scores and audio.",
                style={"color": "#8b98ad"})], style={"marginBottom": "10px", "fontSize": ".85rem"}),
            html.Div([html.Strong("Model Comparison", style={"color": "#e6eaf2"}), html.Span(
                " scores five acoustic models and six Whisper sizes on the same held-out clips. "
                "The dropdown switches between the two families.", style={"color": "#8b98ad"})],
                style={"marginBottom": "10px", "fontSize": ".85rem"}),
            html.Div([html.Strong("Tuning", style={"color": "#e6eaf2"}), html.Span(
                " tests twelve aggregation configurations on the training split and keeps the best.",
                style={"color": "#8b98ad"})], style={"marginBottom": "10px", "fontSize": ".85rem"}),
            html.Div([html.Strong("Dataset & Evaluation", style={"color": "#e6eaf2"}), html.Span(
                " shows what SpeechOcean762 contains and starts a fresh comparison run.",
                style={"color": "#8b98ad"})], style={"fontSize": ".85rem"}),
        ]),
        section("Reading the metrics", "clipboard-data", [
            html.Ul([
                html.Li([html.B("Precision"), ": of the words the system flagged, how many were truly wrong. "
                                       "Low precision means too many false alarms."]),
                html.Li([html.B("Recall"), ": of the words annotated as wrong, how many the system caught."]),
                html.Li([html.B("F1"), ": harmonic mean of the two. It is the headline number."]),
                html.Li([html.B("τ (threshold)"), ": the GOP cutoff chosen on validation data. Lower is stricter."]),
                html.Li([html.B("WER"), ": word error rate of a transcription model. Lower is better."]),
            ], style={"color": "#8b98ad", "fontSize": ".85rem", "lineHeight": "1.8", "paddingLeft": "18px"}),
        ]),
        section("Known limits", "exclamation-triangle", [
            html.Ul([
                html.Li("The blend /aʊ/ is approximated with two tokens (a + ʊ); /er/ is ə + r. Both are approximations."),
                html.Li("The acoustic model was trained on TIMIT read speech, while the evaluation data is non-native read English."),
                html.Li("Thresholds are tuned per split; a threshold tuned on this dataset is not a universal pass mark."),
                html.Li("Words missing from CMUdict (names, rare words) are skipped rather than guessed."),
            ], style={"color": "#8b98ad", "fontSize": ".85rem", "lineHeight": "1.7", "paddingLeft": "18px"}),
        ]),
    ])