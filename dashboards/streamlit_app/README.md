# Streamlit dashboard (DATA 230 Group 4, GLP-1 FAERS)

Interactive ML dashboard. It reads the model results saved by the team notebook
(`notebooks/04b_ml_visuals_rutu.ipynb`, Step 4) from `outputs/ml/`:

| File | Used for |
|---|---|
| `predictions.csv` | Confusion matrix, ROC, PR, calibration, triage, subgroups, report lookup |
| `metrics.csv` | Headline XGBoost metrics |
| `feature_importance.csv` | SHAP importance (plain-English names) |

Pages: Overview, Model performance, Review triage, What drives risk, Subgroups, Report lookup, Insights.

## Run (from the repo root)

```bash
pip install -r dashboards/streamlit_app/requirements.txt
streamlit run dashboards/streamlit_app/app.py
```

Set `DASH_ML_DIR` to read the three CSVs from another folder.

## Course requirement
Streamlit dashboard presented by: <name>. Streamlit dashboard presented by: Karishma Routhu. Power BI dashboard: Sayli. dashboard: <teammate>.
