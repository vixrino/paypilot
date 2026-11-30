"""Dashboard charts (Plotly). Palette validated for light and dark surfaces; values are direct-labelled."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from agent.state import PayrollSession

INDIGO, EMERALD, MUTED = "#6366F1", "#10B981", "#94A3B8"
FONT = dict(family="ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif", size=12)


def _layout(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0, font=dict(size=14)), font=FONT, height=330,
        margin=dict(l=10, r=20, t=48, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(font=FONT), legend=dict(orientation="h", y=-0.15),
    )
    fig.update_xaxes(showgrid=False, linecolor="rgba(148,163,184,.4)")
    fig.update_yaxes(gridcolor="rgba(148,163,184,.2)", zeroline=False)
    return fig


def _empty(title: str) -> go.Figure:
    fig = _layout(go.Figure(), title)
    fig.add_annotation(text="Run the pipeline to see data", showarrow=False, font=dict(color=MUTED))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def cost_breakdown(session: PayrollSession) -> go.Figure:
    """Where each euro of employer cost goes (single series → one hue, labelled bars)."""
    title = "Employer cost breakdown — gross vs net vs contributions"
    p = session.payroll
    if p is None:
        return _empty(title)
    parts = [("Net paid to employees", p["net_pay"].sum()), ("Income tax withheld", p["pas"].sum()),
             ("Employee contributions", p["employee_contrib"].sum()),
             ("Employer contributions", p["employer_contrib"].sum())]
    total = sum(v for _, v in parts)
    labels, values = zip(*parts)
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h", marker=dict(color=INDIGO, cornerradius=4),
        text=[f"{v:,.0f} € · {v / total:.0%}" for v in values], textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:,.2f} €<extra></extra>",
    ))
    fig = _layout(fig, title)
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
    fig.update_xaxes(visible=False, range=[0, max(values) * 1.35])
    return fig


def trend(session: PayrollSession) -> go.Figure:
    """Six months of history plus the current period, gross payroll and employer cost (same € axis)."""
    title = "Payroll trend — last 6 months + current"
    hist = session.history
    if hist is None or hist.empty:
        return _empty(title)
    monthly = hist.groupby("mois").agg(gross=("brut", "sum"), cost=("cout_employeur", "sum")).reset_index()
    if session.payroll is not None:
        p = session.payroll
        monthly = pd.concat([monthly, pd.DataFrame([{"mois": session.period, "gross": p["gross"].sum(),
                                                       "cost": p["employer_cost"].sum()}])], ignore_index=True)
    fig = go.Figure()
    for col, name, color in (("cost", "Employer cost", INDIGO), ("gross", "Gross payroll", EMERALD)):
        fig.add_trace(go.Scatter(
            x=monthly["mois"], y=monthly[col], name=name, mode="lines+markers+text",
            line=dict(color=color, width=2), marker=dict(size=8, line=dict(color="white", width=2)),
            text=[""] * (len(monthly) - 1) + [f"{name}: {monthly[col].iloc[-1]:,.0f} €"],
            textposition="top left", textfont=dict(size=11),
            hovertemplate=f"{name}: %{{y:,.0f}} €<extra></extra>",
        ))
    fig = _layout(fig, title)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickformat=",.0f", ticksuffix=" €", rangemode="tozero")
    return fig
