import React, {useEffect, useMemo, useState, useRef} from 'react';
import {
  Modal,
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  Alert,
  Linking,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import {useAuth} from '../context/AuthContext';
import {api, ApiError} from '../services/api';
import {loadEconomicsContext} from '../services/economicsCache';
import {
  economicsActionId,
  readEconomicsQueue,
  submitEconomics,
  removeEconomicsCopy,
  type QueuedEconomics,
} from '../services/economicsQueue';
import type {
  DriverFinanceAsset,
  TripEconomics,
} from '../services/economicsTypes';
import {
  EarningsField,
  EarningsChoice,
  EarningsButton,
  earningsStyles as s,
  earningMoney,
  earningsDay,
} from './EarningsControls';

type Props = {
  visible: boolean;
  sessionId: string;
  initialAssetId?: string;
  vehicleId?: string | null;
  completedAt?: string | null;
  onClose: () => void;
  onSaved?: () => void;
};
export default function TripEarningsSheet({
  visible,
  sessionId,
  initialAssetId,
  completedAt,
  onClose,
  onSaved,
}: Props) {
  const {user, token, sessionKey, isCurrentSession} = useAuth();
  const userId = user?.id;
  const driverId = user?.driver_id;
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const [loadedUser, setLoadedUser] = useState('');
  const [assets, setAssets] = useState<DriverFinanceAsset[]>([]),
    [assetId, setAssetId] = useState(initialAssetId || ''),
    [trip, setTrip] = useState<TripEconomics | null>(null),
    [pending, setPending] = useState<QueuedEconomics | null>(null),
    [loading, setLoading] = useState(false),
    [error, setError] = useState(''),
    [offline, setOffline] = useState(false),
    [reload, setReload] = useState(0);
  const scope = useMemo(
    () => ({sessionKey, driverId, sessionId, visible, initialAssetId, assetId}),
    [sessionKey, driverId, sessionId, visible, initialAssetId, assetId],
  );
  const active = useRef(scope);
  active.current = scope;
  const [savingScope, setSavingScope] = useState<typeof scope | null>(null);
  const [loadedScope, setLoadedScope] = useState<typeof scope | null>(null);
  const draftReady = loadedScope === scope;
  const busy = savingScope === scope;
  const [mode, setMode] = useState('manual'),
    [basis, setBasis] = useState('payout'),
    [amount, setAmount] = useState(''),
    [fee, setFee] = useState(''),
    [currency, setCurrency] = useState('INR'),
    [rateId, setRateId] = useState(''),
    [distance, setDistance] = useState(''),
    [energy, setEnergy] = useState(''),
    [energyCost, setEnergyCost] = useState(''),
    [reference, setReference] = useState(''),
    [note, setNote] = useState('');
  const asset = assets.find(a => a.id === assetId);
  const rates =
    asset?.rates.filter(
      rate =>
        !trip ||
        (rate.valid_from <= trip.local_date &&
          rate.valid_to >= trip.local_date),
    ) || [];
  const rate = rates.find(r => r.id === rateId);
  useEffect(() => {
    if (!visible || !user || !token) return;
    let live = true;
    setLoading(true);
    setTrip(null);
    setError('');
    setPending(null);
    setLoadedUser('');
    setLoadedScope(null);
    loadEconomicsContext(user.id, token)
      .then(async result => {
        if (!live) return;
        setAssets(result.data.assets);
        setOffline(result.cached);
        let chosen = initialAssetId || assetId;
        if (!result.data.assets.some(a => a.id === chosen)) {
          try {
            const collection = await api.tripEarningsCollection(
              token,
              sessionId,
            );
            chosen =
              result.data.assets.find(a =>
                collection.jobs.some(j => j.asset_id === a.id),
              )?.id || '';
          } catch {
            if (result.data.assets.length === 1)
              chosen = result.data.assets[0].id;
          }
        }
        if (!live) return;
        setAssetId(chosen);
        setLoadedUser(user.id);
      })
      .catch(e => {
        if (live)
          setError(
            e instanceof Error
              ? e.message
              : 'Unable to load finance enrollment',
          );
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => {
      live = false;
    };
    // The asset choice is loaded separately to avoid refetching enrollment on edits.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible, user?.id, token, sessionKey, initialAssetId, sessionId, reload]);
  useEffect(() => {
    if (!visible || !asset || !userId || !token || loadedUser !== userId) {
      return;
    }
    let live = true;
    setLoading(true);
    setError('');
    setLoadedScope(null);
    Promise.all([
      api
        .economicsTrip(token, sessionId, asset.id)
        .catch((e): TripEconomics => {
          if (
            !completedAt ||
            !(e instanceof ApiError && (e.status === 0 || e.status >= 500))
          ) {
            throw e;
          }
          return {
            job_id: '',
            session_id: sessionId,
            asset_id: asset.id,
            owner_key: driverId || '',
            completed_at: completedAt,
            local_date: earningsDay(completedAt, asset.timezone),
            status: 'pending_sync',
            ride_reference: null,
            revision: 0,
            bill_revision: 0,
            source_reference: null,
            mode: null,
            command: null,
            calculation: null,
            effective_payout: null,
            effective_income_source: 'unavailable',
            effective_currency: 'INR',
            can_edit: true,
            counted_once: true,
          };
        }),
      readEconomicsQueue(userId),
    ])
      .then(([row, queue]) => {
        if (
          !live ||
          active.current !== scope ||
          !isCurrentSession(scope.sessionKey)
        ) {
          return;
        }
        setTrip(row);
        setPending(
          queue.find(
            q =>
              q.kind === 'trip' &&
              q.sessionId === sessionId &&
              q.body.asset_id === asset.id,
          ) || null,
        );
        const command = row.command || {};
        setMode(row.mode || 'manual');
        setBasis(String(command.amount_basis || 'payout'));
        setAmount(
          command.amount != null
            ? String(command.amount)
            : row.effective_payout != null
            ? String(row.effective_payout)
            : '',
        );
        setFee(
          command.platform_fee != null ? String(command.platform_fee) : '',
        );
        setCurrency(row.effective_currency || 'INR');
        setDistance(
          command.distance_km != null ? String(command.distance_km) : '',
        );
        setEnergy(command.energy_kwh != null ? String(command.energy_kwh) : '');
        setEnergyCost(
          command.energy_cost != null ? String(command.energy_cost) : '',
        );
        setReference(String(command.ride_reference || ''));
        setNote(String(command.note || ''));
        const available = asset.rates.filter(
          r => r.valid_from <= row.local_date && r.valid_to >= row.local_date,
        );
        setRateId(
          available.some(r => r.id === command.rate_card_id)
            ? String(command.rate_card_id)
            : available[0]?.id || '',
        );
        setLoadedScope(scope);
      })
      .catch(e => {
        if (live) {
          setError(
            e instanceof Error
              ? e.message
              : 'Could not load the completed trip',
          );
        }
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => {
      live = false;
    };
  }, [
    asset,
    visible,
    userId,
    driverId,
    token,
    sessionId,
    completedAt,
    loadedUser,
    scope,
    isCurrentSession,
  ]);
  function currentDraft() {
    return (
      draftReady &&
      mounted.current &&
      active.current === scope &&
      isCurrentSession(scope.sessionKey)
    );
  }
  async function save() {
    if (!user || !token || !asset || !trip) return;
    if (!currentDraft() || busy) {
      return;
    }
    setSavingScope(scope);
    setError('');
    try {
      const queue = await readEconomicsQueue(user.id);
      if (!currentDraft()) return;
      if (
        queue.some(
          q =>
            q.kind === 'trip' &&
            q.sessionId === sessionId &&
            q.body.asset_id === asset.id,
        )
      )
        throw new Error(
          'This trip has a pending entry. Sync or review it before saving a second edit.',
        );
      const id = economicsActionId();
      const body = {
        asset_id: asset.id,
        action_id: id,
        expected_revision: trip.revision,
        mode,
        currency,
        amount_basis: basis,
        amount: mode === 'manual' ? amount : null,
        platform_fee:
          mode === 'manual' && basis === 'gross' && fee !== '' ? fee : null,
        ride_reference: reference.trim() || null,
        rate_card_id: rateId || null,
        region: rate?.region || '',
        work_type: rate?.work_type || 'ride',
        vehicle_type: rate?.vehicle_type || '',
        distance_km: distance !== '' ? distance : null,
        energy_kwh: energy !== '' ? energy : null,
        energy_cost: energyCost !== '' ? energyCost : null,
        note,
      };
      await submitEconomics(
        user.id,
        token,
        {kind: 'trip', sessionId, body},
        currentDraft,
      );
      const left = (await readEconomicsQueue(user.id)).find(q => q.id === id);
      if (!currentDraft()) return;
      if (left?.status === 'needs_review') {
        setPending(left);
        setError(left.lastError || 'Refresh and review this entry');
        return;
      }
      Alert.alert(
        left ? 'Saved on this device' : 'Trip entry saved',
        left
          ? 'Your entry is retained and will sync when your connection and account are available.'
          : 'Your driver-reported amount or local-rate estimate is available in Daily earnings.',
      );
      onSaved?.();
      onClose();
    } catch (e) {
      if (currentDraft())
        setError(
          e instanceof Error
            ? e.message
            : 'Could not save. Your form is still here.',
        );
    } finally {
      if (currentDraft()) {
        setSavingScope(null);
      }
    }
  }
  function removePending() {
    if (!user || !pending || !currentDraft()) {
      return;
    }
    Alert.alert(
      'Remove this local copy?',
      'This does not undo any record already saved on the server. Refresh and review the trip before entering new values.',
      [
        {text: 'Keep', style: 'cancel'},
        {
          text: 'Remove local copy',
          style: 'destructive',
          onPress: () => {
            if (!currentDraft()) {
              return;
            }
            removeEconomicsCopy(user.id, pending.id)
              .then(() => {
                if (currentDraft()) {
                  setReload(n => n + 1);
                }
              })
              .catch(e => {
                if (currentDraft()) {
                  setError(e.message);
                }
              });
          },
        },
      ],
    );
  }
  return (
    <Modal
      visible={visible && !!user && !!token}
      animationType="slide"
      onRequestClose={onClose}>
      <KeyboardAvoidingView
        style={s.modal}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View style={s.modalTitle}>
          <TouchableOpacity
            accessibilityRole="button"
            accessibilityLabel="Close trip earnings"
            onPress={onClose}
            style={s.close}>
            <Text style={s.link}>Close · enter later</Text>
          </TouchableOpacity>
          <Text style={s.title}>Trip earnings</Text>
          <Text style={s.subtitle}>
            Paid ride, delivery or unpaid work travel.
          </Text>
        </View>
        <ScrollView
          contentContainerStyle={s.content}
          keyboardShouldPersistTaps="handled">
          {loading && <ActivityIndicator />}
          {error ? (
            <Text accessibilityRole="alert" style={s.error}>
              {error}
            </Text>
          ) : null}
          {!loading && assets.length === 0 && (
            <Text style={s.subtitle}>
              This vehicle needs finance enrollment and a driver assignment
              before finance amounts can be recorded. Your trip completion is
              saved.
            </Text>
          )}
          {loadedUser === user?.id && assets.length > 1 && (
            <EarningsChoice
              label="Finance asset"
              value={assetId}
              onChange={setAssetId}
              options={assets.map(a => ({
                value: a.id,
                label: `${a.label} · ${a.partner_name}`,
              }))}
            />
          )}
          {(offline || (draftReady && trip?.status === 'pending_sync')) && (
            <Text style={s.accent}>
              Offline enrollment copy · entries are validated by the server when
              synced.
            </Text>
          )}
          {draftReady && pending && (
            <View style={s.card}>
              <Text style={s.accent}>
                A saved entry is {pending.status.replace('_', ' ')}.
              </Text>
              <Text style={s.subtitle}>
                {pending.lastError || 'Open Daily earnings to sync this entry.'}
              </Text>
              <EarningsButton
                label="Remove local copy and refresh"
                onPress={removePending}
              />
            </View>
          )}
          {draftReady &&
            asset &&
            trip &&
            trip.session_id === sessionId &&
            trip.asset_id === assetId && (
              <>
                <Text style={s.small}>
                  {asset.partner_name} · {trip.local_date} · {asset.timezone}
                </Text>
                {!trip.can_edit && (
                  <Text style={s.accent}>
                    A reviewed amount already exists. Ask your administrator for
                    a correction.
                  </Text>
                )}
                <EarningsChoice
                  label="Trip amount mode"
                  value={mode}
                  onChange={setMode}
                  options={[
                    {value: 'manual', label: 'Enter amount'},
                    {value: 'local_rate', label: 'Local estimate'},
                    {value: 'unpaid', label: 'Unpaid work'},
                  ]}
                />
                {mode === 'manual' && (
                  <>
                    <EarningsChoice
                      label="Amount means"
                      value={basis}
                      onChange={setBasis}
                      options={[
                        {
                          value: 'payout',
                          label: 'Received after platform fees',
                        },
                        {value: 'gross', label: 'Customer fare before fees'},
                      ]}
                    />
                    <EarningsField
                      label={
                        basis === 'payout'
                          ? 'Driver payout'
                          : 'Gross customer fare'
                      }
                      value={amount}
                      onChange={setAmount}
                      numeric
                    />
                    {basis === 'gross' && (
                      <>
                        <EarningsField
                          label="Platform fee (if known)"
                          value={fee}
                          onChange={setFee}
                          numeric
                        />
                        {fee === '' && (
                          <Text style={s.small}>
                            The payout stays unavailable until the platform fee
                            is supplied.
                          </Text>
                        )}
                      </>
                    )}
                  </>
                )}
                <EarningsField
                  label="Currency"
                  value={currency}
                  onChange={value =>
                    setCurrency(value.toUpperCase().slice(0, 3))
                  }
                />
                <EarningsChoice
                  label="Assigned locality rate"
                  value={rateId}
                  onChange={id => {
                    setRateId(id);
                    const chosen = rates.find(r => r.id === id);
                    if (chosen) setCurrency(chosen.currency);
                  }}
                  options={[
                    {value: '', label: 'No rate / manual cost'},
                    ...rates.map(r => ({
                      value: r.id,
                      label: `${r.region} · ${r.work_type} · ${r.vehicle_type}`,
                    })),
                  ]}
                />
                {rate && (
                  <TouchableOpacity
                    onPress={() =>
                      Linking.openURL(rate.source_url).catch(() =>
                        setError('Could not open the tariff source'),
                      )
                    }>
                    <Text style={s.link}>
                      {rate.name} · source checked {rate.source_checked_on}
                    </Text>
                  </TouchableOpacity>
                )}
                {mode === 'local_rate' && !rate && (
                  <Text style={s.accent}>
                    An administrator must assign a current locality rate before
                    an estimate is available.
                  </Text>
                )}
                {mode === 'unpaid' && (
                  <Text style={s.subtitle}>
                    No fare is added. Work energy and other expenses can still
                    reduce the day’s take-home.
                  </Text>
                )}
                <EarningsField
                  label="Work distance (km, if known)"
                  value={distance}
                  onChange={setDistance}
                  numeric
                  placeholder="Leave empty to use available odometer evidence"
                />
                <EarningsField
                  label="Work energy used (kWh, if known)"
                  value={energy}
                  onChange={setEnergy}
                  numeric
                />
                <EarningsField
                  label="Energy cost for this trip (optional override)"
                  value={energyCost}
                  onChange={setEnergyCost}
                  numeric
                />
                <EarningsField
                  label="Ride / order reference (optional)"
                  value={reference}
                  onChange={setReference}
                />
                <EarningsField
                  label="Note (optional)"
                  value={note}
                  onChange={setNote}
                />
                <Text style={s.small}>
                  Driver entries are reported amounts. Local fares and modelled
                  energy are estimates. Recovered braking energy is included
                  once; no extra driving penalty is deducted.
                </Text>
                {trip.effective_payout !== null && (
                  <Text style={s.subtitle}>
                    Current recorded payout:{' '}
                    {earningMoney(
                      trip.effective_payout,
                      trip.effective_currency,
                    )}
                  </Text>
                )}
                <EarningsButton
                  label={
                    mode === 'manual'
                      ? 'Save reported amount'
                      : mode === 'local_rate'
                      ? 'Save local-rate estimate'
                      : 'Mark unpaid work'
                  }
                  onPress={save}
                  busy={busy}
                  disabled={
                    !asset.can_write ||
                    !trip.can_edit ||
                    !!pending ||
                    (mode === 'manual' && amount.trim() === '') ||
                    (mode === 'local_rate' && !rate)
                  }
                />
              </>
            )}
        </ScrollView>
      </KeyboardAvoidingView>
    </Modal>
  );
}
