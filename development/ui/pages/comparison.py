"""Model comparison page: feature extractors and ASR, one dropdown."""
from __future__ import annotations

import plotly.graph_objects as go
from dash import dcc, html
import dash_bootstrap_components as dbc

from backend.config import MODELS
from ui.theme import ACCENT, header, metric, section

PLOT = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#c7d2e0", family="Inter", size=11),
            margin=dict(l=45, r=20, t=30, b=50),
            xaxis=dict(gridcolor="rgba(255,255,255,0.05)", zeroline=False),
            yaxis=dict(gridcolor="rgba(255,255,255,0.05)", zeroline=False))

MODEL_COLORS = ["#22d3ee", "#a78bfa", "#22e6a1", "#fbbf24", "#f472b6", "#60a5fa"]


def _pct(v):
    return f"{v * 100:.1f}%"


def _short(key, label):
    return MODELS.get(key, {}).get("short", label)


def layout(results: dict | None, status: dict | None = None) -> html.Div:
    status = status or {}
    running = status.get("state") == "running"
    head = header("Model Comparison",
                  "Held-out test results on SpeechOcean762 · thresholds tuned on validation only")

    run_bar = html.Div([
        html.Div([
            html.Div("Evaluation run", className="metric-label"),
            html.Div(status.get("stage", "Not started") if running else
                     ("Last run finished" if results else "No evaluation yet"),
                     style={"color": "#e6eaf2", "fontSize": ".88rem"}),
        ], style={"flex": "1"}),
        html.Button([html.I(className="bi bi-play-fill"), " Run comparison"],
                    id="run-eval", className="btn btn-primary", disabled=running),
    ], style={"display": "flex", "gap": "18px", "alignItems": "center", "marginBottom": "14px"})

    switch = html.Div([
        html.Label("Compare", className="form-label"),
        dcc.Dropdown(
            id="compare-view",
            options=[{"label": "Feature extraction models (5)", "value": "feature"},
                     {"label": "Speech recognition models (6)", "value": "asr"}],
            value="feature", clearable=False, className="dark-select",
        ),
    ], style={"maxWidth": "380px", "marginBottom": "18px"})

    if not results:
        return html.Div([
            head, run_bar, switch,
            html.Div(id="eval-status", style={"display": "none"}),
            section("No results yet", "bar-chart-line-fill", [
                html.Div([
                    html.I(className="bi bi-graph-up-arrow"),
                    html.P("Run the evaluation once: it scores every model below on the same held-out utterances.",
                           style={"margin": "0 0 6px", "color": "#e6eaf2"}),
                    html.P("Expect 20–30 minutes on CPU because three large checkpoints are downloaded and scored.",
                           style={"fontSize": ".82rem", "color": "#8b98ad", "margin": 0}),
                ], className="empty-state"),
            ]),
        ])

    feature = _feature_block(results)
    asr = _asr_block(results)

    return html.Div([
        head, run_bar, switch,
        html.Div(id="eval-status", style={"display": "none"}),
        html.Div(feature, id="feature-block"),
        html.Div(asr, id="asr-block", style={"display": "none"}),
    ])


