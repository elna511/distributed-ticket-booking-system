"""Builds all graphs for the report from files in results/.  Usage: python plot_results.py"""
import os, glob, re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = "results"
os.makedirs(R, exist_ok=True)

# 1) DB-level load tests: results/load_results*.csv (direct SQL test and/or Member 4's real module)
for p in sorted(glob.glob(f"{R}/load_results*.csv")):
    tag = os.path.splitext(os.path.basename(p))[0]
    d = pd.read_csv(p)
    for metric, title in (("rps", "Throughput (requests/s)"), ("p95", "p95 latency (ms)")):
        plt.figure(figsize=(7, 4))
        for name, g in d.groupby("scenario"):
            plt.plot(g["concurrency"], g[metric], marker="o", label=name)
        plt.xlabel("Concurrent clients"); plt.ylabel(title); plt.title(f"{title} - {tag}")
        plt.grid(alpha=.3); plt.legend()
        plt.tight_layout(); plt.savefig(f"{R}/{tag}_{metric}.png", dpi=150); plt.close()
    print(f"saved {tag}_rps.png, {tag}_p95.png")

# 2) Locust (API) runs: results/api_<N>users_stats.csv
rows = []
for f in glob.glob(f"{R}/api_*users_stats.csv"):
    m = re.search(r"api_(\d+)users", f)
    s = pd.read_csv(f)
    a = s[s["Name"] == "Aggregated"].iloc[0]
    rows.append(dict(users=int(m.group(1)), rps=a["Requests/s"], p95=a["95%"],
                     failures=a["Failure Count"], requests=a["Request Count"]))
if rows:
    d = pd.DataFrame(rows).sort_values("users")
    print(d.to_string(index=False))
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].plot(d["users"], d["rps"], marker="o"); ax[0].set_title("API throughput (req/s)"); ax[0].set_xlabel("Users")
    ax[1].plot(d["users"], d["p95"], marker="o", color="tab:red"); ax[1].set_title("API p95 latency (ms)"); ax[1].set_xlabel("Users")
    for x in ax: x.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(f"{R}/api_scaling.png", dpi=150); plt.close()
    print("saved api_scaling.png")

# 3) Node failure timeline
for p in sorted(glob.glob(f"{R}/failure_events*.csv")):
    sfx = os.path.basename(p)[len("failure_events"):-4]
    e = pd.read_csv(p)
    e["sec"] = e["t"].astype(int)
    ok = e[e["status"] == "success"].groupby("sec").size()
    err = e[e["status"] == "error"].groupby("sec").size()
    lat = e[e["status"] == "success"].groupby("sec")["latency_ms"].mean()
    idx = range(0, int(e["t"].max()) + 1)
    ok, err, lat = ok.reindex(idx, fill_value=0), err.reindex(idx, fill_value=0), lat.reindex(idx)
    mp = f"{R}/failure_markers{sfx}.csv"
    mk = pd.read_csv(mp) if os.path.exists(mp) else pd.DataFrame(columns=["t", "event"])
    fig, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    ax[0].plot(idx, ok.values, label="successful ops/s", color="tab:green")
    ax[0].plot(idx, err.values, label="failed ops/s", color="tab:red")
    ax[1].plot(idx, lat.values, color="tab:blue")
    ax[0].set_ylabel("operations / second"); ax[1].set_ylabel("avg latency (ms)"); ax[1].set_xlabel("time (s)")
    for _, m in mk.iterrows():
        for x in ax:
            x.axvline(m["t"], color="black", ls="--", alpha=.6)
        ax[0].text(m["t"], ax[0].get_ylim()[1] * 0.95, " " + m["event"], rotation=90, va="top")
    ax[0].legend(); ax[0].set_title("Behaviour during node failure and recovery")
    for x in ax: x.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(f"{R}/failure_timeline{sfx}.png", dpi=150); plt.close()
    tot = len(e); bad = int((e["status"] == "error").sum())
    print(f"saved failure_timeline{sfx}.png  (operations={tot}, failed={bad}, retries_total={int(e['retries'].sum())})")
