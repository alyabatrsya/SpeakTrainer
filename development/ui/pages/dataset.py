"""Dataset and evaluation page."""
from __future__ import annotations

import plotly.graph_objects as go
from dash import dcc, html
import dash_bootstrap_components as dbc

from ui.theme import ACCENT, header, metric, section


def _bars(summary: dict) -> go.Figure:
    ages = summary.get("age_groups", {})
    fig = go.Figure(go.Bar(x=list(ages.keys()), y=list(ages.values()),
                           marker_color="#22d3ee", text=list(ages.values()),
                           textposition="outside", textfont=dict(color="#c7d2e0")))
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#c7d2e0", family="Inter", size=11),
                      height=260, margin=dict(l=40, r=15, t=20, b=40), showlegend=False,
                      xaxis=dict(title="Speaker age", gridcolor="rgba(255,255,255,0.04)"),
                      yaxis=dict(title="Utterances", gridcolor="rgba(255,255,255,0.04)"))
    return fig


def layout(train: dict, test: dict, results: dict | None, status: dict | None) -> html.Div:
    status = status or {}
    running = status.get("state") == "running"
    total_words = train["words"] + test["words"]
    total_err = train["error_words"] + test["error_words"]

    return html.Div([
        header("Dataset & Evaluation", "SpeechOcean762: 5,000 non-native English sentences, word-level error annotations"),
        html.Div(id="eval-status", style={"display": "none"}),
        dbc.Row([
            dbc.Col(metric("Utterances", f"{train['utterances'] + test['utterances']:,}", "bi-collection",
                           "2,500 train · 2,500 test", ACCENT), md=6, lg=3),
            dbc.Col(metric("Speakers", f"{test['speakers']}", "bi-people",
                           "non-native, Mandarin L1", "#a78bfa"), md=6, lg=3),
            dbc.Col(metric("Annotated words", f"{total_words:,}", "bi-chat-square-text",
                           "phoneme-level scoring", "#38bdf8"), md=6, lg=3),
            dbc.Col(metric("Error prevalence", f"{total_err / max(total_words,1) * 100:.2f}%", "bi-exclamation-triangle",
                           f"{total_err:,} words flagged", "#ffc400"), md=6, lg=3),
        ], className="g-3"),
        dbc.Row([
            dbc.Col(section("Split composition", "pie-chart", [
                html.Div([
                    html.Div([html.Span("Train utterances"), html.B(f"{train['utterances']:,}")], className="kv"),
                    html.Div([html.Span("Train error words"), html.B(f"{train['error_words']:,}")], className="kv"),
                    html.Div([html.Span("Test utterances"), html.B(f"{test['utterances']:,}")], className="kv"),
                    html.Div([html.Span("Test error words"), html.B(f"{test['error_words']:,}")], className="kv"),
                    html.Div([html.Span("Utterances with ≥1 error (test)"), html.B(f"{test['error_utterances']:,}")], className="kv"),
                ]),
                html.Div("Labels: a word is an error when its annotation list of mispronunciations is non-empty.",
                         style={"color": "#64748b", "fontSize": ".76rem", "marginTop": "12px"}),
                dcc.Graph(figure=_bars(test), config={"displayModeBar": False}),
            ]), md=6),
            dbc.Col(section("Run a fresh evaluation", "cpu", [
                html.Label("Validation utterances", className="form-label"),
                dbc.Input(id="eval-n-val", type="number", value=80, min=20, max=400, step=10, className="form-control"),
                html.Label("Test utterances", className="form-label", style={"marginTop": "12px"}),
                dbc.Input(id="eval-n-test", type="number", value=80, min=20, max=400, step=10, className="form-control"),
                html.Div("Half of each sample contains at least one annotated error so the error class is measurable. "
                         "Utterances are grouped by speaker, never split across validation and test.",
                         style={"color": "#64748b", "fontSize": ".76rem", "margin": "10px 0 14px"}),
                html.Button([html.I(className="bi bi-play-fill"), " Start evaluation"], id="run-eval-dataset",
                            className="btn btn-primary", disabled=running),
                html.Div(id="eval-status-dataset"),
                html.Div(id="eval-status-inline"),
            ]), md=6),
        ], className="g-3"),
        section("Latest results", "clipboard-data", _latest(results)),
    ])


def _latest(results: dict | None):
    if not results:
        return html.Div("No evaluation stored yet. Run one above.", style={"color": "#64748b", "fontSize": ".85rem"})
    rows = []
    for m in results["models"]:
        t = m["test"]
        rows.append(html.Tr([
            html.Td(m["label"]),
            html.Td(f"{t['precision'] * 100:.1f}%"),
            html.Td(f"{t['recall'] * 100:.1f}%"),
            html.Td(f"{t['f1'] * 100:.1f}%"),
            html.Td(f"{m['tuned_threshold']:.2f}"),
            html.Td(f"{m['n_words']:,}"),
        ]))
    return html.Div([
        html.Table([
            html.Thead(html.Tr([html.Th("Model"), html.Th("Precision"), html.Th("Recall"), html.Th("F1"),
                                html.Th("Threshold"), html.Th("Test words")])),
            html.Tbody(rows)], className="table-dark"),
        html.Div(f"Run at {results.get('generated_at', '')} · {results.get('elapsed_s', 0)}s",
                 style={"color": "#55657e", "fontSize": ".72rem", "marginTop": "10px"}),
    ])