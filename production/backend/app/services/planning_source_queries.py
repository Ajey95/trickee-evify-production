"""Bounded source projections, shared by SQLite and the restricted PostgreSQL routines.

Amounts in indeterminate legacy ownership chains are suppressed. Candidate keys
come from the date range; latest-as-known ranking precedes effective-value filters.
"""

_JOB = """
WITH candidates AS (
 SELECT j.id FROM finance_earnings_outbox j WHERE j.partner_id=:partner AND j.asset_id=:asset
 AND j.completed_at>=:lo AND j.completed_at<:hi
 UNION
 -- Include a known interval crossing the final boundary even when its completion is excluded.
 SELECT j.id FROM mobile_trip_sessions t JOIN finance_earnings_outbox j
 ON j.origin='mobile_session' AND j.origin_id=t.id AND j.partner_id=:partner AND j.asset_id=:asset
 WHERE t.user_id=:beneficiary AND t.driver_id=:driver AND t.started_at<:hi AND t.ended_at BETWEEN :hi AND :as_of
 AND t.created_at<=:as_of AND j.created_at<=:as_of
 UNION
 SELECT j.id FROM finance_ride_earnings hit JOIN finance_planner_ride_links link ON link.ride_id=hit.ride_id
 JOIN finance_earnings_outbox j ON j.id=link.job_id AND j.partner_id=hit.partner_id AND j.asset_id=hit.asset_id AND j.source=hit.source
 WHERE hit.partner_id=:partner AND hit.asset_id=:asset AND hit.completed_at>=:lo AND hit.completed_at<:hi
 AND hit.created_at<=:as_of AND link.id=(SELECT l.id FROM finance_planner_ride_links l
 WHERE l.job_id=j.id AND {link_known} ORDER BY l.known_at DESC,l.id DESC LIMIT 1)
), owned AS (
 SELECT j.id,j.created_at,j.source,link.ride_id,link.id link_id,link.known_at linked_at,j.completed_at,t.id trip_id,t.vehicle_id,t.started_at,t.ended_at
 FROM candidates k JOIN finance_earnings_outbox j ON j.id=k.id
 LEFT JOIN finance_planner_ride_links link ON link.id=(SELECT l.id FROM finance_planner_ride_links l
 WHERE l.job_id=j.id AND {link_known} ORDER BY l.known_at DESC,l.id DESC LIMIT 1)
 JOIN mobile_trip_sessions t ON j.origin='mobile_session' AND t.id=j.origin_id
 WHERE j.data_tag='finance' AND j.created_at<=:as_of AND t.created_at<=:as_of
 AND t.user_id=:beneficiary AND t.driver_id=:driver
), source AS (
 SELECT o.*,
 (SELECT s.id FROM finance_trip_statements s WHERE s.job_id=o.id AND s.driver_id=:driver
 AND s.data_tag='finance' AND s.partner_id=:partner AND s.asset_id=:asset AND s.created_at<=:as_of
 ORDER BY s.revision DESC LIMIT 1) sid,
 (SELECT b.id FROM finance_ride_earnings b WHERE b.partner_id=:partner AND b.asset_id=:asset
 AND b.data_tag='finance' AND b.source=o.source AND b.ride_id=o.ride_id AND b.created_at<=:as_of
 ORDER BY b.revision DESC LIMIT 1) bid,
 EXISTS(SELECT 1 FROM finance_planner_ride_links match_link JOIN finance_earnings_outbox other ON other.id=match_link.job_id
 LEFT JOIN mobile_trip_sessions t ON
 other.origin='mobile_session' AND t.id=other.origin_id WHERE other.partner_id=:partner AND other.asset_id=:asset
 AND other.source=o.source AND match_link.ride_id=o.ride_id AND other.created_at<=:as_of
 AND match_link.id=(SELECT l.id FROM finance_planner_ride_links l WHERE l.job_id=other.id AND {link_known}
 ORDER BY l.known_at DESC,l.id DESC LIMIT 1)
 AND (t.id IS NULL OR t.user_id<>:beneficiary OR t.driver_id<>:driver)) ambiguous
 FROM owned o
)
SELECT o.id,o.created_at,o.link_id,o.linked_at,o.source,o.ride_id,o.trip_id,o.vehicle_id,o.completed_at,o.started_at,o.ended_at,o.ambiguous,
 s.id sid,s.revision srev,s.created_at sat,s.result,
 CASE WHEN NOT o.ambiguous THEN b.id END bid,CASE WHEN NOT o.ambiguous THEN b.revision END brev,
 CASE WHEN NOT o.ambiguous THEN b.created_at END bat,CASE WHEN NOT o.ambiguous THEN b.completed_at END bday,
 CASE WHEN NOT o.ambiguous THEN CAST(b.payout AS TEXT) END payout,
 CASE WHEN NOT o.ambiguous THEN b.currency END currency,
 CASE WHEN NOT o.ambiguous THEN b.evidence_level END payout_basis
FROM source o LEFT JOIN finance_trip_statements s ON s.id=o.sid LEFT JOIN finance_ride_earnings b ON b.id=o.bid
ORDER BY o.completed_at,o.id
"""


JOB = _JOB.format(link_known="l.known_at<=:as_of")
# SQLite links carry only milliseconds. Even an earlier-looking link in the
# cutoff millisecond could have been recorded after this historical read.
SQLITE_JOB = _JOB.format(link_known="l.known_at<substr(:as_of,1,23)")


