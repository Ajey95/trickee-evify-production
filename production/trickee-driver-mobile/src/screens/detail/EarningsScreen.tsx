import React, {useCallback, useEffect, useMemo, useState, useRef} from 'react';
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
import {api} from '../../services/api';
import {saveReport} from '../../services/saveReport';
import TripEarningsSheet from '../../components/TripEarningsSheet';
import {
  ChargingReceipt,
  chargingSessionLabel,
  touchesChargingSession,
} from '../../components/ChargingReceipt';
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
  ChargingCostView,
  DriverFinanceAsset,
  EconomicsData,
  DailyEconomics,
  TripEconomics,
  WorkExpense,
  EconomicsCommand,
} from '../../services/economicsTypes';
import {
  chargingExpenseAuditNote,
  chargingExpenseOptions,
  linkedChargingExpense,
  scopedChargingSessions,
} from '../../services/chargingFinance';

function previousDay(day: string, count: number) {
  const d = new Date(day + 'T12:00:00Z');
  d.setUTCDate(d.getUTCDate() - count);
  return d.toISOString().slice(0, 10);
}
export default function EarningsScreen({
  navigation,
}: {navigation?: {navigate: (route: 'WorkPlan' | 'Programmes') => void}} = {}) {
  const {user, token, sessionKey, isCurrentSession, restore} = useAuth();
  const userId = user?.id;
  const [assets, setAssets] = useState<DriverFinanceAsset[]>([]),
    [assetId, setAssetId] = useState(''),
    [day, setDay] = useState(''),
    [dayInput, setDayInput] = useState(''),
    [period, setPeriod] = useState('day'),
    [currency, setCurrency] = useState('INR'),
    [data, setData] = useState<EconomicsData | null>(null),
    [dataScope, setDataScope] = useState<object | null>(null),
    [contextUser, setContextUser] = useState(''),
    [queue, setQueue] = useState<QueuedEconomics[]>([]),
    [error, setError] = useState(''),
    [loading, setLoading] = useState(false),
    [offline, setOffline] = useState(false),
    [trip, setTrip] = useState<TripEconomics | null>(null),
    [syncing, setSyncing] = useState(false),
    [revision, setRevision] = useState(0);
  const active = useRef<object | null>(null);
  const mounted = useRef(true);
  const loadSequence = useRef(0);
  const scope = useMemo(
    () => ({sessionKey, assetId, day, period}),
    [sessionKey, assetId, day, period],
  );
  active.current = scope;
  const isCurrent = useCallback(
    () =>
      mounted.current &&
      active.current === scope &&
      isCurrentSession(scope.sessionKey),
    [scope, isCurrentSession],
  );
  const editingScope = useMemo(() => ({scope, currency}), [scope, currency]);
  const activeEditing = useRef(editingScope);
  activeEditing.current = editingScope;
  const isEditingCurrent = useCallback(
    () => isCurrent() && activeEditing.current === editingScope,
    [editingScope, isCurrent],
  );
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const asset = assets.find(a => a.id === assetId);
  const start = day && period === 'week' ? previousDay(day, 6) : day && period === 'month' ? day.slice(0, 7) + '-01' : day;
  useEffect(() => {
    if (!userId || !token || !isCurrentSession(sessionKey)) {
      return;
    }
    let live = true;
    setContextUser('');
    setData(null);
    setQueue([]);
    setError('');
    loadEconomicsContext(userId, token)
      .then(result => {
        if (!live || !isCurrentSession(sessionKey)) return;
        setAssets(result.data.assets);
        setContextUser(userId);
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
        if (live && isCurrentSession(sessionKey)) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [userId, token, sessionKey, isCurrentSession]);
  useEffect(() => {
    setError('');
    setSyncing(false);
    setLoading(false);
    setTrip(null);
  }, [scope]);
  const load = useCallback(async () => {
    if (
      !user ||
      !token ||
      !assetId ||
      !day ||
      contextUser !== user.id ||
      !isCurrent()
    )
      return;
    const actor = user.id;
    const sequence = ++loadSequence.current;
    const live = () => isCurrent() && loadSequence.current === sequence;
    setLoading(true);
    try {
      const [result, waiting] = await Promise.all([
        loadEconomicsDay(actor, token, assetId, start, day),
        readEconomicsQueue(actor),
      ]);
      if (!live()) return;
      setData(result.data);
      setDataScope(scope);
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
  }, [user, token, assetId, start, day, contextUser, scope, isCurrent]);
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
    if (!isCurrent()) return;
    setSyncing(true);
    try {
      const result = await flushEconomics(user.id, token, isCurrent);
      const waiting = await readEconomicsQueue(user.id);
      if (!isCurrent()) return;
      setQueue(waiting);
      if (result.authRequired) {
        setError('Sign in again to sync your saved earnings.');
        await restore();
      } else await load();
    } catch (e) {
      if (isCurrent())
        setError(
          e instanceof Error
            ? e.message
            : 'Pending entries are retained on this device',
        );
    } finally {
      if (isCurrent()) setSyncing(false);
    }
  }, [user, token, restore, load, isCurrent, contextUser]);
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
    dataScope === scope &&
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
  const charging = scopedChargingSessions(valid, {
    assetId,
    owner: user?.driver_id,
    start,
    end: day,
    currency,
  });
  const chargingLabels = new Map<string, string>();
  const chargesByDay = new Map<string, number>();
  for (const session of charging) {
    const position = (chargesByDay.get(session.local_date) ?? 0) + 1;
    chargesByDay.set(session.local_date, position);
    chargingLabels.set(
      session.session_id,
      chargingSessionLabel(session, position),
    );
  }
  const dayCharges = charging.filter(
    session =>
      session.local_date === day &&
      (!currentRow || session.owner_key === currentRow.owner_key),
  );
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
            if (!isCurrent()) return;
            removeEconomicsCopy(user.id, item.id)
              .then(() => {
                if (isCurrent()) setRevision(n => n + 1);
              })
              .catch(e => {
                if (isCurrent()) setError(e.message);
              });
          },
        },
      ],
    );
  }
  return (
    <View style={s.page}>
      <DetailHeader
        title="Earnings and reports"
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
        {user?.role === 'driver' && navigation && (
          <View style={s.card}>
            <EarningsButton
              label="Work plan"
              onPress={() => navigation.navigate('WorkPlan')}
            />
            <EarningsButton
              label="Programmes"
              onPress={() => navigation.navigate('Programmes')}
            />
          </View>
        )}
        {error ? (
          <Text accessibilityRole="alert" style={s.error}>
            {error}
          </Text>
        ) : null}
        {offline && contextUser === user?.id && (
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
                {value: 'month', label: 'Month to selected day'},
              ]}
            />
            <EarningsButton label="Download earnings CSV report" disabled={offline || loading || !token} onPress={async () => {
              if (!token || !isCurrent()) return;
              try {
                const csv = await api.exportEarnings(token, assetId, start, day);
                if (isCurrent()) await saveReport(csv, `trickee-earnings-${day}.csv`, isCurrent, () => api.exportEarnings(token, assetId, start, day));
              } catch (e) { if (isCurrent()) setError((e as Error).message); }
            }}/>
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
                ...(total?.charging_cost_total !== undefined
                  ? [
                      [
                        'Estimated charging purchases',
                        total.charging_estimated_cost,
                      ],
                      ['Total charging purchases', total.charging_cost_total],
                      [
                        'Estimated cash after costs',
                        total.estimated_cash_after_costs,
                      ],
                    ]
                  : []),
              ].map(([label, value]) => (
                <View key={String(label)} style={s.row}>
                  <Text style={s.subtitle}>{label}</Text>
                  <Text style={s.text}>
                    {earningMoney(value as number | null | undefined, currency)}
                  </Text>
                </View>
              ))}
              <Text style={s.small}>
                The operating total uses energy consumed on work trips. Charging
                purchases appear in the cash totals and can supply trips on
                another day.
              </Text>
              {!!total?.missing_charging_cost_count && (
                <Text style={s.accent}>
                  Charging purchase totals are incomplete. Completed charges
                  without a cost · {total.missing_charging_cost_count}
                </Text>
              )}
            </View>
            {valid.charging_sessions && (
              <View style={s.card}>
                <Text style={s.title}>Charging purchases</Text>
                {charging.length === 0 && (
                  <Text style={s.subtitle}>
                    No completed charging sessions in this view.
                  </Text>
                )}
                {user &&
                  token &&
                  charging.map(receipt => (
                    <ChargingReceipt
                      key={receipt.session_id + ':' + receipt.revision}
                      receipt={receipt}
                      label={chargingLabels.get(receipt.session_id)!}
                      userId={user.id}
                      token={token}
                      pending={queue.some(item =>
                        touchesChargingSession(item, receipt),
                      )}
                      isCurrent={isEditingCurrent}
                      onChanged={() => setRevision(n => n + 1)}
                    />
                  ))}
              </View>
            )}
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
                charges={dayCharges}
                chargingLabels={chargingLabels}
                isCurrent={isEditingCurrent}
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
                  {item.kind === 'charging' ? 'Charging change' : item.kind} ·{' '}
                  {item.status.replace('_', ' ')}
                </Text>
                <Text style={s.subtitle}>
                  {item.lastError || 'Waiting to sync'}
                </Text>
                <View style={s.choices}>
                  <TouchableOpacity
                    onPress={() => {
                      if (user && isCurrent())
                        retryEconomics(user.id, item.id)
                          .then(() => sync())
                          .catch(e => {
                            if (isCurrent()) setError(e.message);
                          });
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
      {valid && trip?.session_id && (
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
  charges,
  chargingLabels,
  isCurrent,
  onSaved,
}: {
  asset: DriverFinanceAsset;
  day: string;
  currency: string;
  row: DailyEconomics | undefined;
  userId: string;
  token: string;
  charges: ChargingCostView[];
  chargingLabels: Map<string, string>;
  isCurrent: () => boolean;
  onSaved: () => void;
}) {
  const [category, setCategory] = useState('toll'),
    [amount, setAmount] = useState(''),
    [note, setNote] = useState(''),
    [chargingId, setChargingId] = useState(''),
    [editing, setEditing] = useState<WorkExpense | null>(null),
    [entryId, setEntryId] = useState(economicsActionId);
  const [earnings, setEarnings] = useState(!!row?.coverage.earnings_complete),
    [complete, setComplete] = useState(!!row?.coverage.expenses_complete),
    [energy, setEnergy] = useState(row?.coverage.energy_cost_override ?? ''),
    [reference, setReference] = useState(row?.coverage.energy_reference || ''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const linkedId = editing?.charging_session_id;
  const linkedPayment = !!(linkedId || (category === 'charging' && chargingId));
  const availableCharges = chargingExpenseOptions(charges, editing?.entry_id);
  const base = {asset_id: asset.id, local_date: day, currency};
  async function save(
    kind: Extract<EconomicsCommand['kind'], 'expense' | 'coverage'>,
    body: Record<string, unknown>,
  ) {
    if (!isCurrent() || saving.current) return;
    saving.current = true;
    setBusy(true);
    setError('');
    try {
      if (kind === 'expense') {
        if (
          chargingId &&
          !linkedId &&
          category === 'charging' &&
          !body.is_void &&
          !availableCharges.some(item => item.session_id === chargingId)
        ) {
          throw new Error('Select an available completed charge for this day.');
        }
        const link = linkedChargingExpense(
          String(body.category),
          chargingId,
          linkedId,
          body.is_void === true,
        );
        body = {
          ...body,
          ...link,
          note: chargingExpenseAuditNote(
            link.charging_session_id,
            String(body.note ?? ''),
          ),
        };
      }
      const waiting = await readEconomicsQueue(userId);
      if (!isCurrent()) return;
      const session = charges.find(
        item => item.session_id === body.charging_session_id,
      );
      if (
        waiting.some(
          q =>
            (session && touchesChargingSession(q, session)) ||
            (q.kind === kind &&
              q.body.asset_id === asset.id &&
              (kind === 'coverage'
                ? q.body.local_date === day && q.body.currency === currency
                : q.body.entry_id === body.entry_id)),
        )
      )
        throw new Error(
          'A matching entry is pending. Sync or review it first.',
        );
      const id = economicsActionId();
      await submitEconomics(
        userId,
        token,
        {
          kind,
          body: {...base, ...body, action_id: id},
        },
        isCurrent,
      );
      const pending = (await readEconomicsQueue(userId)).find(q => q.id === id);
      if (!isCurrent()) return;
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
        setChargingId('');
        setEditing(null);
        setEntryId(economicsActionId());
      }
      onSaved();
    } catch (e) {
      if (!isCurrent()) return;
      setError(
        e instanceof Error
          ? e.message
          : 'Could not save. Your form is retained.',
      );
      onSaved();
    } finally {
      saving.current = false;
      if (isCurrent()) setBusy(false);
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
      <Text style={s.text}>Expenses</Text>
      {linkedId ? (
        <View style={s.field}>
          <Text style={s.label}>Linked charging payment</Text>
          <Text style={s.text}>
            {chargingLabels.get(linkedId) || 'Completed charging session'}
          </Text>
          <Text style={s.small}>
            Void this payment first to change its linked session.
          </Text>
        </View>
      ) : (
        <EarningsChoice
          label={editing ? 'Correct expense' : 'Add expense'}
          value={category}
          onChange={next => {
            setCategory(next);
            if (next !== 'charging') setChargingId('');
          }}
          options={[
            {value: 'charging', label: 'Charging payment'},
            {value: 'toll', label: 'Toll'},
            {value: 'parking', label: 'Parking'},
            {value: 'maintenance', label: 'Maintenance'},
            {value: 'other', label: 'Other work cost'},
          ]}
        />
      )}
      {category === 'charging' && !linkedId && (
        <View style={s.field}>
          {availableCharges.length > 0 && (
            <EarningsChoice
              label="Link to a completed charge (optional)"
              value={chargingId}
              onChange={setChargingId}
              options={[
                {value: '', label: 'Separate payment'},
                ...availableCharges.map(item => ({
                  value: item.session_id,
                  label:
                    chargingLabels.get(item.session_id) ||
                    'Completed charging session',
                })),
              ]}
            />
          )}
          <Text style={s.small}>
            A linked payment replaces the estimate for that charge. A separate
            payment is counted on its own.
          </Text>
        </View>
      )}
      <EarningsField
        label="Expense amount"
        value={amount}
        onChange={setAmount}
        numeric
      />
      <EarningsField
        label={
          linkedPayment
            ? 'Linked payment correction reason'
            : 'Receipt / expense note'
        }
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
        <View style={s.choices}>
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
                        note: linkedId ? note : editing.note,
                        is_void: true,
                      });
                    },
                  },
                ],
              )
            }
          />
          <EarningsButton
            label="Cancel expense edit"
            disabled={busy}
            onPress={() => {
              setEditing(null);
              setCategory('toll');
              setAmount('');
              setNote('');
              setChargingId('');
            }}
          />
        </View>
      )}
      {row?.expenses.map(expense => (
        <TouchableOpacity
          key={expense.entry_id}
          style={s.divider}
          disabled={busy}
          onPress={() => {
            setEditing(expense);
            setAmount(String(expense.amount));
            setNote(expense.charging_session_id ? '' : expense.note);
            setCategory(expense.category);
            setChargingId(expense.charging_session_id || '');
          }}>
          <Text style={s.link}>
            {expense.category} · {earningMoney(expense.amount, currency)} · Edit
          </Text>
          <Text style={s.small}>{expense.note}</Text>
          {expense.charging_session_id && (
            <Text style={s.small}>
              Linked to{' '}
              {chargingLabels.get(expense.charging_session_id) ||
                'a completed charging session'}
            </Text>
          )}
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
