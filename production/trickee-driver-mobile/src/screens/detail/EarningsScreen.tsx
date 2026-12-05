import React, {useCallback, useEffect, useState, useRef} from 'react';
import {
  View,
  Text,
  ScrollView,
  RefreshControl,
  Switch,
  AppState,
  Alert,
  TouchableOpacity,
  ActivityIndicator,
} from 'react-native';
import NetInfo from '@react-native-community/netinfo';
import {useFocusEffect} from '@react-navigation/native';
import DetailHeader from '../../components/DetailHeader';
import TripEarningsSheet from '../../components/TripEarningsSheet';
import {
  EarningsField,
  EarningsChoice,
  EarningsButton,
  earningsStyles as s,
  earningMoney,
  earningsDay,
} from '../../components/EarningsControls';
import {useAuth} from '../../context/AuthContext';
import {
  loadEconomicsContext,
  loadEconomicsDay,
} from '../../services/economicsCache';
import {
  economicsActionId,
  submitEconomics,
  flushEconomics,
  readEconomicsQueue,
  retryEconomics,
  removeEconomicsCopy,
  type QueuedEconomics,
} from '../../services/economicsQueue';
import type {
  DriverFinanceAsset,
  EconomicsData,
  DailyEconomics,
  TripEconomics,
  WorkExpense,
  EconomicsCommand,
} from '../../services/economicsTypes';
import {ApiError} from '../../services/api';

