import React, {useRef, useState} from 'react';
import {Alert, Linking, Text, TouchableOpacity, View} from 'react-native';
import {
  EarningsButton,
  EarningsChoice,
  EarningsField,
  earningMoney,
  earningsStyles as s,
} from './EarningsControls';
import {
  chargingCommand,
  chargingEstimateReasonRequired,
  type ChargingCorrection,
} from '../services/chargingFinance';
import {
  economicsActionId,
  readEconomicsQueue,
  submitEconomics,
  type QueuedEconomics,
} from '../services/economicsQueue';
import type {
  ChargingCostMode,
  ChargingCostView,
} from '../services/economicsTypes';

const statuses = {
  pending: 'Estimate pending',
  unavailable: 'Estimate unavailable',
  estimated: 'Estimated purchase',
  manual: 'Reported payment',
  excluded: 'Excluded from charging costs',
};
const priceSources = {
  reviewed_tariff: 'Reviewed charging tariff',
  manual: 'Reported payment',
  google_search: 'Google source investigation',
  pending: 'Awaiting price review',
  unavailable: 'Price source unavailable',
};
const energySources = {
  driver_reported: 'reported meter reading',
  battery_capacity_soc: 'estimated from battery capacity and charge level',
  charging_telemetry: 'estimated from charging telemetry',
};
const emptyForm: ChargingCorrection = {
  amount: '',
  note: '',
  kwh: '',
  latitude: '',
  longitude: '',
};

export function chargingSessionLabel(
  receipt: ChargingCostView,
  position: number,
) {
  const {station_name: station, area, latitude, longitude} = receipt.location;
  const place =
    [station, area].filter(Boolean).join(' · ') ||
    (latitude != null && longitude != null
      ? `${latitude.toFixed(4)}, ${longitude.toFixed(4)}`
      : 'Location unavailable');
  return `Charge ${position} · ${place}`;
}

