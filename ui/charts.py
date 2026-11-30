"""Dashboard charts (Plotly), in the PayPilot charter: noir bars on white; the trend sits on a noir card with a lime
line and a dashed grey one (CVD separation checked; dash, legend and end labels carry identity too)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from agent.state import PayrollSession

NOIR, LIME, GREY, MUTED = "#111111", "#C6F432", "#9A9A9A", "#8A8F99"
FONT = dict(family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Arial, sans-serif", size=12,
            color="#8A8F99")


def _layout(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=None, font=FONT, height=300,
        margin=dict(l=4, r=16, t=12, b=4), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(font=FONT), legend=dict(orientation="h", y=-0.12, x=0),
    )
    fig.update_xaxes(showgrid=False, linecolor="rgba(138,143,153,.35)")
    fig.update_yaxes(gridcolor="rgba(138,143,153,.16)", zeroline=False)
    return fig


def _empty(title: str) -> go.Figure:
    fig = _layout(go.Figure(), title)
    fig.add_annotation(text="Nothing yet. Run the demo first.", showarrow=False, font=dict(color=MUTED))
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
        x=values, y=labels, orientation="h", marker=dict(color=NOIR, cornerradius=4), width=0.38,
        text=[f"€{v:,.0f} · {v / total:.0%}" for v in values], textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: €%{x:,.2f}<extra></extra>",
    ))
    fig = _layout(fig, title)
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)", ticklabelstandoff=10, linecolor="rgba(0,0,0,0)")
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
    for col, name, color, dash in (("cost", "Employer cost", LIME, "solid"), ("gross", "Gross payroll", GREY, "dot")):
        fig.add_trace(go.Scatter(
            x=monthly["mois"], y=monthly[col], name=name, mode="lines+markers+text",
            line=dict(color=color, width=2, dash=dash),
            marker=dict(size=[0] * (len(monthly) - 1) + [9], color=color),
            text=[""] * (len(monthly) - 1) + [f"{name}: €{monthly[col].iloc[-1]:,.0f}"],
            textposition="top left", textfont=dict(size=11, color="#DDDDDD"),
            hovertemplate=f"{name}: €%{{y:,.0f}}<extra></extra>",
        ))
    fig = _layout(fig, title)
    fig.update_layout(hovermode="x unified", legend=dict(orientation="h", y=1.08, x=0, yanchor="bottom",
                                                        font=dict(color="#BBBBBB")))
    fig.update_xaxes(dtick="M1", tickformat="%b")
    fig.update_yaxes(tickformat=",.0f", tickprefix="€", nticks=5)
    return fig