function previousDay(day: string, count: number) {
  const d = new Date(day + 'T12:00:00Z');
  d.setUTCDate(d.getUTCDate() - count);
  return d.toISOString().slice(0, 10);
}
export default function EarningsScreen() {
  const {user, token, restore} = useAuth();
  const [assets, setAssets] = useState<DriverFinanceAsset[]>([]),
    [assetId, setAssetId] = useState(''),
    [day, setDay] = useState(''),
    [dayInput, setDayInput] = useState(''),
    [period, setPeriod] = useState('day'),
    [currency, setCurrency] = useState('INR'),
    [data, setData] = useState<EconomicsData | null>(null),
    [dataUser, setDataUser] = useState(''),
    [contextUser, setContextUser] = useState(''),
    [queue, setQueue] = useState<QueuedEconomics[]>([]),
    [error, setError] = useState(''),
    [loading, setLoading] = useState(false),
    [offline, setOffline] = useState(false),
    [trip, setTrip] = useState<TripEconomics | null>(null),
    [syncing, setSyncing] = useState(false),
    [revision, setRevision] = useState(0);
  const active = useRef('');
  const mounted = useRef(true);
  const loadSequence = useRef(0);
  const actorKey = `${user?.id}:${token}:${assetId}:${day}:${period}`;
  active.current = actorKey;
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const asset = assets.find(a => a.id === assetId);
  const start = day && period === 'week' ? previousDay(day, 6) : day;
  useEffect(() => {
    if (!user || !token) return;
    let live = true;
    setContextUser('');
    setData(null);
    setQueue([]);
    setError('');
    loadEconomicsContext(user.id, token)
      .then(result => {
        if (!live) return;
        setAssets(result.data.assets);
        setContextUser(user.id);
        setOffline(result.cached);
        setAssetId(current =>
          result.data.assets.some(a => a.id === current)
            ? current
            : result.data.assets[0]?.id || '',
        );
        const today = earningsDay(
          new Date().toISOString(),
          result.data.assets[0]?.timezone,
        );
        setDay(today);
        setDayInput(today);
        setTrip(null);
      })
      .catch(e => {
        if (live) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [user?.id, token]);
  const load = useCallback(async () => {
    if (!user || !token || !assetId || !day || contextUser !== user.id) return;
    const actor = user.id;
    const key = actorKey;
    const sequence = ++loadSequence.current;
    const live = () =>
      mounted.current &&
      active.current === key &&
      loadSequence.current === sequence;
    setLoading(true);
    try {
      const [result, waiting] = await Promise.all([
        loadEconomicsDay(actor, token, assetId, start, day),
        readEconomicsQueue(actor),
      ]);
      if (!live()) return;
      setData(result.data);
      setDataUser(actor);
      setQueue(waiting);
      setOffline(result.cached);
      setCurrency(current =>
        result.data.totals.some(r => r.currency === current)
          ? current
          : result.data.totals[0]?.currency || 'INR',
      );
      setError('');
    } catch (e) {
      if (live())
        setError(e instanceof Error ? e.message : 'Could not load earnings');
    } finally {
      if (live()) setLoading(false);
    }
  }, [user, token, assetId, start, day, contextUser, actorKey]);
  useEffect(() => {
    void load();
  }, [load, revision]);
  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );
  const sync = useCallback(async () => {
    if (!user || !token || contextUser !== user.id) return;
    const key = actorKey;
    const live = () => mounted.current && active.current === key;
    setSyncing(true);
    try {
      const result = await flushEconomics(user.id, token);
      const waiting = await readEconomicsQueue(user.id);
      if (!live()) return;
      setQueue(waiting);
      if (result.authRequired) {
        setError('Sign in again to sync your saved earnings.');
        await restore();
      } else await load();
    } catch (e) {
      if (live())
        setError(
          e instanceof Error
            ? e.message
            : 'Pending entries are retained on this device',
        );
    } finally {
      if (live()) setSyncing(false);
    }
  }, [user, token, restore, load, actorKey, contextUser]);
  useEffect(() => {
    const off = NetInfo.addEventListener(network => {
      if (network.isConnected) void sync();
    });
    const app = AppState.addEventListener('change', state => {
      if (state === 'active') void sync();
    });
    return () => {
      off();
      app.remove();
    };
  }, [sync]);
  const valid =
    dataUser === user?.id &&
    contextUser === user?.id &&
    data?.asset_id === assetId &&
    data.start_date === start &&
    data.end_date === day
      ? data
      : null;
  const total = valid?.totals.find(r => r.currency === currency);
  const rows = valid?.daily.filter(r => r.currency === currency) || [];
  const chart = valid?.chart_daily.filter(r => r.currency === currency) || [];
  const currentRow = rows.find(row => row.date === day);
  const maxNet = Math.max(1, ...chart.map(row => Math.abs(row.net || 0)));
  function remove(item: QueuedEconomics) {
    if (!user) return;
    Alert.alert(
      'Remove this local copy?',
      'This does not undo entries already saved on the server. Keep the copy if you need it for a correction.',
      [
        {text: 'Keep', style: 'cancel'},
        {
          text: 'Remove local copy',
          style: 'destructive',
          onPress: () => {
            removeEconomicsCopy(user.id, item.id)
              .then(() => setRevision(n => n + 1))
              .catch(e => setError(e.message));
          },
        },
      ],
    );
  }
  return (
    <View style={s.page}>
      <DetailHeader
        title="Daily earnings"
        subtitle="Work income, costs and energy efficiency"
      />
      <ScrollView
        contentContainerStyle={s.content}
        keyboardShouldPersistTaps="handled"
        refreshControl={
          <RefreshControl
            refreshing={loading}
            onRefresh={() => {
              void sync();
            }}
          />
        }>
        {error ? (
          <Text accessibilityRole="alert" style={s.error}>
            {error}
          </Text>
        ) : null}
        {offline && (
          <Text style={s.accent}>
            Last saved view · pending entries are not included until synced.
          </Text>
        )}
        {contextUser === user?.id && assets.length > 0 && (
          <EarningsChoice
            label="Finance vehicle"
            value={assetId}
            onChange={id => {
              setAssetId(id);
              setTrip(null);
            }}
            options={assets.map(a => ({
              value: a.id,
              label: `${a.label} · ${a.partner_name}`,
            }))}
          />
        )}
        {contextUser === user?.id && assets.length === 0 && (
          <View style={s.card}>
            <Text style={s.title}>No finance enrollment</Text>
            <Text style={s.subtitle}>
              Your administrator needs to assign your driver profile and vehicle
              to an active finance company.
            </Text>
          </View>
        )}
        {asset && contextUser === user?.id && (
          <>
            <Text style={s.small}>Work dates use {asset.timezone}.</Text>
            <EarningsField
              label="Work day (YYYY-MM-DD)"
              value={dayInput}
              onChange={setDayInput}
            />
            <EarningsButton
              label="Load work day"
              disabled={!/^\d{4}-\d{2}-\d{2}$/.test(dayInput)}
              onPress={() => setDay(dayInput)}
            />
            <EarningsChoice
              label="View period"
              value={period}
              onChange={setPeriod}
              options={[
                {value: 'day', label: 'Selected day'},
                {value: 'week', label: 'Last 7 days'},
              ]}
            />
          </>
        )}
        {valid && (
          <>
            <EarningsChoice
              label="Currency"
              value={currency}
              onChange={setCurrency}
              options={(valid.totals.length
                ? valid.totals
                : [{currency: 'INR'}]
              ).map(t => ({value: t.currency, label: t.currency}))}
            />
            <View style={s.card}>
              <Text style={s.label}>Estimated operating take-home</Text>
              <Text style={s.large}>{earningMoney(total?.net, currency)}</Text>
              <Text style={s.small}>
                Before EMI and insurance. A complete day needs income, energy
                cost and all other work expenses.
              </Text>
              <Text style={s.badge}>
                {total?.documented_trip_count || 0} documented ·{' '}
                {total?.reported_trip_count || 0} reported ·{' '}
                {total?.estimated_trip_count || 0} local estimates
              </Text>
            </View>
            <View style={s.card}>
              {[
                ['Known driver payouts', total?.recorded_payout],
                ['Consumed work energy', total?.energy_cost],
                ['Other recorded expenses', total?.other_expenses],
                ['Charging cash paid', total?.charging_cash_paid],
                [
                  'Cash after recorded payments',
                  total?.cash_after_recorded_costs,
                ],
              ].map(([label, value]) => (
                <View key={String(label)} style={s.row}>
                  <Text style={s.subtitle}>{label}</Text>
                  <Text style={s.text}>
                    {earningMoney(value as number | null | undefined, currency)}
                  </Text>
                </View>
              ))}
              <Text style={s.small}>
                A charge paid today may supply another day. It is not deducted
                again from the consumed-energy total.
              </Text>
            </View>
            {chart.length > 1 && (
              <View style={s.card}>
                <Text style={s.title}>Daily take-home trend</Text>
                {chart.map(row => (
                  <View key={row.date} style={s.chartRow}>
                    <Text style={s.chartLabel}>{row.date.slice(5)}</Text>
                    <View style={s.chartTrack}>
                      {row.net !== null && (
                        <View
                          style={[
                            s.chartFill,
                            {
                              width: `${Math.min(
                                (Math.abs(row.net) / maxNet) * 100,
                                100,
                              )}%`,
                              backgroundColor:
                                row.net < 0 ? '#ff897e' : '#56d4b1',
                            },
                          ]}
                        />
                      )}
                    </View>
                    <Text style={s.small}>
                      {row.net === null ? 'Incomplete' : row.net.toFixed(0)}
                    </Text>
                  </View>
                ))}
              </View>
            )}
            {rows.map(row => (
              <View key={row.date + row.owner_key} style={s.card}>
                <Text style={s.title}>{row.date}</Text>
                <Text style={s.accent}>
                  {row.complete
                    ? 'Entered day coverage'
                    : row.reasons.join(' · ')}
                </Text>
                <Text style={s.text}>
                  Efficiency: {row.efficiency.state.replace(/_/g, ' ')}
                </Text>
                <Text style={s.subtitle}>
                  Energy intensity: {row.efficiency.wh_per_km ?? 'Unavailable'}{' '}
                  {row.efficiency.wh_per_km !== null ? 'Wh/km' : ''}
                </Text>
                <Text style={s.subtitle}>
                  Recovered energy: {row.efficiency.regen_kwh ?? 'Unavailable'}{' '}
                  {row.efficiency.regen_kwh !== null ? 'kWh' : ''}
                </Text>
                <Text style={s.subtitle}>
                  Logged charging stops during enrolled trips:{' '}
                  {row.charging_stop_count}
                </Text>
                <Text style={s.subtitle}>
                  Cost above benchmark:{' '}
                  {earningMoney(row.efficiency.extra_energy_cost, currency)}
                </Text>
                <Text style={s.small}>
                  {row.efficiency.reason}. The cost comparison is already in
                  energy cost, not an extra deduction or a safety score.
                </Text>
              </View>
            ))}
            <View style={s.card}>
              <Text style={s.title}>Completed work trips</Text>
              {valid.trips.length === 0 && (
                <Text style={s.subtitle}>
                  No enrolled trip completions in this period.
                </Text>
              )}
              {valid.trips.map(item => (
                <TouchableOpacity
                  accessibilityRole="button"
                  key={item.job_id}
                  onPress={() => item.session_id && setTrip(item)}
                  style={s.divider}>
                  <Text style={s.text}>
                    {item.ride_reference || 'Classify this trip'} ·{' '}
                    {item.local_date}
                  </Text>
                  <Text style={s.subtitle}>
                    {item.effective_income_source.replace(/_/g, ' ')} ·{' '}
                    {earningMoney(
                      item.effective_payout,
                      item.effective_currency,
                    )}
                  </Text>
                  <Text style={s.link}>
                    {item.can_edit
                      ? 'Enter or review amount'
                      : 'View recorded amount'}
                  </Text>
                  {item.calculation?.rate_card && (
                    <Text style={s.small}>
                      {item.calculation.rate_card.region} · source checked{' '}
                      {item.calculation.rate_card.source_checked_on}
                    </Text>
                  )}
                </TouchableOpacity>
              ))}
            </View>
            {asset?.can_write && user && token && (
              <DriverDayReview
                key={
                  user.id +
                  asset.id +
                  day +
                  currency +
                  (currentRow?.coverage_revision || 0)
                }
                asset={asset}
                day={day}
                currency={currency}
                row={currentRow}
                userId={user.id}
                token={token}
                onSaved={() => setRevision(n => n + 1)}
              />
            )}
            <Text style={s.small}>{valid.note}</Text>
          </>
        )}
        <View style={s.card}>
          <View style={s.row}>
            <Text style={s.title}>Saved submissions</Text>
            {syncing ? (
              <ActivityIndicator />
            ) : (
              <EarningsButton
                label="Sync now"
                onPress={() => {
                  void sync();
                }}
              />
            )}
          </View>
          <Text style={s.subtitle}>
            Entries stay on this device until a server receipt is received.
          </Text>
          {(contextUser === user?.id ? queue : []).length === 0 ? (
            <Text style={s.small}>No pending entries for this account.</Text>
          ) : (
            (contextUser === user?.id ? queue : []).map(item => (
              <View key={item.id} style={s.divider}>
                <Text style={s.text}>
                  {item.kind} · {item.status.replace('_', ' ')}
                </Text>
                <Text style={s.subtitle}>
                  {item.lastError || 'Waiting to sync'}
                </Text>
                <View style={s.choices}>
                  <TouchableOpacity
                    onPress={() => {
                      if (user)
                        retryEconomics(user.id, item.id)
                          .then(() => sync())
                          .catch(e => setError(e.message));
                    }}>
                    <Text style={s.link}>Retry</Text>
                  </TouchableOpacity>
                  <TouchableOpacity onPress={() => remove(item)}>
                    <Text style={s.link}>Remove local copy</Text>
                  </TouchableOpacity>
                </View>
              </View>
            ))
          )}
        </View>
        <Text style={s.accent}>
          Automatic bill retrieval remains unavailable. Manual entries and
          local-rate estimates work independently.
        </Text>
      </ScrollView>
      {trip?.session_id && (
        <TripEarningsSheet
          key={user?.id + trip.session_id}
          visible
          sessionId={trip.session_id}
          initialAssetId={assetId}
          completedAt={trip.completed_at}
          onClose={() => setTrip(null)}
          onSaved={() => setRevision(n => n + 1)}
        />
      )}
    </View>
  );
}

function DriverDayReview({
  asset,
  day,
  currency,
  row,
  userId,
  token,
  onSaved,
}: {
  asset: DriverFinanceAsset;
  day: string;
  currency: string;
  row: DailyEconomics | undefined;
  userId: string;
  token: string;
  onSaved: () => void;
}) {
  const [category, setCategory] = useState('toll'),
    [amount, setAmount] = useState(''),
    [note, setNote] = useState(''),
    [editing, setEditing] = useState<WorkExpense | null>(null),
    [entryId, setEntryId] = useState(economicsActionId);
  const [earnings, setEarnings] = useState(!!row?.coverage.earnings_complete),
    [complete, setComplete] = useState(!!row?.coverage.expenses_complete),
    [energy, setEnergy] = useState(row?.coverage.energy_cost_override ?? ''),
    [reference, setReference] = useState(row?.coverage.energy_reference || ''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false);
  const base = {asset_id: asset.id, local_date: day, currency};
  async function save(
    kind: EconomicsCommand['kind'],
    body: Record<string, unknown>,
  ) {
    setBusy(true);
    setError('');
    try {
      const waiting = await readEconomicsQueue(userId);
      if (
        waiting.some(
          q =>
            q.kind === kind &&
            q.body.asset_id === asset.id &&
            (kind === 'coverage'
              ? q.body.local_date === day && q.body.currency === currency
              : q.body.entry_id === body.entry_id),
        )
      )
        throw new Error(
          'A matching entry is pending. Sync or review it first.',
        );
      const id = economicsActionId();
      await submitEconomics(userId, token, {
        kind,
        body: {...base, ...body, action_id: id},
      });
      const pending = (await readEconomicsQueue(userId)).find(q => q.id === id);
      if (pending?.status === 'needs_review')
        throw new Error(pending.lastError || 'Saved locally for review');
      Alert.alert(
        pending ? 'Saved on this device' : 'Saved',
        pending
          ? 'Your entry will sync when your connection and account are available.'
          : 'The daily breakdown has been updated.',
      );
      if (kind === 'expense') {
        setAmount('');
        setNote('');
        setEditing(null);
        setEntryId(economicsActionId());
      }
      onSaved();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : 'Could not save. Your form is retained.',
      );
      onSaved();
    } finally {
      setBusy(false);
    }
  }
  return (
    <View style={s.card}>
      <Text style={s.title}>Finish the work day · {day}</Text>
      {error ? (
        <Text accessibilityRole="alert" style={s.error}>
          {error}
        </Text>
      ) : null}
      <EarningsChoice
        label={editing ? 'Correct expense' : 'Add expense'}
        value={category}
        onChange={setCategory}
        options={[
          {value: 'charging', label: 'Charging payment'},
          {value: 'toll', label: 'Toll'},
          {value: 'parking', label: 'Parking'},
          {value: 'maintenance', label: 'Maintenance'},
          {value: 'other', label: 'Other work cost'},
        ]}
      />
      <EarningsField
        label="Expense amount"
        value={amount}
        onChange={setAmount}
        numeric
      />
      <EarningsField
        label="Receipt / expense note"
        value={note}
        onChange={setNote}
      />
      <EarningsButton
        label={editing ? 'Save corrected expense' : 'Save expense'}
        busy={busy}
        disabled={amount.trim() === ''}
        onPress={() => {
          void save('expense', {
            entry_id: editing?.entry_id || entryId,
            expected_revision: editing?.revision || 0,
            category,
            amount,
            note,
            is_void: false,
          });
        }}
      />
      {editing && (
        <EarningsButton
          label="Void expense"
          disabled={busy}
          onPress={() =>
            Alert.alert(
              'Void this expense?',
              'The earlier value stays in the correction history.',
              [
                {text: 'Keep', style: 'cancel'},
                {
                  text: 'Void',
                  style: 'destructive',
                  onPress: () => {
                    void save('expense', {
                      entry_id: editing.entry_id,
                      expected_revision: editing.revision,
                      category: editing.category,
                      amount: String(editing.amount),
                      note: editing.note,
                      is_void: true,
                    });
                  },
                },
              ],
            )
          }
        />
      )}
      {row?.expenses.map(expense => (
        <TouchableOpacity
          key={expense.entry_id}
          style={s.divider}
          onPress={() => {
            setEditing(expense);
            setAmount(String(expense.amount));
            setNote(expense.note);
            setCategory(expense.category);
          }}>
          <Text style={s.link}>
            {expense.category} · {earningMoney(expense.amount, currency)} · Edit
          </Text>
          <Text style={s.small}>{expense.note}</Text>
        </TouchableOpacity>
      ))}
      <View style={[s.divider, s.check]}>
        <Switch
          accessibilityLabel="All work trips classified"
          value={earnings}
          onValueChange={setEarnings}
        />
        <Text style={s.checkLabel}>
          All work trips are classified, including unpaid travel
        </Text>
      </View>
      <View style={s.check}>
        <Switch
          accessibilityLabel="All other expenses entered"
          value={complete}
          onValueChange={setComplete}
        />
        <Text style={s.checkLabel}>
          All other work expenses are entered, including zero
        </Text>
      </View>
      <EarningsField
        label="Total work-energy cost (optional override)"
        value={energy}
        onChange={setEnergy}
        numeric
      />
      <EarningsField
        label="Energy allocation reference"
        value={reference}
        onChange={setReference}
      />
      <Text style={s.small}>
        The day override replaces calculated energy cost. A charging receipt may
        include energy for another day. EMI and insurance are not deducted here.
      </Text>
      <EarningsButton
        label="Save day review"
        busy={busy}
        disabled={energy !== '' && !reference.trim()}
        onPress={() => {
          void save('coverage', {
            expected_revision: row?.coverage_revision || 0,
            earnings_complete: earnings,
            expenses_complete: complete,
            energy_cost_override: energy === '' ? null : energy,
            energy_reference: reference,
          });
        }}
      />
    </View>
  );
}