function SourceLink({label, url}: {label: string; url?: string | null}) {
  if (!url || !/^https:\/\/[^/\s?#@]+(?:[/?#]|$)/i.test(url)) return null;
  return (
    <TouchableOpacity
      accessibilityRole="link"
      onPress={() => {
        Linking.openURL(url).catch(() =>
          Alert.alert('Could not open this link'),
        );
      }}>
      <Text style={s.link}>{label}</Text>
    </TouchableOpacity>
  );
}

export function touchesChargingSession(
  item: QueuedEconomics,
  receipt: ChargingCostView,
) {
  return (
    item.body.asset_id === receipt.asset_id &&
    ((item.kind === 'charging' && item.sessionId === receipt.session_id) ||
      (item.kind === 'expense' &&
        (item.body.charging_session_id === receipt.session_id ||
          (!!receipt.linked_expense_id &&
            item.body.entry_id === receipt.linked_expense_id))))
  );
}

export function ChargingReceipt({
  receipt,
  label,
  userId,
  token,
  pending,
  isCurrent,
  onChanged,
}: {
  receipt: ChargingCostView;
  label: string;
  userId: string;
  token: string;
  pending: boolean;
  isCurrent: () => boolean;
  onChanged: () => void;
}) {
  const [mode, setMode] = useState<ChargingCostMode | null>(null);
  const [form, setForm] = useState<ChargingCorrection>(emptyForm);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const {location, currency} = receipt;
  const reasonRequired =
    mode !== 'estimate' || chargingEstimateReasonRequired(receipt, form);
  const paymentsLocked = !!receipt.linked_expense_id;
  const searchLocation =
    [location.station_name, location.area].filter(Boolean).join(' ') ||
    (location.latitude != null && location.longitude != null
      ? `${location.latitude},${location.longitude}`
      : '');
  const search = searchLocation
    ? `https://www.google.com/search?q=${encodeURIComponent(
        searchLocation + ' EV charging tariff',
      )}`
    : undefined;

  function open(next: ChargingCostMode) {
    setForm({
      ...emptyForm,
      amount:
        next === 'manual' &&
        receipt.status === 'manual' &&
        receipt.amount != null
          ? String(receipt.amount)
          : '',
    });
    setError('');
    setMode(next);
  }

  async function save() {
    if (!mode || saving.current || pending || !isCurrent()) return;
    saving.current = true;
    setBusy(true);
    setError('');
    let attempted = false;
    try {
      const command = chargingCommand(receipt, mode, form, economicsActionId());
      const existing = await readEconomicsQueue(userId);
      if (!isCurrent()) return;
      if (existing.some(item => touchesChargingSession(item, receipt))) {
        throw new Error(
          'A change for this charge is already saved on this device. Sync or review it first.',
        );
      }
      attempted = true;
      await submitEconomics(userId, token, command, isCurrent);
      const waiting = (await readEconomicsQueue(userId)).find(
        item => item.id === command.body.action_id,
      );
      if (!isCurrent()) return;
      if (waiting?.status === 'needs_review') {
        setError(waiting.lastError || 'This change is saved for review.');
      } else {
        setMode(null);
        Alert.alert(
          waiting ? 'Saved on this device' : 'Charging cost updated',
          waiting
            ? 'Your change will sync when your connection and account are available.'
            : undefined,
        );
      }
    } catch (e) {
      if (isCurrent())
        setError(
          e instanceof Error ? e.message : 'Could not save the charging cost.',
        );
    } finally {
      saving.current = false;
      if (isCurrent()) {
        setBusy(false);
        if (attempted) onChanged();
      }
    }
  }

  const field = (name: keyof ChargingCorrection) => (value: string) =>
    setForm(previous => ({...previous, [name]: value}));
  return (
    <View style={[s.divider, {gap: 8}]}>
      <Text style={s.text}>{label}</Text>
      <Text style={s.subtitle}>
        {receipt.local_date} · {statuses[receipt.status]}
      </Text>
      {receipt.status !== 'excluded' && (
        <Text style={s.text}>{earningMoney(receipt.amount, currency)}</Text>
      )}
      <Text style={s.subtitle}>
        {receipt.energy_kwh == null
          ? 'Purchased energy unavailable'
          : `${receipt.energy_kwh.toLocaleString('en-IN', {
              maximumFractionDigits: 6,
            })} kWh purchased`}
        {receipt.energy_source
          ? ` · ${energySources[receipt.energy_source]}`
          : ''}
      </Text>
      {receipt.unit_price_per_kwh != null && (
        <Text style={s.subtitle}>
          {currency}{' '}
          {receipt.unit_price_per_kwh.toLocaleString('en-IN', {
            maximumFractionDigits: 4,
          })}{' '}
          per kWh
          {receipt.session_fee != null
            ? ` · Session fee ${earningMoney(receipt.session_fee, currency)}`
            : ''}
        </Text>
      )}
      {receipt.charging_efficiency != null &&
        receipt.energy_source !== 'driver_reported' && (
          <Text style={s.small}>
            Charging efficiency used for the estimate{' '}
            {receipt.charging_efficiency * 100}%
          </Text>
        )}
      <Text style={s.small}>
        {receipt.source === 'manual' && receipt.source_url
          ? 'Reviewed tariff reference for this payment'
          : priceSources[receipt.source]}
        {receipt.source_checked_on
          ? ` · Checked ${receipt.source_checked_on}`
          : ''}
      </Text>
      {receipt.estimated_amount != null &&
        (receipt.status !== 'estimated' ||
          receipt.estimated_amount !== receipt.amount ||
          (receipt.estimated_currency ?? currency) !== currency ||
          !!receipt.correction_note) && (
          <Text style={s.subtitle}>
            Original estimate{' '}
            {earningMoney(
              receipt.estimated_amount,
              receipt.estimated_currency ?? currency,
            )}
          </Text>
        )}
      {receipt.correction_note && (
        <Text style={s.small}>
          Correction reason · {receipt.correction_note}
        </Text>
      )}
      {receipt.reason && receipt.reason !== receipt.correction_note && (
        <Text style={s.small}>{receipt.reason}</Text>
      )}
      <SourceLink
        label="Open reviewed tariff source"
        url={receipt.source_url}
      />
      <View style={s.choices}>
        <SourceLink
          label="Open charging location on Maps"
          url={location.maps_url}
        />
        <SourceLink label="Search for station tariffs" url={search} />
      </View>
      {receipt.can_edit && (
        <>
          {paymentsLocked && (
            <Text style={s.small}>
              Void the linked payment under Expenses for {receipt.local_date}{' '}
              before refreshing or excluding this charge.
            </Text>
          )}
          {!receipt.can_estimate && (
            <Text style={s.small}>
              Refreshing an estimate requires the current finance enrollment.
            </Text>
          )}
          {pending && (
            <Text style={s.accent}>
              Charging change saved on this device. See Saved submissions.
            </Text>
          )}
          <View style={s.choices}>
            <EarningsButton
              label={paymentsLocked ? 'Correct payment' : 'Enter paid amount'}
              disabled={pending || busy}
              onPress={() => open('manual')}
            />
            <EarningsButton
              label={
                receipt.status === 'excluded'
                  ? 'Restore estimate'
                  : 'Refresh estimate'
              }
              disabled={
                pending || busy || paymentsLocked || !receipt.can_estimate
              }
              onPress={() => open('estimate')}
            />
            {receipt.status !== 'excluded' && (
              <EarningsButton
                label="Exclude charge"
                disabled={pending || busy || paymentsLocked}
                onPress={() => open('exclude')}
              />
            )}
          </View>
          {mode && (
            <View style={[s.divider, {gap: 12}]}>
              {mode === 'manual' && (
                <EarningsField
                  label={`Paid amount (${currency})`}
                  value={form.amount}
                  onChange={field('amount')}
                  numeric
                />
              )}
              {mode !== 'exclude' && (
                <>
                  {!form.clearMeter && (
                    <EarningsField
                      label="Purchased meter kWh (optional)"
                      value={form.kwh}
                      onChange={field('kwh')}
                      numeric
                    />
                  )}
                  {receipt.energy_source === 'driver_reported' && (
                    <EarningsChoice
                      label="Reported meter reading"
                      value={form.clearMeter ? 'clear' : 'keep'}
                      onChange={value =>
                        setForm(previous => ({
                          ...previous,
                          clearMeter: value === 'clear',
                        }))
                      }
                      options={[
                        {value: 'keep', label: 'Keep or correct'},
                        {value: 'clear', label: 'Clear reading'},
                      ]}
                    />
                  )}
                  {(location.place_id || location.station_name) && (
                    <EarningsChoice
                      label="Recorded station identity"
                      value={form.stationDecision ?? ''}
                      onChange={value =>
                        setForm(previous => ({
                          ...previous,
                          stationDecision: value === 'keep' ? 'keep' : 'clear',
                        }))
                      }
                      options={[
                        {value: 'keep', label: 'Confirm recorded station'},
                        {value: 'clear', label: 'Remove station details'},
                      ]}
                    />
                  )}
                  <Text style={s.small}>
                    Leave coordinates blank to keep the recorded location.
                    Changes apply to the cost record.
                  </Text>
                  <EarningsField
                    label="Corrected latitude (optional)"
                    value={form.latitude}
                    onChange={field('latitude')}
                  />
                  <EarningsField
                    label="Corrected longitude (optional)"
                    value={form.longitude}
                    onChange={field('longitude')}
                  />
                </>
              )}
              <EarningsField
                label={
                  reasonRequired
                    ? 'Correction reason'
                    : 'Correction reason (optional)'
                }
                value={form.note}
                onChange={field('note')}
              />
              <View style={s.choices}>
                <EarningsButton
                  label={
                    mode === 'manual'
                      ? 'Save payment'
                      : mode === 'exclude'
                      ? 'Confirm exclusion'
                      : receipt.status === 'excluded'
                      ? 'Confirm restore estimate'
                      : 'Run estimate'
                  }
                  busy={busy}
                  disabled={pending}
                  onPress={() => {
                    void save();
                  }}
                />
                <EarningsButton
                  label="Cancel"
                  disabled={busy}
                  onPress={() => {
                    setMode(null);
                    setError('');
                  }}
                />
              </View>
            </View>
          )}
          {error ? (
            <Text accessibilityRole="alert" style={s.error}>
              {error}
            </Text>
          ) : null}
        </>
      )}
    </View>
  );
}