def _feature_block(results: dict) -> list:
    models = results["models"]
    best = max(models, key=lambda m: m["test"]["f1"])
    shortest = min(models, key=lambda m: m["mean_seconds"] or 99)
    test_meta = results.get("test", {})

    cards = dbc.Row([
        dbc.Col(metric("Best F1", _pct(best["test"]["f1"]), "bi-bullseye",
                       best["label"], "#22e6a1"), md=6, lg=3),
        dbc.Col(metric("Fastest", f"{shortest['mean_seconds']:.2f}s", "bi-lightning",
                       shortest["label"], "#ffc400"), md=6, lg=3),
        dbc.Col(metric("Models compared", str(len(models)), "bi-stack",
                       f"{test_meta.get('words', 0):,} test words", ACCENT), md=6, lg=3),
        dbc.Col(metric("Applied config",
                       "/".join(str(v) for v in (results.get("scoring_config") or {}).values()),
                       "bi-sliders", "chosen on validation", "#a78bfa"), md=6, lg=3),
    ], className="g-3", style={"marginBottom": "8px"})

    labels = [m["label"] for m in models]
    short = [_short(m["key"], m["label"]) for m in models]
    line = go.Figure()
    for name, key, color in (("Precision", "precision", "#22d3ee"),
                             ("Recall", "recall", "#a78bfa"),
                             ("F1", "f1", "#22e6a1")):
        line.add_trace(go.Scatter(x=short, y=[m["test"][key] * 100 for m in models],
                                  mode="lines+markers", name=name,
                                  line=dict(color=color, width=2.4), marker=dict(size=9)))
        for m in models:
            line.add_annotation(x=_short(m["key"], m["label"]), y=m["test"][key] * 100,
                                text=f"{m['test'][key] * 100:.0f}", showarrow=False,
                                yshift=12, font=dict(size=9, color=color))
    line.update_layout(height=330, legend=dict(orientation="h", y=1.12, x=0),
                       yaxis_range=[0, 105], **PLOT)
    line.update_yaxes(title="Percent")

    rows = []
    for m in models:
        t = m["test"]
        rows.append(html.Tr([
            html.Td([html.Strong(m["label"]),
                     html.Div(f"{m['hf_id']} · {MODELS.get(m['key'], {}).get('family', '')}",
                              style={"fontSize": ".7rem", "color": "#64748b"})]),
            html.Td(html.Span(m["kind"], className="tag best" if m["key"] == best["key"] else "tag base")),
            html.Td(_pct(t["precision"])), html.Td(_pct(t["recall"])),
            html.Td(html.Strong(_pct(t["f1"])) if m["key"] == best["key"] else _pct(t["f1"])),
            html.Td(_pct(t["accuracy"])),
            html.Td(f"{m['tuned_threshold']:.2f}"),
            html.Td(f"{m['mean_seconds']:.2f}s" if m["mean_seconds"] else "—"),
        ]))

    sweep = go.Figure()
    for i, m in enumerate(models):
        sweep.add_trace(go.Scatter(x=[p["threshold"] for p in m["sweep"]],
                                   y=[p["f1"] * 100 for p in m["sweep"]], mode="lines",
                                   name=m["label"], line=dict(color=MODEL_COLORS[i % 6], width=2.2)))
        sweep.add_trace(go.Scatter(x=[m["tuned_threshold"]], y=[m["test"]["f1"] * 100],
                                   mode="markers", showlegend=False,
                                   marker=dict(size=10, color=MODEL_COLORS[i % 6],
                                               line=dict(color="#04121a", width=2))))
    sweep.update_layout(height=320, legend=dict(orientation="h", y=1.16, x=0), **PLOT)
    sweep.update_xaxes(title="GOP threshold")
    sweep.update_yaxes(title="F1 (%)")

    dist = best.get("distribution") or {}
    dist_fig = go.Figure()
    if dist:
        centers = [(a + b) / 2 for a, b in zip(dist["edges"][:-1], dist["edges"][1:])]
        dist_fig.add_trace(go.Bar(x=centers, y=dist["correct"], name="Correct",
                                  marker_color="rgba(34,230,161,0.55)"))
        dist_fig.add_trace(go.Bar(x=centers, y=dist["error"], name="Annotated error",
                                  marker_color="rgba(255,77,77,0.65)"))
    dist_fig.update_layout(barmode="overlay", height=270,
                           legend=dict(orientation="h", y=1.15, x=0), **PLOT)
    dist_fig.update_xaxes(title="Word GOP")
    dist_fig.update_yaxes(title="Words")

    note = (f"Generated {results.get('generated_at', '')} · {results.get('elapsed_s', 0)}s · "
            f"{results.get('validation', {}).get('utterances', 0)} validation / "
            f"{results.get('test', {}).get('utterances', 0)} test utterances · "
            f"scoring config {results.get('scoring_config')}")

    return [
        cards,
        section("Metrics by model", "bar-chart-line-fill", [
            dcc.Graph(figure=line, config={"displayModeBar": False}),
            html.Table([
                html.Thead(html.Tr([html.Th("Model"), html.Th("Level"), html.Th("Precision"),
                                    html.Th("Recall"), html.Th("F1"), html.Th("Accuracy"),
                                    html.Th("τ"), html.Th("Latency")])),
                html.Tbody(rows)], className="table-dark", style={"marginTop": "12px"}),
            html.Div(note, style={"color": "#55657e", "fontSize": ".72rem", "marginTop": "12px"}),
        ]),
        dbc.Row([
            dbc.Col(section("F1 across thresholds", "activity",
                            dcc.Graph(figure=sweep, config={"displayModeBar": False})), md=7),
            dbc.Col(section(f"Score separation · {best['label']}", "distribute",
                            dcc.Graph(figure=dist_fig, config={"displayModeBar": False})), md=5),
        ]),
        section("Confusion matrices (error class)", "grid-3x3-gap-fill", _confusions(models)),
    ]


def _confusions(models):
    cols = []
    for m in models:
        t = m["test"]
        cols.append(dbc.Col(section(m["label"], "table", [
            html.Table([
                html.Thead(html.Tr([html.Th(""), html.Th("Pred. correct"), html.Th("Pred. error")])),
                html.Tbody([
                    html.Tr([html.Th("Correct"), html.Td(f"{t['tn']:,}"), html.Td(f"{t['fp']:,}")]),
                    html.Tr([html.Th("Error"), html.Td(f"{t['fn']:,}"), html.Td(f"{t['tp']:,}")]),
                ])], className="table-dark"),
        ]), md=4, style={"marginBottom": "16px"}))
    return dbc.Row(cols)


