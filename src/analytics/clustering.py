"""Statistical analysis & clustering (Module 10): KMeans(5) company clusters, profiles, correlation, outliers, portfolio stats.

scikit-learn is used when it can be imported; otherwise a small numpy StandardScaler + KMeans++ gives the same kind of result
(some Windows policies block compiled wheels, as happened with matplotlib).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
N_CLUSTERS, SEED = 5, 42
CLUSTER_FEATURES = {
    "return_on_equity_pct": "ROE",
    "debt_to_equity": "D/E",
    "revenue_cagr_5y": "Revenue CAGR 5Y",
    "fcf_cagr_5y": "FCF CAGR 5Y",
    "operating_profit_margin_pct": "OPM",
}
STAT_KPIS = {
    "return_on_equity_pct": "ROE",
    "roce_pct": "ROCE",
    "net_profit_margin_pct": "Net margin",
    "operating_profit_margin_pct": "OPM",
    "debt_to_equity": "D/E",
    "interest_coverage": "Interest coverage",
    "revenue_cagr_5y": "Revenue CAGR 5Y",
    "pat_cagr_5y": "PAT CAGR 5Y",
    "fcf_conversion_pct": "FCF conversion",
    "composite_quality_score": "Quality score",
}
try:  # optional
    from sklearn.cluster import KMeans as _SkKMeans

    HAVE_SKLEARN = True
except Exception:  # ImportError, blocked DLL, ...
    HAVE_SKLEARN = False


# ---------------------------------------------------------------- numpy fallbacks
def standardise(x: np.ndarray) -> np.ndarray:
    """Zero-mean unit-variance columns (constant columns stay 0)."""
    sd = x.std(axis=0)
    return (x - x.mean(axis=0)) / np.where(sd == 0, 1, sd)


def kmeans_numpy(
    x: np.ndarray, k: int, seed: int = SEED, n_init: int = 10, iters: int = 100
) -> tuple[np.ndarray, np.ndarray, float]:
    """KMeans++ with several restarts. Returns (labels, centroids, inertia)."""
    rng = np.random.default_rng(seed)
    best = (None, None, np.inf)
    for _ in range(n_init):
        cent = [x[rng.integers(len(x))]]
        for _ in range(k - 1):
            d2 = np.min([((x - c) ** 2).sum(axis=1) for c in cent], axis=0)
            cent.append(
                x[rng.choice(len(x), p=d2 / d2.sum())]
                if d2.sum() > 0
                else x[rng.integers(len(x))]
            )
        cent = np.array(cent)
        for _ in range(iters):
            lab = np.argmin(((x[:, None, :] - cent[None]) ** 2).sum(axis=2), axis=1)
            new = np.array(
                [
                    x[lab == j].mean(axis=0) if (lab == j).any() else cent[j]
                    for j in range(k)
                ]
            )
            if np.allclose(new, cent):
                break
            cent = new
        inertia = float(((x - cent[lab]) ** 2).sum())
        if inertia < best[2]:
            best = (lab, cent, inertia)
    return best  # type: ignore[return-value]


def fit_kmeans(x: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray, float]:
    """(labels, centroids, inertia) with scikit-learn when available."""
    if HAVE_SKLEARN:
        m = _SkKMeans(n_clusters=k, n_init=10, random_state=SEED).fit(x)
        return m.labels_, m.cluster_centers_, float(m.inertia_)
    return kmeans_numpy(x, k)


# ---------------------------------------------------------------- pipeline pieces
def prepare_features(
    df: pd.DataFrame, sector_col: str = "broad_sector"
) -> pd.DataFrame:
    """Latest-year feature matrix: missing values -> sector median then global median; winsorise at P5/P95 so a few extreme values don't dominate."""
    f = df[list(CLUSTER_FEATURES)].copy()
    for c in f:
        f[c] = (
            f[c]
            .fillna(f.groupby(df[sector_col])[c].transform("median"))
            .fillna(f[c].median())
        )
        lo, hi = f[c].quantile(0.05), f[c].quantile(0.95)
        f[c] = f[c].clip(lo, hi)
    return f


def name_clusters(centroids_z: np.ndarray) -> dict[int, str]:
    """Descriptive, unique label per cluster from its standardised centroid (order of the features = CLUSTER_FEATURES)."""
    roe, de, growth, fcf, opm = (centroids_z[:, i] for i in range(5))
    k = len(centroids_z)
    names: dict[int, str] = {}
    quality = roe + growth + fcf + opm - de
    rules = [
        ("High-Quality Growth", quality),
        ("Leveraged / Financials", de),
        ("Low-Return Laggards", -(roe + growth + opm)),
        ("High-Margin Compounders", opm + roe),
        ("Cash-Flow Growers", fcf + growth),
    ]
    for label, score in rules:
        for j in np.argsort(-score):
            if int(j) not in names:
                names[int(j)] = label
                break
    for j in range(k):
        names.setdefault(j, "Steady Mid-Growth")
    return names


