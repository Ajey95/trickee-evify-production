"""Physical service validation without returning another partner's service records."""

from sqlalchemy import Date, Numeric, bindparam, text


def validation_sql(pg):
    lhs = "p_day-h.serviced_on" if pg else "julianday(p_day)-julianday(h.serviced_on)"
    # Preserve the original within-day position of a key when later revisions are appended.
    return f"""WITH history AS (
        SELECT r.*,row_number() OVER (PARTITION BY record_key ORDER BY revision DESC) latest,
            first_value(created_at) OVER (PARTITION BY record_key ORDER BY revision) first_at,
            first_value(id) OVER (PARTITION BY record_key ORDER BY revision) first_id
        FROM programme_services r WHERE vehicle_id=p_vehicle),
    heads AS (SELECT history.*,row_number() OVER (ORDER BY first_at,first_id) position FROM history WHERE latest=1),
    target AS (SELECT * FROM heads WHERE record_key=p_key)
    SELECT t.id previous_id,coalesce(t.revision,0) revision,
        (p_km IS NULL OR (NOT t.is_void AND t.serviced_on=p_day AND t.odometer_km=p_km) OR NOT EXISTS(
            SELECT 1 FROM heads h WHERE h.record_key<>p_key AND NOT h.is_void AND h.odometer_km IS NOT NULL
            AND ((({lhs})*(p_km-h.odometer_km)<0) OR
                (p_day=h.serviced_on AND ((h.position<coalesce(t.position,9223372036854775807) AND p_km<h.odometer_km)
                    OR (h.position>t.position AND p_km>h.odometer_km))) OR
                abs(p_km-h.odometer_km)>500*(abs({lhs})+1)))) mileage_valid
    FROM (SELECT 1) input LEFT JOIN target t ON true"""


def validation(db, scope, cmd):
    params = dict(
        p_vehicle=scope.vehicle_id,
        p_key=cmd.record_key,
        p_day=cmd.serviced_on,
        p_km=cmd.odometer_km,
    )
    if db.get_bind().dialect.name == "postgresql":
        return db.scalar(
            text("SELECT programme_service_validation(:p_vehicle,:p_key,:p_day,:p_km)"),
            params,
        )
    import re

    sql = re.sub(r"\bp_(vehicle|key|day|km)\b", r":p_\1", validation_sql(False))
    return (
        db.execute(
            text(sql).bindparams(
                bindparam("p_day", type_=Date()), bindparam("p_km", type_=Numeric())
            ),
            params,
        )
        .mappings()
        .one()
    )
