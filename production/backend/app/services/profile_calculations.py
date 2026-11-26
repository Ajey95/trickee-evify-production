"""Pure formula shared by live profiles and finance; no database reads or seeds."""


def battery_operating_risk(
    low_soc_pct: float, regen_pct: float, avg_temp: float, avg_current: float
) -> int:
    return min(
        100,
        round(
            low_soc_pct * 1.1
            + max(0.0, 25.0 - regen_pct) * 0.7
            + max(0.0, avg_temp - 48.0) * 1.5
            + max(0.0, avg_current - 8.0) * 4.0
        ),
    )
