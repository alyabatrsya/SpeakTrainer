"""Hyperparameter tuning page."""
from __future__ import annotations

import plotly.graph_objects as go
from dash import dcc, html
import dash_bootstrap_components as dbc

from backend.config import scoring_config
from ui.theme import ACCENT, header, metric, section

PLOT = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#c7d2e0", family="Inter", size=11),
            margin=dict(l=45, r=20, t=30, b=40),
            xaxis=dict(gridcolor="rgba(255,255,255,0.05)", zeroline=False, title="GOP threshold"),
            yaxis=dict(gridcolor="rgba(255,255,255,0.05)", zeroline=False, title="F1 (%)"))

COLORS = {"mean": "#22d3ee", "median": "#a78bfa", "min": "#fbbf24"}


def _label(cfg) -> str:
    return f"{cfg['word_agg']} / {cfg['phone_agg']} / trim {int(cfg['trim'])}"


def layout(results: dict | None, status: dict | None = None) -> html.Div:
    status = status or {}
    running = status.get("state") == "running"
    applied = scoring_config()

    run_bar = html.Div([
        html.Div([
            html.Div("Tuning run", className="metric-label"),
            html.Div(status.get("stage", "Not started") if running else
                     ("Last run finished" if results else "No tuning run yet"),
                     style={"color": "#e6eaf2", "fontSize": ".88rem"}),
        ], style={"flex": "1"}),
        html.Button([html.I(className="bi bi-play-fill"), " Run tuning"],
                    id="run-tuning", className="btn btn-primary", disabled=running),
    ], style={"display": "flex", "gap": "18px", "alignItems": "center", "marginBottom": "18px"})

    head = header("Hyperparameter Tuning",
                  "Twelve scorer configurations, tuned on the training split only")

    if not results:
        return html.Div([head, run_bar, html.Div(id="tuning-status", style={"display": "none"}),
                         section("Nothing tuned yet", "sliders2", html.Div([
                             html.I(className="bi bi-sliders"),
                             html.P("Run tuning to test word aggregation, phone aggregation and frame trimming.",
                                    style={"margin": "0 0 6px", "color": "#e6eaf2"}),
                             html.P("Each configuration is scored on the same 100 training utterances, then the "
                                    "GOP threshold is swept. The best F1 becomes the default for the whole system.",
                                    style={"fontSize": ".82rem", "color": "#8b98ad", "margin": 0}),
                         ], className="empty-state"))])

    configs = results["configs"]
    best = results["best"]["best"]
    default = results.get("default", {}).get("best", {})
    gain = (best["f1"] - default.get("f1", 0)) * 100

    cards = dbc.Row([
        dbc.Col(metric("Best F1", f"{best['f1'] * 100:.1f}%", "bi-bullseye",
                       _label(results["best"]), "#22e6a1"), md=6, lg=3),
        dbc.Col(metric("Threshold", f"{best['threshold']:.2f}", "bi-sliders",
                       "chosen by the sweep", "#ffc400"), md=6, lg=3),
        dbc.Col(metric("Gain over default", f"{gain:+.1f} pts", "bi-graph-up-arrow",
                       "mean / mean / trim 0", ACCENT), md=6, lg=3),
        dbc.Col(metric("Validation words", f"{results['words']:,}", "bi-list-check",
                       f"{results['utterances']} utterances", "#a78bfa"), md=6, lg=3),
    ], className="g-3")

    sweep_fig = go.Figure()
    for cfg in configs:
        is_best = (cfg["word_agg"] == results["best"]["word_agg"]
                   and cfg["phone_agg"] == results["best"]["phone_agg"]
                   and int(cfg["trim"]) == int(results["best"]["trim"]))
        sweep_fig.add_trace(go.Scatter(
            x=[p["threshold"] for p in cfg["sweep"]],
            y=[p["f1"] * 100 for p in cfg["sweep"]],
            mode="lines",
            name=_label(cfg),
            line=dict(color=COLORS[cfg["word_agg"]], width=2.6 if is_best else 1, dash="solid" if is_best else "dot"),
            opacity=1.0 if is_best else 0.55,
            showlegend=is_best,
        ))
    sweep_fig.add_trace(go.Scatter(x=[best["threshold"]], y=[best["f1"] * 100], mode="markers",
                                   marker=dict(size=11, color="#22e6a1", line=dict(color="#04121a", width=2)),
                                   name="Best"))
    sweep_fig.update_layout(height=330, legend=dict(orientation="h", y=1.1, x=0), **PLOT)

    ranked = sorted(configs, key=lambda c: -c["best"]["f1"])
    bar_fig = go.Figure(go.Bar(
        x=[_label(c) for c in ranked],
        y=[c["best"]["f1"] * 100 for c in ranked],
        marker_color=[COLORS[c["word_agg"]] for c in ranked],
        text=[f"{c['best']['f1'] * 100:.1f}" for c in ranked], textposition="outside",
        textfont=dict(color="#c7d2e0", size=9),
    ))
    bar_fig.update_layout(height=300, showlegend=False,
                          margin=dict(l=40, r=15, t=25, b=110),
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font=dict(color="#c7d2e0", family="Inter", size=10),
                          xaxis=dict(tickangle=-35, gridcolor="rgba(255,255,255,0.03)"),
                          yaxis=dict(title="F1 (%)", gridcolor="rgba(255,255,255,0.05)"))

    rows = []
    for c in ranked:
        b = c["best"]
        is_best = c is ranked[0]
        rows.append(html.Tr([
            html.Td([html.Strong(_label(c)), " ",
                     html.Span("best", className="tag best") if is_best else ""]),
            html.Td(f"{b['precision'] * 100:.1f}%"),
            html.Td(f"{b['recall'] * 100:.1f}%"),
            html.Td(html.Strong(f"{b['f1'] * 100:.1f}%") if is_best else f"{b['f1'] * 100:.1f}%"),
            html.Td(f"{b['threshold']:.2f}"),
            html.Td(str(c["n_errors"])),
        ]))

    return html.Div([
        head,
        run_bar,
        html.Div(id="tuning-status", style={"display": "none"}),
        html.Div([html.I(className="bi bi-check2-circle"),
                  html.Span("Applied to scoring now: "
                            f"{applied['word_agg']} word / {applied['phone_agg']} phone / trim {applied['trim']}")],
                 className="alert-custom", style={"marginBottom": "16px"}),
        cards,
        section("F1 across thresholds", "activity", [
            dcc.Graph(figure=sweep_fig, config={"displayModeBar": False}),
            html.Div("Solid line is the winning configuration. Dotted lines are the other runs; "
                     "colour marks the word-level aggregation.",
                     style={"color": "#64748b", "fontSize": ".76rem"}),
        ]),
        section("Best F1 per configuration", "bar-chart-steps",
                dcc.Graph(figure=bar_fig, config={"displayModeBar": False})),
        section("Ranking", "table", html.Table([
            html.Thead(html.Tr([html.Th("Config (word / phone / trim)"), html.Th("Precision"),
                                html.Th("Recall"), html.Th("F1"), html.Th("τ"), html.Th("Errors")])),
            html.Tbody(rows)], className="table-dark")),
        html.Div(f"Tuned on {results['utterances']} training utterances ({results['words']:,} words, "
                 f"{results['errors']} errors) in {results['elapsed_s']}s. "
                 "Parameters: word aggregation, phone aggregation, frame trimming. "
                 "Selection uses validation data only, so a small validation set can still overfit: "
                 "check the held-out numbers on Model Comparison before claiming a win.",
                 style={"color": "#55657e", "fontSize": ".72rem"}),
    ])