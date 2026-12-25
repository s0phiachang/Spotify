"""Steps 1-3: build a dashboard, plant errors in it, and write checks an agent can call.
Put spotify_history.csv in the same folder, then run: python dashboard_checks.py
"""
import pandas as pd

METRICS = ["plays", "minutes", "artists", "skip_rate"]

# The raw file has exact duplicate rows. We drop them and treat the result as the true log.
logs = pd.read_csv("spotify_history.csv").drop_duplicates()
logs["ts"] = pd.to_datetime(logs["ts"])          # timestamps are UTC
logs["date"] = logs["ts"].dt.strftime("%Y-%m-%d")


def summarize(rows, ms_per_minute=60_000):
    return {"plays": len(rows),
            "minutes": round(rows["ms_played"].sum() / ms_per_minute, 2),
            "artists": rows["artist_name"].nunique(),
            "skip_rate": round(float(rows["skipped"].mean()), 4) if len(rows) else 0.0}


def day_rows(date):
    return logs[logs["date"] == date]


# ---- the pipeline bugs we can plant (each gives the wrong numbers for one day) ----
def duplicated_rows(date):
    rows = day_rows(date)
    return summarize(pd.concat([rows, rows.sample(frac=0.3, random_state=1)]))

def missing_platform(date):
    rows = day_rows(date)
    smallest = rows["platform"].value_counts().index[-1]
    return summarize(rows[rows["platform"] != smallest])

def wrong_unit(date):
    return summarize(day_rows(date), ms_per_minute=100_000)

def wrong_timezone(date):
    local = (logs["ts"] - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")
    return summarize(logs[local == date])

BUGS = {f.__name__: f for f in (duplicated_rows, missing_platform, wrong_unit, wrong_timezone)}


def build_dashboard(n_per_bug=6, seed=42):
    dashboard = pd.DataFrame({d: summarize(r) for d, r in logs.groupby("date")}).T
    # only use days busy enough, with 2+ platforms, so every bug changes something
    info = logs.groupby("date").agg(n=("ts", "size"), p=("platform", "nunique"))
    pool = info[(info.n >= 30) & (info.p >= 2)].sample(n_per_bug * 5, random_state=seed).index
    answers = {}
    for i, date in enumerate(pool):
        name = list(BUGS)[i // n_per_bug] if i // n_per_bug < len(BUGS) else "none"
        if name != "none" and matches(BUGS[name](date), dashboard.loc[date]):
            name = "none"                 # the bug changed nothing that day
        if name != "none":
            for metric, value in BUGS[name](date).items():
                dashboard.loc[date, metric] = value
        answers[date] = name
    return dashboard, pd.Series(answers, name="true_cause")


# ---- tools for the agent ----
def matches(a, b):
    return all(abs(a[m] - b[m]) < 0.001 for m in METRICS)

def compare_totals(dashboard, date):
    """Return the metrics where the dashboard disagrees with the raw log."""
    truth, shown = summarize(day_rows(date)), dashboard.loc[date]
    return {m: {"dashboard": float(shown[m]), "raw": truth[m]}
            for m in METRICS if abs(shown[m] - truth[m]) >= 0.001}

def test_cause(dashboard, date, cause):
    """Would this bug reproduce the dashboard's numbers? cause is a key of BUGS."""
    return matches(BUGS[cause](date), dashboard.loc[date])


if __name__ == "__main__":
    dashboard, answers = build_dashboard()
    dashboard.to_csv("dashboard.csv", index_label="date")
    answers.to_csv("answer_key.csv", index_label="date")   # never show this to the agent

    results = []
    for date, truth in answers.items():
        found = [c for c in BUGS if test_cause(dashboard, date, c)] if compare_totals(dashboard, date) else []
        results.append((truth, found[0] if len(found) == 1 else ("none" if not found else "ambiguous")))
    table = pd.DataFrame(results, columns=["true_cause", "diagnosed"])
    print(pd.crosstab(table.true_cause, table.diagnosed))
    print(f"Correct: {(table.true_cause == table.diagnosed).sum()} of {len(table)}")