def cluster_companies(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, list[float]]:
    """Return (cluster_labels, cluster_profile, elbow inertias for k=2..8)."""
    feats = prepare_features(df)
    z = standardise(feats.to_numpy(float))
    labels, cent, _ = fit_kmeans(z, N_CLUSTERS)
    names = name_clusters(cent)
    dist = np.sqrt(((z - cent[labels]) ** 2).sum(axis=1))
    out = pd.DataFrame(
        {
            "company_id": df["company_id"].to_numpy(),
            "cluster_id": labels.astype(int),
            "cluster_name": [names[int(c)] for c in labels],
            "distance_from_centroid": dist.round(3),
        }
    )
    prof = (
        feats.assign(cluster_id=labels, cluster_name=out["cluster_name"].to_numpy())
        .groupby(["cluster_id", "cluster_name"])
        .agg(
            companies=("return_on_equity_pct", "size"),
            **{f"mean_{c}": (c, "mean") for c in CLUSTER_FEATURES},
            **{f"median_{c}": (c, "median") for c in CLUSTER_FEATURES},
        )
        .reset_index()
        .round(2)
    )
    elbow = [fit_kmeans(z, k)[2] for k in range(2, 9)]
    return (
        out.sort_values(["cluster_id", "distance_from_centroid"]).reset_index(
            drop=True
        ),
        prof,
        elbow,
    )


def portfolio_stats(df: pd.DataFrame) -> pd.DataFrame:
    """Distribution table (P10/P25/P50/P75/P90, mean, std) for the 10 core KPIs."""
    rows = []
    for col, label in STAT_KPIS.items():
        s = df[col].dropna()
        q = (
            s.quantile([0.10, 0.25, 0.50, 0.75, 0.90])
            if len(s)
            else pd.Series([np.nan] * 5, index=[0.1, 0.25, 0.5, 0.75, 0.9])
        )
        rows.append(
            dict(
                metric=label,
                column=col,
                n=len(s),
                P10=q.iloc[0],
                P25=q.iloc[1],
                P50=q.iloc[2],
                P75=q.iloc[3],
                P90=q.iloc[4],
                Mean=s.mean() if len(s) else np.nan,
                Std=s.std() if len(s) > 1 else np.nan,
            )
        )
    return pd.DataFrame(rows).round(2)


