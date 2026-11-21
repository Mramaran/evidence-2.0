"""Registration validation and active-fleet estimate."""
import pandas as pd

SEGMENTS = {"e2w", "e3w", "ecar", "ebus", "egoods"}
REQUIRED = ["rto_code", "state", "month", "segment", "registrations"]
KEY = ["rto_code", "segment", "month"]


def validate_registrations(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    out = df.copy()
    out["month"] = out["month"].astype(str)
    bad_month = out.loc[~out["month"].str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])"), "month"]
    if len(bad_month):
        raise ValueError(f"bad month format (need YYYY-MM): {bad_month.iloc[0]!r}")
    bad_seg = out.loc[~out["segment"].isin(SEGMENTS), "segment"]
    if len(bad_seg):
        raise ValueError(f"unknown segment: {bad_seg.iloc[0]!r}")
    regs = pd.to_numeric(out["registrations"], errors="coerce")
    if regs.isna().any():
        raise ValueError(f"registrations is NaN or not numeric: {out.loc[regs.isna(), 'registrations'].iloc[0]!r}")
    if (regs < 0).any():
        raise ValueError(f"negative registrations: {regs[regs < 0].iloc[0]}")
    out["registrations"] = regs
    dup = out.duplicated(KEY, keep=False)
    if dup.any():
        r = out[dup].iloc[0]
        raise ValueError(f"duplicate key: {r['rto_code']}, {r['segment']}, {r['month']}")
    if "imputed" not in out.columns:
        out["imputed"] = False
    out["imputed"] = out["imputed"].astype(bool)

    parts = [out]
    for (rto, seg), g in out.groupby(["rto_code", "segment"]):
        full = pd.period_range(g["month"].min(), g["month"].max(), freq="M").strftime("%Y-%m")
        gap = [m for m in full if m not in set(g["month"])]
        if gap:
            parts.append(pd.DataFrame({
                "rto_code": rto, "state": g["state"].iloc[0], "month": gap,
                "segment": seg, "registrations": 0, "imputed": True}))
    res = pd.concat(parts, ignore_index=True)
    res = res.sort_values(KEY).reset_index(drop=True)
    return res[REQUIRED + ["imputed"] + [c for c in res.columns if c not in REQUIRED + ["imputed"]]]


def active_fleet(reg: pd.DataFrame, as_of: str, scrappage_rate: float) -> pd.Series:
    p = pd.PeriodIndex(reg["month"], freq="M")
    end = pd.Period(as_of, freq="M")
    months = pd.Series([(end - x).n for x in p], index=reg.index)
    keep = months >= 0
    age = months[keep] / 12.0
    alive = reg.loc[keep, "registrations"] * (1 - scrappage_rate) ** age
    return alive.groupby(reg.loc[keep, "segment"]).sum().astype(float)
