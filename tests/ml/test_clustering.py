import numpy as np
import pandas as pd

from src.analytics import clustering as cl


def _frame(n=40, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(
        {
            c: rng.normal(size=n) * 10 + 15
            for c in {**cl.STAT_KPIS, **cl.CLUSTER_FEATURES}
        }
    )
    df["company_id"] = [f"C{i}" for i in range(n)]
    df["broad_sector"] = ["A", "B"] * (n // 2)
    return df


def test_standardise_zero_mean_unit_std_and_constant_column():
    z = cl.standardise(np.array([[1.0, 5.0], [2.0, 5.0], [3.0, 5.0]]))
    assert (
        np.allclose(z.mean(axis=0), 0)
        and np.isclose(z[:, 0].std(), 1)
        and np.allclose(z[:, 1], 0)
    )


def test_numpy_kmeans_separates_obvious_blobs_and_is_deterministic():
    rng = np.random.default_rng(1)
    x = np.vstack(
        [
            rng.normal(0, 0.1, (20, 2)),
            rng.normal(5, 0.1, (20, 2)),
            rng.normal((0, 5), 0.1, (20, 2)),
        ]
    )
    lab, cent, inertia = cl.kmeans_numpy(x, 3)
    assert (
        len(set(lab[:20])) == 1
        and len(set(lab[20:40])) == 1
        and len(set(lab)) == 3
        and inertia < 5
    )
    assert (cl.kmeans_numpy(x, 3)[0] == lab).all()


def test_prepare_features_fills_missing_and_winsorises():
    df = _frame()
    df.loc[0, "return_on_equity_pct"] = np.nan
    df.loc[1, "return_on_equity_pct"] = 10_000
    f = cl.prepare_features(df)
    assert not f.isna().any().any() and f["return_on_equity_pct"].max() < 1000


def test_cluster_companies_assigns_everyone_with_unique_names():
    df = _frame(60)
    labels, prof, elbow = cl.cluster_companies(df)
    assert (
        len(labels) == 60
        and labels["cluster_id"].between(0, 4).all()
        and labels["cluster_id"].notna().all()
    )
    assert prof["cluster_name"].is_unique and len(elbow) == 7 and elbow[0] >= elbow[-1]
    assert (labels["distance_from_centroid"] >= 0).all()


def test_name_clusters_picks_expected_roles():
    z = np.array(
        [
            [2, -1, 1.5, 1, 0.5],
            [0, 3, 1, -1, 2],
            [-1.5, 0, -1, -1, -1],
            [0.5, 0, 0, 2, 0],
            [0, 0, 0, 0, 0.1],
        ],
        dtype=float,
    )
    n = cl.name_clusters(z)
    assert (
        n[0] == "High-Quality Growth"
        and n[1] == "Leveraged / Financials"
        and n[2] == "Low-Return Laggards"
        and len(set(n.values())) == 5
    )


def test_sklearn_and_numpy_paths_agree_on_cluster_count(monkeypatch):
    df = _frame(60)
    a = cl.cluster_companies(df)[0]["cluster_id"].nunique()
    monkeypatch.setattr(cl, "HAVE_SKLEARN", False)
    assert cl.cluster_companies(df)[0]["cluster_id"].nunique() == a == 5


def test_portfolio_stats_percentiles_are_ordered():
    s = cl.portfolio_stats(_frame(80))
    assert (
        len(s) == 10
        and (
            (s["P10"] <= s["P25"])
            & (s["P25"] <= s["P50"])
            & (s["P50"] <= s["P75"])
            & (s["P75"] <= s["P90"])
        ).all()
    )


def test_correlation_is_symmetric_with_unit_diagonal():
    c = cl.correlation_matrix(_frame(80))
    assert np.allclose(c.to_numpy(), c.to_numpy().T, equal_nan=True) and np.allclose(
        np.diag(c.to_numpy()), 1
    )


def test_outlier_detection_flags_extreme_value_only():
    rng = np.random.default_rng(3)
    df = pd.DataFrame({c: rng.normal(10, 1, 20) for c in cl.STAT_KPIS})
    df["company_id"], df["broad_sector"] = [f"C{i}" for i in range(20)], "S"
    df.loc[5, "return_on_equity_pct"] = 1000
    out = cl.detect_outliers(df)
    assert out["company_id"].tolist() == ["C5"] and out["metric"].tolist() == ["ROE"]
    assert cl.detect_outliers(
        df.head(3)
    ).empty  # too few companies in the sector -> skipped


def test_png_outputs_are_written(tmp_path):
    cl.heatmap_png(cl.correlation_matrix(_frame(60)), tmp_path / "h.png")
    cl.elbow_png([100, 80, 60, 50, 45, 42, 40], tmp_path / "e.png")
    assert (tmp_path / "h.png").stat().st_size > 2000 and (
        tmp_path / "e.png"
    ).stat().st_size > 1000


# ---- AC-15 on the real database
def test_ac15_all_92_assigned_to_a_cluster(conn):
    d = pd.read_sql("SELECT * FROM cluster_labels", conn)
    assert (
        len(d) == 92
        and d["company_id"].is_unique
        and d["cluster_id"].isin(range(5)).all()
        and d["cluster_id"].notna().all()
    )
    assert d["cluster_name"].notna().all() and d["cluster_name"].nunique() == 5
