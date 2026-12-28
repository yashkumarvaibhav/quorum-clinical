"""Reserve public demo examples with the same two counts and shared release ledger."""

from psycopg.types.json import Jsonb

from .plan import BRIEF, Plan
from .store import connect


def threshold(value):
    return dict(BRIEF, all=[BRIEF["all"][0], dict(BRIEF["all"][1], value=value)])


def examples(site, public=False):
    """Called only for an explicit synthetic demo, before it accepts requests."""
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(4,hashtext(%s::text))", (site,))
        if db.execute(
            "SELECT count_revision FROM quorum_private.sites WHERE hospital=%s", (site,)
        ).fetchone() != (2,):
            if public:
                raise ValueError("unrecognized projection")
            return None
        return reserve(db, site, public)


def reserve(db, site, public):
    def evaluate(plan):
        payload = Jsonb(Plan.parse(plan).payload())
        # Restarts do not append duplicate decisions. Only reuse the same
        # example for this exact verified load and unit review.
        prior = db.execute(
            """
            SELECT d.reason, cardinality(r.members) FROM quorum_private.decisions d
            JOIN quorum_private.current_review c USING(hospital,report,revision)
            JOIN quorum_private.sites h ON h.hospital=d.hospital AND h.snapshot_digest=d.snapshot
            LEFT JOIN quorum_private.releases r ON d.release_id=r.id AND r.hospital=d.hospital
            WHERE d.hospital=%s AND d.source IN ('load','example','public_example') AND d.plan=%s
            ORDER BY d.seq DESC LIMIT 1""",
            (site, payload),
        ).fetchone()
        if prior and prior[0] != "membership_mismatch":
            reason, members = prior
            count = members if reason == "released" else None
        else:
            result = db.execute(
                "SELECT quorum_private.decide(%s,%s,%s)",
                (site, payload, "public_example" if public else "example"),
            ).fetchone()[0]
            if result["status"] == "unavailable":
                raise ValueError("example failed independent verification")
            count = result.get("count")
        if count is None:
            reason = (
                db.execute(
                    """SELECT reason FROM quorum_private.decisions WHERE hospital=%s AND plan=%s
                ORDER BY seq DESC LIMIT 1""",
                    (site, payload),
                ).fetchone()[0]
                if not prior
                else prior[0]
            )
            return {
                "kind": "withheld",
                "comparison": reason in ("small_difference", "small_combination"),
            }
        if count < 10:
            raise ValueError("invalid release")
        return {"kind": "released", "count": count, "recount": count}

    # Reserve the reference first, then the displayed comparisons, then
    # the remaining slider stops in a fixed order. Never publish a near miss.
    standard = evaluate(BRIEF)
    evaluate(threshold("5.8"))
    evaluate(threshold("9"))
    published = [
        standard,
        evaluate({"anchor": {"drug": "insulin"}, "min_age": 18}),
        evaluate(dict(BRIEF, all=[dict(BRIEF["all"][1], value="9")])),
        evaluate({"all": [BRIEF["all"][0]]}),
    ]
    slider = {str(i): evaluate(threshold(str(i / 10))) for i in range(50, 91)}
    panels = db.execute(
        """SELECT panels,original_gap,proposed_gap FROM quorum_private.panel_stats
        JOIN quorum_private.current_review USING(hospital,report)
        WHERE hospital=%s AND panels>=10""",
        (site,),
    ).fetchone()
    population = db.execute(
        """SELECT count(DISTINCT patient) FROM quorum_private.records
        WHERE hospital=%s AND source='patients'""",
        (site,),
    ).fetchone()[0]
    return {
        "published": published,
        "slider": slider,
        "changed": {"kind": "mismatch"},
        "population": population if population >= 10 else None,
        "protein": {
            "panels": panels[0],
            "originalGap": round(panels[1], 2),
            "proposedGap": round(panels[2], 2),
        }
        if panels
        else None,
    }
