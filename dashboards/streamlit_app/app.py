"""
GLP-1 FAERS | Group 4 | Streamlit ML dashboard (DATA 230 final project)

Reads the model results the team already saved in  outputs/ml/ :
    predictions.csv         one row per held-out test report (true answer + risk score)
    metrics.csv             headline XGBoost metrics
    feature_importance.csv  SHAP importance with plain-English names
so this dashboard shows exactly the same model as the report and the other dashboards.

Run from the repository root:
    streamlit run dashboards/streamlit_app/app.py
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.calibration import calibration_curve
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ML_DIR = Path(os.getenv("DASH_ML_DIR", ROOT / "outputs" / "ml"))

NAVY, ORANGE, BLUE, RED, GREEN, GREY, INK = "#1F3A5F", "#E8833A", "#2563EB", "#DC2626", "#059669", "#9CA3AF", "#14213D"
PAPER = "#EEF0F4"
DRUG_COLORS = {"tirzepatide": NAVY, "semaglutide": ORANGE, "dulaglutide": BLUE, "liraglutide": GREEN}
AGE_ORDER = ["Under 18", "18-39", "40-64", "65 and over", "Unknown"]
SMALL_N = 200

st.set_page_config(page_title="GLP-1 FAERS | ML dashboard", page_icon=":bar_chart:", layout="wide")
st.markdown(
    f"""
    <style>
    .block-container {{ padding-top: 1.8rem; max-width: 1250px; }}
    h1, h2, h3 {{ color: {INK}; letter-spacing: -0.01em; }}
    [data-testid="stMetric"] {{ background: white; border: 1px solid #E2E5EA; border-left: 5px solid {NAVY};
                                padding: .7rem 1rem; border-radius: 8px; }}
    [data-testid="stMetricLabel"] p {{ color: #3F4A5A; font-size: .85rem; }}
    .note {{ background: #FFF6EC; border-left: 4px solid {ORANGE}; padding: .75rem 1.1rem; border-radius: 6px; margin: .4rem 0 1rem; color: {INK}; }}
    .lede {{ font-size: 1.08rem; color: #3F4A5A; max-width: 60rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)


def style(fig: go.Figure, height: int = 380) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10), font=dict(color=INK),
                      plot_bgcolor="white", paper_bgcolor="white", legend=dict(orientation="h", y=-0.22),
                      colorway=[NAVY, ORANGE, BLUE, RED, GREEN, GREY], title_font=dict(size=15))
    fig.update_xaxes(gridcolor="#E6E8EB", zeroline=False)
    fig.update_yaxes(gridcolor="#E6E8EB", zeroline=False)
    return fig


def note(text: str) -> None:
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# DATA
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading model results...")
def load():
    pred = pd.read_csv(ML_DIR / "predictions.csv")
    met = pd.read_csv(ML_DIR / "metrics.csv").iloc[0]
    fi = pd.read_csv(ML_DIR / "feature_importance.csv")
    return pred, met, fi


try:
    pred, met, fi = load()
except FileNotFoundError:
    st.error(f"Could not find the model results in `{ML_DIR}`. Run notebook 04b_ml_visuals_rutu.ipynb (Step 4) "
             "to create predictions.csv, metrics.csv and feature_importance.csv, or set DASH_ML_DIR.")
    st.stop()

y = pred["y_true"].to_numpy()
p = pred["y_prob"].to_numpy()
N = len(pred)
BASE = float(y.mean())
MODEL = str(met["model"])
T0 = float(met["threshold"])


def counts(y_, p_, t):
    flag = p_ >= t
    tp = int((flag & (y_ == 1)).sum()); fp = int((flag & (y_ == 0)).sum())
    fn = int((~flag & (y_ == 1)).sum()); tn = int((~flag & (y_ == 0)).sum())
    rec = tp / (tp + fn) if tp + fn else 0.0
    prec = tp / (tp + fp) if tp + fp else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, recall=rec, precision=prec, f1=f1, flagged=(tp + fp) / max(len(y_), 1))


# ----------------------------------------------------------------------------
# SIDEBAR
# ----------------------------------------------------------------------------
st.sidebar.title("GLP-1 FAERS")
st.sidebar.caption("DATA 230 | Group 4")
PAGES = ["Overview", "Model performance", "Review triage", "What drives risk", "Subgroups", "Report lookup", "Insights"]
page = st.sidebar.radio("Go to", PAGES, label_visibility="collapsed")
thr = st.sidebar.slider("Flagging threshold", 0.05, 0.95, T0, 0.01,
                        help="Reports with a risk score at or above this are flagged as likely serious.")
st.sidebar.caption(f"Model: **{MODEL}** (team notebook 04b). Held-out test reports: **{N:,}**. "
                   "Results come from outputs/ml/ in the repo.")
C = counts(y, p, thr)

# ============================================================================
if page == "Overview":
    st.title("Can we flag serious GLP-1 adverse-event reports for faster review?")
    st.markdown(
        '<p class="lede">The FDA receives thousands of reports about GLP-1 drugs (semaglutide, tirzepatide, dulaglutide, liraglutide). '
        f'About {BASE:.0%} describe a serious outcome. We trained {MODEL} to score every report so reviewers can read the riskiest ones first.</p>',
        unsafe_allow_html=True)
    c = st.columns(5)
    c[0].metric("Recall", f"{met['recall']:.1%}", help="Share of serious reports the model catches.")
    c[1].metric("Precision", f"{met['precision']:.1%}", help="Share of flagged reports that are really serious.")
    c[2].metric("F1", f"{met['f1']:.3f}")
    c[3].metric("PR-AUC", f"{met['pr_auc']:.3f}", delta=f"{met['pr_auc'] / BASE:.1f}x the {BASE:.1%} baseline", delta_color="off")
    c[4].metric("ROC AUC", f"{met['roc_auc']:.3f}")
    st.caption(f"Team metrics at threshold {T0:.2f} on {N:,} reports the model never saw. Accuracy is not shown: "
               f"always answering 'not serious' would already score {1 - BASE:.1%}.")

    a, b = st.columns(2)
    yr = pred.groupby(["year", "drug"]).size().reset_index(name="reports")
    f = px.bar(yr, x="year", y="reports", color="drug", color_discrete_map=DRUG_COLORS, title="Test reports per year, by drug")
    f.update_xaxes(type="category")
    a.plotly_chart(style(f), width="stretch")
    sr = pred.groupby("drug").agg(reports=("y_true", "size"), serious=("y_true", "mean")).reset_index()
    sr["se"] = np.sqrt(sr["serious"] * (1 - sr["serious"]) / sr["reports"]) * 1.96
    f = go.Figure(go.Bar(x=[f"{d}<br>n={n:,}" for d, n in zip(sr["drug"], sr["reports"])], y=sr["serious"] * 100,
                         error_y=dict(array=sr["se"] * 100), marker_color=[DRUG_COLORS[d] for d in sr["drug"]]))
    f.update_layout(title="% of reports that are serious (95% interval)", yaxis_title="% serious")
    b.plotly_chart(style(f), width="stretch")
    note("Reports, not rates: the mix of who reports differs a lot by drug, so these gaps should not be read as a safety ranking.")

# ============================================================================
elif page == "Model performance":
    st.title("Model performance")
    st.write("Drag the threshold in the sidebar: a lower threshold catches more serious reports but flags more false alarms.")
    c = st.columns(5)
    c[0].metric("Recall", f"{C['recall']:.1%}")
    c[1].metric("Precision", f"{C['precision']:.1%}")
    c[2].metric("F1", f"{C['f1']:.3f}")
    c[3].metric("Flagged", f"{C['flagged']:.1%}", help="Share of all reports the model flags.")
    c[4].metric("Missed serious", f"{C['fn']:,}")

    a, b = st.columns(2)
    cm = np.array([[C["tn"], C["fp"]], [C["fn"], C["tp"]]])
    cmn = cm / cm.sum(axis=1, keepdims=True)
    labels = [["True negative", "False alarm"], ["Missed serious", "Caught serious"]]
    text = [[f"{labels[i][j]}<br>{cm[i][j]:,}<br>({cmn[i][j]:.0%} of row)" for j in range(2)] for i in range(2)]
    f = go.Figure(go.Heatmap(z=cmn, x=["Not flagged", "Flagged"], y=["Actually not serious", "Actually serious"], text=text,
                             texttemplate="%{text}", colorscale=[[0, "white"], [1, NAVY]], showscale=False))
    f.update_layout(title="Confusion matrix", yaxis_autorange="reversed")
    a.plotly_chart(style(f), width="stretch")

    fpr, tpr, _ = roc_curve(y, p)
    f = go.Figure([go.Scatter(x=fpr, y=tpr, name="Model", line=dict(color=NAVY, width=3)),
                   go.Scatter(x=[0, 1], y=[0, 1], name="Chance", line=dict(color=GREY, dash="dash")),
                   go.Scatter(x=[C["fp"] / (C["fp"] + C["tn"])], y=[C["recall"]], mode="markers", name="Current threshold",
                              marker=dict(color=ORANGE, size=13, line=dict(color="white", width=2)))])
    f.update_layout(title=f"ROC curve (AUC = {roc_auc_score(y, p):.3f})", xaxis_title="False positive rate", yaxis_title="True positive rate")
    b.plotly_chart(style(f), width="stretch")

    d, e = st.columns(2)
    ts = np.linspace(0.02, 0.98, 97)
    tr = pd.DataFrame([{"threshold": t, **{k: v for k, v in counts(y, p, t).items() if k in ("recall", "precision", "f1")}} for t in ts])
    f = px.line(tr.melt("threshold", var_name="metric"), x="threshold", y="value", color="metric",
                color_discrete_map={"recall": ORANGE, "precision": NAVY, "f1": GREEN}, title="Threshold trade-off")
    f.add_vline(x=thr, line_dash="dash", line_color=INK)
    d.plotly_chart(style(f), width="stretch")
    f = go.Figure()
    for val, name, col in [(0, "Not serious", NAVY), (1, "Serious", ORANGE)]:
        f.add_trace(go.Histogram(x=p[y == val], name=name, marker_color=col, opacity=0.7, nbinsx=40, histnorm="percent"))
    f.update_layout(barmode="overlay", title="Risk score by true outcome", xaxis_title="Risk score", yaxis_title="% of reports in group")
    f.add_vline(x=thr, line_dash="dash", line_color=INK)
    e.plotly_chart(style(f), width="stretch")

    g, h = st.columns(2)
    from sklearn.metrics import precision_recall_curve
    pr, rc, _ = precision_recall_curve(y, p)
    f = go.Figure([go.Scatter(x=rc, y=pr, name="Model", line=dict(color=ORANGE, width=3))])
    f.add_hline(y=BASE, line_dash="dash", line_color=GREY, annotation_text=f"Baseline {BASE:.1%}")
    f.update_layout(title=f"Precision-recall curve (AP = {average_precision_score(y, p):.3f})", xaxis_title="Recall", yaxis_title="Precision")
    g.plotly_chart(style(f), width="stretch")
    fp_, mp_ = calibration_curve(y, p, n_bins=10, strategy="quantile")
    f = go.Figure([go.Scatter(x=mp_, y=fp_, mode="lines+markers", name="Model", line=dict(color=NAVY, width=3)),
                   go.Scatter(x=[0, 1], y=[0, 1], name="Perfect", line=dict(color=GREY, dash="dash"))])
    f.update_layout(title="Calibration", xaxis_title="Average risk score", yaxis_title="Share actually serious")
    h.plotly_chart(style(f), width="stretch")
    note("Scores are adjusted for the class weights, so they read as real chances: the calibration curve follows the diagonal and the average score matches the real serious rate (about 11%). "
         "Use the score to rank reports for review.")

# ============================================================================
elif page == "Review triage":
    st.title("Review triage: read the riskiest reports first")
    st.write("If reviewers can only read part of the queue, how many serious reports do they reach by starting with the highest scores?")
    budget = st.slider("Share of reports reviewed", 1, 60, 20, 1, format="%d%%") / 100
    order = np.argsort(-p, kind="stable")
    ys = y[order]
    cum = np.cumsum(ys)
    k = max(int(round(budget * N)), 1)
    found = cum[k - 1] / ys.sum()
    prec_k = cum[k - 1] / k
    c = st.columns(4)
    c[0].metric("Reports reviewed", f"{k:,}")
    c[1].metric("Serious reports found", f"{found:.1%}")
    c[2].metric("Serious among reviewed", f"{prec_k:.1%}", delta=f"{prec_k / BASE:.1f}x average", delta_color="off")
    c[3].metric("Reviewing in random order", f"{budget:.0%}", help="A random reader finds serious reports in proportion to time spent.")

    a, b = st.columns(2)
    xs = np.arange(1, N + 1) / N
    step = max(N // 400, 1)
    f = go.Figure([go.Scatter(x=xs[::step], y=(cum / ys.sum())[::step], name="Model order", line=dict(color=NAVY, width=3)),
                   go.Scatter(x=[0, 1], y=[0, 1], name="Random order", line=dict(color=GREY, dash="dash")),
                   go.Scatter(x=[budget], y=[found], mode="markers", name="Your choice", marker=dict(color=ORANGE, size=13, line=dict(color="white", width=2)))])
    f.update_layout(title="Cumulative gain", xaxis_title="Share of reports reviewed (riskiest first)", yaxis_title="Share of serious reports found",
                    xaxis_tickformat=".0%", yaxis_tickformat=".0%")
    a.plotly_chart(style(f), width="stretch")
    band = np.minimum((np.arange(N) * 10 // N) + 1, 10)
    bd = pd.DataFrame({"band": band, "serious": ys}).groupby("band")["serious"].agg(["mean", "sum"]).reset_index()
    bd["share_all"] = bd["sum"] / bd["sum"].sum()
    f = go.Figure(go.Bar(x=bd["band"], y=bd["mean"] * 100, marker_color=NAVY, text=[f"{v:.0%} of all serious" for v in bd["share_all"]], textposition="outside"))
    f.add_hline(y=BASE * 100, line_dash="dash", line_color=ORANGE, annotation_text=f"Average {BASE:.1%}")
    f.update_layout(title="% serious in each risk band (1 = riskiest 10%)", xaxis_title="Risk band", yaxis_title="% serious")
    f.update_xaxes(type="category")
    b.plotly_chart(style(f), width="stretch")
    top10 = bd.iloc[0]
    note(f"The riskiest 10% of reports are {top10['mean']:.0%} serious (average {BASE:.0%}) and hold {top10['share_all']:.0%} of all serious reports. "
         "Used this way the model is a to-do list for reviewers, not an automatic decision.")

# ============================================================================
elif page == "What drives risk":
    st.title("What drives the model's risk score")
    st.write("Importance is the average absolute SHAP value from the team's XGBoost model: how much each input moves the score, on average.")


    def family(col: str) -> str:
        if col.startswith("rg_"): return "Side-effect group"
        for pre, name in [("drug=", "Drug"), ("age_group=", "Age"), ("sex=", "Sex"), ("reporter_type=", "Reporter"),
                          ("indication_group=", "Reason taken"), ("route_group=", "Route")]:
            if col.startswith(pre): return name
        return "Report details"


    fi = fi.sort_values("mean_abs_shap", ascending=False).reset_index(drop=True)
    fi["family"] = fi["column"].map(family)
    topn = st.slider("Inputs to show", 5, min(30, len(fi)), 12)
    a, b = st.columns([3, 2])
    top = fi.head(topn).iloc[::-1]
    if "push" in fi.columns:
        colors = [ORANGE if v > 0 else BLUE for v in top["push"]]
        sub = "orange = pushes toward serious, blue = pushes away"
    else:
        colors, sub = NAVY, "bar length = share of total importance"
    f = go.Figure(go.Bar(x=top["share_pct"], y=top["feature"], orientation="h", marker_color=colors,
                         text=[f"{v:.1f}%" for v in top["share_pct"]], textposition="outside"))
    f.update_layout(title=f"Top {topn} inputs ({sub})", xaxis_title="Share of total SHAP importance (%)")
    a.plotly_chart(style(f, 120 + 32 * topn), width="stretch")
    fam = fi.groupby("family")["share_pct"].sum().sort_values().reset_index()
    f = go.Figure(go.Bar(x=fam["share_pct"], y=fam["family"], orientation="h", marker_color=NAVY, text=[f"{v:.0f}%" for v in fam["share_pct"]], textposition="outside"))
    f.update_layout(title="Importance by type of information", xaxis_title="Share (%)")
    b.plotly_chart(style(f, 120 + 32 * topn), width="stretch")
    top3 = ", ".join(fi["feature"].head(3))
    se = fam.set_index("family")["share_pct"].get("Side-effect group", 0)
    note(f"The three strongest inputs are: {top3}. Side-effect information explains about {se:.0f}% of the model's behaviour; "
         "drug, age and reporter matter much less. Leakage columns (death, hospitalisation, disability flags) were removed before training.")
    with st.expander("Table"):
        st.dataframe(fi[["feature", "family", "mean_abs_shap", "share_pct"]], hide_index=True, width="stretch")

# ============================================================================
elif page == "Subgroups":
    st.title("How the model behaves across groups")
    dims = {"Drug": "drug", "Age group": "age_group", "Sex": "sex", "Reporter": "reporter_type", "Reason taken": "indication_group", "Year": "year"}
    label = st.selectbox("Group reports by", list(dims))
    col = dims[label]
    rows = []
    for g, d in pred.groupby(col):
        cc = counts(d["y_true"].to_numpy(), d["y_prob"].to_numpy(), thr)
        rows.append({col: str(g), "reports": len(d), "serious_rate": d["y_true"].mean(), "mean_risk_score": d["y_prob"].mean(),
                     "recall": cc["recall"], "precision": cc["precision"], "flagged": cc["flagged"]})
    gd = pd.DataFrame(rows)
    if col == "age_group":
        gd[col] = pd.Categorical(gd[col], AGE_ORDER, ordered=True); gd = gd.sort_values(col)
    elif col == "year":
        gd = gd.sort_values(col)
    else:
        gd = gd.sort_values("reports", ascending=False)
    gd["label"] = [f"{g}<br>n={n:,}" for g, n in zip(gd[col], gd["reports"])]
    a, b = st.columns(2)
    f = go.Figure([go.Bar(x=gd["label"], y=gd["serious_rate"] * 100, name="Actually serious", marker_color=NAVY),
                   go.Bar(x=gd["label"], y=gd["mean_risk_score"] * 100, name="Average risk score", marker_color=ORANGE)])
    f.update_layout(barmode="group", title=f"Actual serious rate vs model score, by {label.lower()}", yaxis_title="%")
    a.plotly_chart(style(f), width="stretch")
    f = go.Figure([go.Bar(x=gd["label"], y=gd["recall"] * 100, name="Recall", marker_color=ORANGE),
                   go.Bar(x=gd["label"], y=gd["precision"] * 100, name="Precision", marker_color=NAVY)])
    f.update_layout(barmode="group", title=f"Recall and precision at threshold {thr:.2f}", yaxis_title="%")
    b.plotly_chart(style(f), width="stretch")
    small = gd[gd["reports"] < SMALL_N][col].astype(str).tolist()
    if small:
        note(f"Groups with fewer than {SMALL_N} reports ({', '.join(small)}) give unstable numbers; do not draw conclusions from them.")
    show = gd.drop(columns="label").rename(columns={col: label})
    st.dataframe(show.style.format({"serious_rate": "{:.1%}", "mean_risk_score": "{:.1%}", "recall": "{:.1%}", "precision": "{:.1%}", "flagged": "{:.1%}", "reports": "{:,}"}),
                 hide_index=True, width="stretch")

# ============================================================================
elif page == "Report lookup":
    st.title("Report lookup")
    st.write("Pick a type of report and see how the model scored similar held-out reports.")
    c = st.columns(3)
    sel = {}
    for i, (lab, col) in enumerate([("Drug", "drug"), ("Age group", "age_group"), ("Sex", "sex"), ("Reporter", "reporter_type"), ("Reason taken", "indication_group")]):
        opts = sorted(pred[col].unique(), key=lambda v: AGE_ORDER.index(v) if col == "age_group" else str(v))
        sel[col] = c[i % 3].multiselect(lab, opts, default=opts)
    yrs = c[2].slider("Year", int(pred.year.min()), int(pred.year.max()), (int(pred.year.min()), int(pred.year.max())))
    m = pd.Series(True, index=pred.index)
    for col, vals in sel.items():
        m &= pred[col].isin(vals)
    m &= pred["year"].between(*yrs)
    d = pred[m]
    if d.empty:
        st.warning("No reports match these filters.")
    else:
        cc = counts(d["y_true"].to_numpy(), d["y_prob"].to_numpy(), thr)
        k = st.columns(5)
        k[0].metric("Matching reports", f"{len(d):,}")
        k[1].metric("Actually serious", f"{d['y_true'].mean():.1%}")
        k[2].metric("Average risk score", f"{d['y_prob'].mean():.1%}")
        k[3].metric("Flagged at threshold", f"{cc['flagged']:.1%}")
        k[4].metric("Recall here", f"{cc['recall']:.1%}")
        if len(d) < SMALL_N:
            note(f"Only {len(d)} reports match; treat these numbers as anecdotal.")
        f = go.Figure()
        for val, name, colr in [(0, "Not serious", NAVY), (1, "Serious", ORANGE)]:
            f.add_trace(go.Histogram(x=d.loc[d.y_true == val, "y_prob"], name=name, marker_color=colr, opacity=0.7, nbinsx=40))
        f.update_layout(barmode="overlay", title="Risk scores for the matching reports", xaxis_title="Risk score", yaxis_title="Reports")
        f.add_vline(x=thr, line_dash="dash", line_color=INK)
        st.plotly_chart(style(f, 330), width="stretch")
        top = d.sort_values("y_prob", ascending=False).head(200)[["primaryid", "caseid", "drug", "age_group", "sex", "reporter_type", "indication_group", "year", "y_prob", "y_true"]]
        top = top.rename(columns={"y_prob": "risk_score", "y_true": "actually_serious"})
        st.subheader("Highest-scored matching reports")
        st.dataframe(top, hide_index=True, width="stretch")
        st.download_button("Download these rows (CSV)", top.to_csv(index=False), "high_risk_reports.csv", "text/csv")

# ============================================================================
else:
    st.title("Insights and decisions")
    order = np.argsort(-p, kind="stable"); ys = y[order]; cum = np.cumsum(ys)
    k20 = int(0.2 * N); found20 = cum[k20 - 1] / ys.sum()
    fi_sorted = fi.sort_values("mean_abs_shap", ascending=False)
    st.subheader("What we found")
    st.markdown(
        f"- At the team threshold ({T0:.2f}) the model catches **{met['recall']:.0%}** of serious reports, but only **{met['precision']:.0%}** of flagged reports are serious "
        f"({met['precision'] / BASE:.1f}x the {BASE:.0%} base rate). It is a good ranker (ROC AUC {met['roc_auc']:.2f}) and a modest classifier.\n"
        f"- Reading the riskiest 20% of reports reaches **{found20:.0%}** of all serious reports.\n"
        f"- The top drivers are **{', '.join(fi_sorted['feature'].head(3))}**.\n"
        "- Scores are inflated by class weighting, so they rank reports well but are not true probabilities.")
    st.subheader("Draft decisions (edit with the team)")
    st.markdown(
        "1. Use the model as a **triage queue**, not an automatic classifier: it ranks reports and humans decide.\n"
        "2. Choose the threshold from **reviewer capacity** using the Review triage page, not from accuracy.\n"
        "3. Do **not** rank drugs by raw % serious: reporter mix differs by drug and the model's drug effect is small next to side-effect information.")
    st.subheader("Limitations")
    st.markdown(
        "- FAERS holds voluntary reports: it shows reporting patterns, not how common an effect really is, and says nothing about causation.\n"
        "- One train/test split and one threshold; precision is low, so most flags are false alarms.\n"
        "- Groups with few reports (for example Under 18) are too small for firm conclusions.")
