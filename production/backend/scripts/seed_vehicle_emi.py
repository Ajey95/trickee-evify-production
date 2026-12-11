"""Append a price-based revision to the isolated local demo, preserving all history."""
import argparse
import copy
import csv
import io
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import User
from app.models.finance import FinanceAsset
from app.services.finance_demo import DEALER_DEMO_PARTNER
from app.services.finance_emi import StatementCsv, import_statement, latest
from app.services.finance_loan_estimate import VERSION, CHECKED_ON, default_estimate


def stage(db, admin):
    if get_settings().environment.lower() not in {'demo', 'development', 'test'}:
        raise ValueError('Only an isolated demonstration environment may be changed')
    head = latest(db, DEALER_DEMO_PARTNER)
    if not head or head.summary.get('provenance') != 'declared_scenario':
        raise ValueError('An existing declared demo statement is required; lender records cannot be replaced')
    reference = f'Dealer demo price-based EMI {VERSION} {CHECKED_ON}'
    if head.summary.get('source_ref') == reference:
        return {'status': 'already_present'}
    if head.summary.get('unresolved_omissions'):
        raise ValueError('Review omitted examples before changing the demo')
    rows = copy.deepcopy(head.summary['records'])
    estimates = {}
    for identity in {row['asset_id'] for row in rows}:
        asset = db.get(FinanceAsset, identity)
        if not asset or asset.partner_id != DEALER_DEMO_PARTNER or asset.source != 'dealer-demo-history':
            raise ValueError('Only isolated dealer demo assets may be changed')
        mapping = copy.deepcopy(asset.mapping)
        if mapping.get('dealer_profile', {}).get('provenance') != 'declared_scenario':
            raise ValueError('Only declared demonstration profiles may be changed')
        estimate = default_estimate(mapping)
        if estimate is None:raise ValueError('A vehicle needs an explicit price assumption')
        estimates[identity] = estimate
        mapping['dealer_profile']['loan_estimate'] = estimate
        asset.mapping = mapping
    for row in rows:
        original = Decimal(row['scheduled_amount'])
        scheduled = Decimal(estimates[row['asset_id']]['emi'])
        if original <= 0:raise ValueError('Cannot preserve the payment fraction of a zero instalment')
        # These are labelled synthetic receipts; retain the scenario, not an invented real payment.
        if row['confirmed_paid'] is not None:
            row['confirmed_paid'] = str((Decimal(row['confirmed_paid']) / original * scheduled).quantize(Decimal('.01'), rounding=ROUND_HALF_UP))
        row['scheduled_amount'] = str(scheduled)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader();writer.writerows(rows)
    result = import_statement(db, admin, StatementCsv(
        partner_id=DEALER_DEMO_PARTNER, source_ref=reference,
        source_as_of=datetime.now(timezone.utc), expected_revision=head.id,
        revision_note='Declared examples recalculated from vehicle price assumptions at 23% annual reducing balance, 20% down and 36 months; synthetic payment fractions preserved. Prior statements remain immutable.',
        provenance='declared_scenario', csv_text=out.getvalue()), apply=True)
    return {'status': 'seeded', 'accounts': len(estimates), 'instalments': result['rows'], 'revision': result['revision']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser();parser.add_argument('--database', required=True)
    target = Path(parser.parse_args().database).resolve(strict=True)
    if target.suffix not in {'.sqlite', '.db'}:raise ValueError('An existing local demo SQLite database is required')
    engine = create_engine('sqlite:///' + target.as_posix(), hide_parameters=True)
    with Session(engine) as db:
        admin = db.query(User).filter_by(role='trickee_admin', is_active=True).first()
        if not admin:raise ValueError('An existing administrator is required')
        print(stage(db, admin))
    engine.dispose()