def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Pearson correlation of the 10 KPIs (pairwise-complete)."""
    c = df[list(STAT_KPIS)].corr(method="pearson")
    c.index = c.columns = list(STAT_KPIS.values())
    return c.round(3)


def detect_outliers(
    df: pd.DataFrame, z_limit: float = 3.0, min_group: int = 4
) -> pd.DataFrame:
    """|Z| > 3 within a sector, per KPI (sectors with fewer than `min_group` values for a KPI are skipped)."""
    rows = []
    for col, label in STAT_KPIS.items():
        for sector, g in df.groupby("broad_sector"):
            s = g[col].dropna()
            if len(s) < min_group or s.std() == 0:
                continue
            mean, std = s.mean(), s.std()
            for cid, v in s.items():
                z = (v - mean) / std
                if abs(z) > z_limit:
                    rows.append(
                        dict(
                            company_id=g.loc[cid, "company_id"],
                            metric=label,
                            value=round(v, 2),
                            z_score=round(z, 2),
                            sector=sector,
                            sector_mean=round(mean, 2),
                            sector_std=round(std, 2),
                        )
                    )
    return pd.DataFrame(
        rows,
        columns=[
            "company_id",
            "metric",
            "value",
            "z_score",
            "sector",
            "sector_mean",
            "sector_std",
        ],
    )


# ---------------------------------------------------------------- PNGs without matplotlib (Pillow)
def _font(size: int):
    from PIL import ImageFont

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def heatmap_png(corr: pd.DataFrame, path: Path) -> None:
    """Correlation heat-map drawn with Pillow (red = -1, white = 0, blue = +1)."""
    from PIL import Image, ImageDraw

    n, cell, left, top = len(corr), 62, 150, 120
    img = Image.new("RGB", (left + n * cell + 30, top + n * cell + 30), "white")
    d, f, fb = ImageDraw.Draw(img), _font(12), _font(17)
    d.text(
        (10, 10),
        "Correlation of 10 KPIs (latest year, Nifty 100)",
        fill="#1F3864",
        font=fb,
    )
    for i, name in enumerate(corr.columns):
        d.text((left + i * cell + 4, top - 22), name[:11], fill="black", font=f)
        d.text((8, top + i * cell + cell // 2 - 6), name, fill="black", font=f)
        for j in range(n):
            v = corr.iloc[i, j]
            if pd.isna(v):
                col, txt = (200, 200, 200), "-"
            else:
                a = min(abs(v), 1.0)
                col = (
                    (255, int(255 - 160 * a), int(255 - 160 * a))
                    if v < 0
                    else (int(255 - 160 * a), int(255 - 110 * a), 255)
                )
                txt = f"{v:.2f}"
            x0, y0 = left + j * cell, top + i * cell
            d.rectangle([x0, y0, x0 + cell - 2, y0 + cell - 2], fill=col)
            d.text((x0 + 14, y0 + cell // 2 - 7), txt, fill="black", font=f)
    path.parent.mkdir(exist_ok=True)
    img.save(path)


def elbow_png(inertias: list[float], path: Path) -> None:
    """Elbow plot (k=2..8) drawn with Pillow."""
    from PIL import Image, ImageDraw

    w, h, m = 640, 380, 60
    img = Image.new("RGB", (w, h), "white")
    d, f = ImageDraw.Draw(img), _font(12)
    d.text((10, 8), "KMeans elbow plot (inertia vs k)", fill="#1F3864", font=_font(16))
    lo, hi = min(inertias), max(inertias)
    pts = [
        (
            m + i * (w - 2 * m) / (len(inertias) - 1),
            h - m - (v - lo) / (hi - lo or 1) * (h - 2 * m - 20),
        )
        for i, v in enumerate(inertias)
    ]
    d.line([(m, h - m), (w - m, h - m)], fill="black")
    d.line([(m, m - 10), (m, h - m)], fill="black")
    d.line(pts, fill="#2E86AB", width=3)
    for i, (x, y) in enumerate(pts):
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill="#1F3864")
        d.text((x - 4, h - m + 6), str(i + 2), fill="black", font=f)
        d.text((x - 12, y - 18), f"{inertias[i]:.0f}", fill="black", font=f)
    d.text((w // 2 - 10, h - 24), "k (clusters); chosen k = 5", fill="black", font=f)
    path.parent.mkdir(exist_ok=True)
    img.save(path)


# ---------------------------------------------------------------- runner
def load_latest(conn: sqlite3.Connection) -> pd.DataFrame:
    """Latest-year ratios joined with sector (one row per company)."""
    return pd.read_sql(
        """SELECT r.*, s.broad_sector FROM financial_ratios r JOIN sectors s ON s.company_id = r.company_id WHERE r.is_latest = 1
                          ORDER BY r.company_id""",
        conn,
    )


def build_clustering(
    db_path: Path = ROOT / "data" / "nifty100.db",
    out_dir: Path = ROOT / "output",
    reports_dir: Path | None = None,
) -> dict:
    """Write the CSV outputs to output/ and elbow_plot.png + correlation_heatmap.png to reports/; store cluster_labels in the DB."""
    out_dir.mkdir(exist_ok=True)
    reports_dir = reports_dir or (
        ROOT / "reports" if out_dir == ROOT / "output" else out_dir
    )
    reports_dir.mkdir(exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        df = load_latest(conn)
        labels, prof, elbow = cluster_companies(df)
        stats, corr, out = (
            portfolio_stats(df),
            correlation_matrix(df),
            detect_outliers(df),
        )
        labels.to_sql("cluster_labels", conn, if_exists="replace", index=False)
    labels.to_csv(out_dir / "cluster_labels.csv", index=False)
    prof.to_csv(out_dir / "cluster_profile.csv", index=False)
    stats.to_csv(out_dir / "portfolio_stats.csv", index=False)
    out.to_csv(out_dir / "outlier_report.csv", index=False)
    corr.to_csv(out_dir / "correlation_matrix.csv")
    heatmap_png(corr, reports_dir / "correlation_heatmap.png")
    elbow_png(elbow, reports_dir / "elbow_plot.png")
    return {
        "companies": len(labels),
        "clusters": labels["cluster_id"].nunique(),
        "sizes": labels["cluster_name"].value_counts().to_dict(),
        "outliers": len(out),
        "engine": "scikit-learn" if HAVE_SKLEARN else "numpy fallback",
    }


if __name__ == "__main__":
    print(build_clustering())