def legacy(table, key, fields, *, charged=False):
    keys = ",".join(key)
    join = " AND ".join(f"k.{c}=x.{c}" for c in key)
    owner = "x.created_by=:beneficiary"
    foreign = "u.role='driver' AND x.created_by<>:beneficiary"
    if charged:
        link = """EXISTS (SELECT 1 FROM mobile_charging_sessions c WHERE c.id=x.charging_session_id
                  AND c.user_id=:beneficiary AND c.driver_id=:driver AND c.created_at<=:as_of)"""
        owner = f"(({owner} AND x.charging_session_id IS NULL) OR {link})"
    # A foreign-only chain belongs to the other user. An admin-only chain or mixed
    # chain is evidence of ambiguity; never return its amounts or free text.
    nulls = {"amount": "NUMERIC", "is_void": "BOOLEAN", "payload": "JSON"}
    masked = ", ".join("CAST(NULL AS " + nulls.get(f, "TEXT") + ")" for f in fields)
    affected = " AND ".join(f"z.{c}=h.{c}" for c in key)
    return f"""
    WITH keys AS (SELECT DISTINCT {keys} FROM {table} WHERE partner_id=:partner AND asset_id=:asset
      AND owner_key=:driver AND local_date BETWEEN :start AND :end AND created_at<=:as_of),
    history AS (SELECT x.*,CASE WHEN {owner} THEN 1 ELSE 0 END mine,
      CASE WHEN {foreign} THEN 1 ELSE 0 END other_driver
      FROM keys k JOIN {table} x ON {join} LEFT JOIN users u ON u.id=x.created_by
      WHERE x.partner_id=:partner AND x.asset_id=:asset AND x.owner_key=:driver AND x.data_tag='finance' AND x.created_at<=:as_of),
    ranked AS (SELECT h.*,row_number() OVER (PARTITION BY {keys} ORDER BY revision DESC) rn,
      min(mine) OVER (PARTITION BY {keys}) clean, min(other_driver) OVER (PARTITION BY {keys}) foreign_only
      FROM history h)
    SELECT local_date,clean,id,revision,created_at,
      {", ".join("CASE WHEN clean=1 THEN " + f + " END " + f for f in fields)}
    FROM ranked WHERE rn=1 AND clean=1 AND local_date BETWEEN :start AND :end AND currency=:currency
    UNION ALL
    SELECT h.local_date,0,NULL,z.revision,z.created_at,{masked}
    FROM ranked z JOIN history h ON {affected} WHERE z.rn=1 AND z.clean=0 AND z.foreign_only=0
    AND h.local_date BETWEEN :start AND :end AND h.currency=:currency GROUP BY h.local_date,z.revision,z.created_at
    """


EXPENSE = legacy(
    "finance_expenses",
    ("entry_id",),
    ("entry_id", "category", "amount", "is_void", "charging_session_id"),
    charged=True,
)
COVERAGE = legacy("finance_day_coverage", ("local_date", "currency"), ("payload",))
RECEIPT = """
WITH keys AS (SELECT DISTINCT session_id FROM finance_charging_costs WHERE partner_id=:partner AND asset_id=:asset
 AND local_date BETWEEN :start AND :end AND created_at<=:as_of),
ranked AS (SELECT r.*,row_number() OVER (PARTITION BY r.session_id ORDER BY revision DESC) rn,
 min(CASE WHEN r.user_id=:beneficiary AND r.driver_id=:driver THEN 1 ELSE 0 END)
 OVER (PARTITION BY r.session_id) clean,
 max(CASE WHEN r.user_id=:beneficiary AND r.driver_id=:driver THEN 1 ELSE 0 END)
 OVER (PARTITION BY r.session_id) any_mine FROM keys k JOIN finance_charging_costs r ON r.session_id=k.session_id
 WHERE r.partner_id=:partner AND r.asset_id=:asset AND r.data_tag='finance' AND r.created_at<=:as_of)
SELECT r.id,r.revision,r.created_at,r.local_date,r.status,r.payment,r.basis,r.inputs,r.session_id,
 r.user_id,r.driver_id,r.asset_id,c.vehicle_id,c.trip_session_id,c.started_at,c.ended_at FROM ranked r
JOIN mobile_charging_sessions c ON c.id=r.session_id AND c.user_id=:beneficiary AND c.driver_id=:driver
WHERE rn=1 AND clean=1 AND local_date BETWEEN :start AND :end AND c.created_at<=:as_of
UNION ALL
SELECT NULL,q.revision,q.created_at,q.local_date,'ambiguous',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL
FROM (SELECT DISTINCT r.revision,r.created_at,h.local_date FROM ranked r JOIN ranked h ON h.session_id=r.session_id
 WHERE r.rn=1 AND r.any_mine=1 AND h.local_date BETWEEN :start AND :end AND (r.clean=0 OR NOT EXISTS
 (SELECT 1 FROM mobile_charging_sessions c WHERE c.id=r.session_id AND c.user_id=:beneficiary AND c.driver_id=:driver
 AND c.created_at<=:as_of))) q
"""
QUERIES = {"jobs": JOB, "expenses": EXPENSE, "coverage": COVERAGE, "receipts": RECEIPT}