def _asr_block(results: dict) -> list:
    asr = results.get("asr") or {}
    rows_models = asr.get("models", [])
    scored = [m for m in rows_models if m.get("wer") is not None]

    if not scored:
        return [section("Whisper comparison", "mic",
                        html.Div("No ASR results stored. Re-run the evaluation.",
                                 style={"color": "#64748b"}))]

    best = min(scored, key=lambda m: m["wer"])
    cards = dbc.Row([
        dbc.Col(metric("Lowest WER", _pct(best["wer"]), "bi-bullseye",
                       best["label"], "#22e6a1"), md=6, lg=3),
        dbc.Col(metric("Models compared", str(len(rows_models)), "bi-stack",
                       f"{asr.get('utterances', 0)} clips", ACCENT), md=6, lg=3),
        dbc.Col(metric("Fastest", f"{min(scored, key=lambda m: m['mean_seconds'])['mean_seconds']:.1f}s",
                       "bi-lightning", min(scored, key=lambda m: m["mean_seconds"])["label"],
                       "#ffc400"), md=6, lg=3),
        dbc.Col(metric("Dataset", "non-native", "bi-people",
                       "child and adult read speech", "#a78bfa"), md=6, lg=3),
    ], className="g-3")

    short = [m["label"].replace("Whisper ", "") for m in rows_models]
    line = go.Figure()
    line.add_trace(go.Scatter(x=short, y=[(m.get("wer") or 0) * 100 for m in rows_models],
                              mode="lines+markers", name="WER (%)",
                              line=dict(color="#ff8080", width=2.4), marker=dict(size=9)))
    for m in rows_models:
        if m.get("wer") is not None:
            line.add_annotation(x=m["label"].replace("Whisper ", ""), y=m["wer"] * 100,
                                text=f"{m['wer'] * 100:.0f}", showarrow=False, yshift=13,
                                font=dict(size=9, color="#ffb4b4"))
    line.update_layout(height=320, showlegend=False, **PLOT)
    line.update_yaxes(title="Word error rate (%)", rangemode="tozero")

    lat = go.Figure(go.Bar(x=short, y=[m.get("mean_seconds") or 0 for m in rows_models],
                           marker_color=[MODEL_COLORS[i % 6] for i in range(len(rows_models))],
                           text=[f"{m.get('mean_seconds') or 0:.1f}s" for m in rows_models],
                           textposition="outside", textfont=dict(color="#c7d2e0", size=9)))
    lat.update_layout(height=320, showlegend=False, **PLOT)
    lat.update_yaxes(title="Seconds per clip")

    rows = []
    for m in rows_models:
        rows.append(html.Tr([
            html.Td([html.Strong(m.get("label", m["model"])),
                     html.Div(m.get("params", ""), style={"fontSize": ".7rem", "color": "#64748b"})]),
            html.Td(_pct(m["wer"]) if m.get("wer") is not None else "failed"),
            html.Td(f"{m['mean_seconds']:.1f}s" if m.get("mean_seconds") else "—"),
            html.Td(str(m.get("n", 0))),
        ]))

    sample_rows = []
    for m in rows_models[:6]:
        for s in (m.get("samples") or [])[:1]:
            sample_rows.append(html.Tr([
                html.Td(m.get("label", m["model"]), style={"fontSize": ".78rem"}),
                html.Td(s["reference"], style={"fontSize": ".78rem", "color": "#8b98ad"}),
                html.Td(s["hypothesis"], style={"fontSize": ".78rem"}),
            ]))

    return [
        cards,
        section("Transcription accuracy", "mic", [
            dcc.Graph(figure=line, config={"displayModeBar": False}),
            html.Table([
                html.Thead(html.Tr([html.Th("Model"), html.Th("WER"), html.Th("Time/clip"), html.Th("Clips")])),
                html.Tbody(rows)], className="table-dark"),
            html.Div("Lower WER is better. These clips are short child speech, so every model struggles; "
                     "the point of the table is the relative order, not the absolute number.",
                     style={"color": "#64748b", "fontSize": ".76rem", "marginTop": "10px"}),
        ]),
        dbc.Row([
            dbc.Col(section("Latency", "speedometer", dcc.Graph(figure=lat, config={"displayModeBar": False})), md=6),
            dbc.Col(section("Example transcripts", "chat-quote",
                            html.Table([
                                html.Thead(html.Tr([html.Th("Model"), html.Th("Reference"), html.Th("Hypothesis")])),
                                html.Tbody(sample_rows)], className="table-dark")), md=6),
        ]),
    ]