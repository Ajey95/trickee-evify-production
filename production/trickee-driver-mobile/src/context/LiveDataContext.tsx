import {startRoadPositionTracking} from '../services/mobileLocation';
import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {Alert as DriverAlert, AppState} from 'react-native';
import NetInfo from '@react-native-community/netinfo';
import {
  Features,
  LIVE_POLL_INTERVAL_MS,
  LOCATION_PING_INTERVAL_MS,
} from '../config';
import {api, ApiError} from '../services/api';
import {
  startBackgroundLocation,
  stopBackgroundLocation,
} from '../services/backgroundLocation';
import {startLiveMapSocket, stopLiveMapSocket} from '../services/liveMapSocket';
import {postForegroundLocation} from '../services/mobileLocation';
import {submitChargingStart} from '../services/chargingStart';
import {chargingEvidence, utcTime} from '../services/chargingEvidence';
import {
  consumePendingNativeQuickAction,
  startNativeQuickAccessNotification,
  stopNativeQuickAccessNotification,
  subscribeNativeQuickActions,
  type NativeQuickAction,
} from '../services/nativeQuickActions';
import type {
  Alert,
  Driver,
  LiveMapVehiclePoint,
  MobileChargingSession,
  MobileLocationPoint,
  MobileMe,
  Telemetry,
  Vehicle,
} from '../services/types';
import {useAuth} from './AuthContext';
import {useInterval} from '../hooks/useInterval';
import {useLiveSupervisor} from '../hooks/useLiveSupervisor';
import {
  normalizeKnownSupervisorFault,
  type KnownSupervisorFault,
  type SupervisorStatus,
} from '../services/supervisorState';

type LiveDataValue = {
  me: MobileMe | null;
  alerts: Alert[];
  /** True only during the very first load (drives full-screen spinners). */
  loading: boolean;
  /** True during a user-triggered pull-to-refresh. */
  refreshing: boolean;
  error: string | null;
  lastUpdated: number | null;
  refresh: () => Promise<void>;
  ackAlert: (alertId: string) => Promise<void>;
  startCharging: () => Promise<MobileChargingSession | undefined>;
  getChargingEvidence: (
    vehicleId?: string | null,
    chargingStartedAt?: string | null,
  ) => ReturnType<typeof chargingEvidence>;
  // Convenience selectors derived from `me`.
  telemetry: Telemetry | null;
  vehicle: Vehicle | null;
  driver: Driver | null;
  supervision: SupervisorStatus;
  withdrawSupervision: (reason: string, fault?: KnownSupervisorFault) => void;
};

const LiveDataContext = createContext<LiveDataValue | undefined>(undefined);

const LOCATION_OVERLAY_FRESH_MS = 90_000;

type Measurement = {value: number; captured: number};
type LiveAssignment = {
  sessionKey: object;
  driverId: string;
  vehicleId: string | null;
  lastPingAt: number;
  location: MobileLocationPoint | null;
  socketPoint: LiveMapVehiclePoint | null;
  soc?: Measurement;
  speed?: Measurement;
};

// SOC, speed and coordinates can come from three different samples.
function rememberMeasurements(
  assignment: LiveAssignment,
  captured: number,
  soc?: number | null,
  speed?: number | null,
) {
  if (!Number.isFinite(captured) || captured > Date.now()) {
    return false;
  }
  let changed = false;
  if (
    soc != null &&
    Number.isFinite(soc) &&
    (!assignment.soc || captured > assignment.soc.captured)
  ) {
    assignment.soc = {value: soc, captured};
    changed = true;
  }
  if (
    speed != null &&
    Number.isFinite(speed) &&
    (!assignment.speed || captured > assignment.speed.captured)
  ) {
    assignment.speed = {value: speed, captured};
    changed = true;
  }
  return changed;
}

function displayLiveLocation(current: MobileMe, assignment: LiveAssignment) {
  const point = assignment.socketPoint;
  const foregroundLocation = assignment.location;
  const previousTelemetry = current.latest_telemetry ?? current.vehicle?.latest;
  const rawTime =
    previousTelemetry?.lat != null && previousTelemetry.lng != null
      ? utcTime(previousTelemetry.recorded_at)
      : -Infinity;
  const foregroundTime = utcTime(foregroundLocation?.captured_at);
  const socketTime = utcTime(point?.recorded_at);
  const useForeground =
    foregroundLocation && (!point || foregroundTime >= socketTime);
  const location = useForeground ? foregroundLocation : point;
  const captured = useForeground ? foregroundTime : socketTime;
  const overlay =
    location &&
    (!Number.isFinite(rawTime) || captured >= rawTime) &&
    Date.now() - captured <= LOCATION_OVERLAY_FRESH_MS;
  if (!previousTelemetry && !overlay) {
    return current;
  }
  const latestTelemetry: Telemetry = {
    ...(previousTelemetry ?? {id: `live-${current.driver.id}`}),
    ...(overlay && {
      driver_id: assignment.driverId,
      vehicle_id: assignment.vehicleId,
      lat: location.lat,
      lng: location.lng,
      recorded_at: useForeground
        ? foregroundLocation.captured_at
        : point?.recorded_at,
    }),
    soc: assignment.soc?.value ?? previousTelemetry?.soc ?? null,
    soc_recorded_at: assignment.soc
      ? new Date(assignment.soc.captured).toISOString()
      : previousTelemetry?.soc_recorded_at ??
        previousTelemetry?.recorded_at ??
        null,
    signals_recorded_at:
      previousTelemetry?.signals_recorded_at ??
      previousTelemetry?.recorded_at ??
      null,
    speed: assignment.speed?.value ?? previousTelemetry?.speed ?? null,
  };

  return {
    ...current,
    latest_telemetry: latestTelemetry,
    vehicle: current.vehicle
      ? {...current.vehicle, latest: latestTelemetry}
      : current.vehicle,
  };
}

const nativeActionKey = (action: string) =>
  `native-${action}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

function currentLocationFromMe(me: MobileMe | null) {
  const telemetry = me?.latest_telemetry ?? me?.vehicle?.latest ?? null;
  return telemetry?.lat != null && telemetry.lng != null
    ? {lat: telemetry.lat, lng: telemetry.lng}
    : undefined;
}

export const LiveDataProvider: React.FC<{children: React.ReactNode}> = ({
  children,
}) => {
  const {token, user, sessionKey, isCurrentSession, logout, setUser} =
    useAuth();
  const userId = user?.id;
  const [me, setMe] = useState<MobileMe | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<number | null>(null);
  const appActive = useRef(true);
  const [appVisible, setAppVisible] = useState(
    AppState.currentState === 'active',
  );
  const [online, setOnline] = useState(false);
  const networkState = useRef<boolean | null>(null);
  const [socketReady, setSocketReady] = useState(false);
  const [contextValid, setContextValid] = useState(false);
  const latestRequest = useRef<{
    controller: AbortController;
    pending: boolean;
  } | null>(null);
  const foreground = useRef<LiveAssignment | null>(null);
  const rawChargingContext = useRef<{key: object; mobile: MobileMe} | null>(
    null,
  );
  const meRef = useRef<MobileMe | null>(null);
  const visibleMe = rawChargingContext.current?.key === sessionKey ? me : null;
  const supervisor = useLiveSupervisor({
    token,
    sessionKey,
    isCurrentSession,
    vehicleId: visibleMe?.vehicle?.id ?? null,
    enabled:
      contextValid &&
      appVisible &&
      online &&
      (!Features.liveWebSocket || socketReady),
  });
  const roadDriver = visibleMe?.driver?.id;
  const roadVehicle =
    visibleMe?.vehicle?.id ?? visibleMe?.active_trip?.vehicle_id;
  useEffect(() => {
    if (
      !Features.foregroundLocationPings ||
      !token ||
      token === 'mock-session-token' ||
      !contextValid ||
      !appVisible ||
      !online ||
      !roadDriver ||
      !roadVehicle
    )
      return;
    const snapshot = rawChargingContext.current?.mobile;
    if (!snapshot) return;
    return startRoadPositionTracking(
      token,
      snapshot,
      () =>
        isCurrentSession(sessionKey) &&
        rawChargingContext.current?.mobile.driver?.id === roadDriver &&
        (rawChargingContext.current?.mobile.vehicle?.id ??
          rawChargingContext.current?.mobile.active_trip?.vehicle_id) ===
          roadVehicle,
    );
  }, [
    token,
    sessionKey,
    isCurrentSession,
    contextValid,
    appVisible,
    online,
    roadDriver,
    roadVehicle,
  ]);
  const withdrawSupervision = supervisor.withdraw;
  const refreshSupervision = supervisor.refresh;
  const getChargingEvidence = useCallback(
    (vehicleId?: string | null, chargingStartedAt?: string | null) => {
      const raw = rawChargingContext.current;
      if (
        !token ||
        token === 'mock-session-token' ||
        !raw ||
        raw.key !== sessionKey ||
        !isCurrentSession(sessionKey)
      ) {
        return {};
      }
      return chargingEvidence(
        raw.mobile,
        foreground.current?.location ?? null,
        vehicleId,
        Date.now(),
        chargingStartedAt,
      );
    },
    [token, sessionKey, isCurrentSession],
  );

  const load = useCallback(
    async (mode: 'initial' | 'refresh' | 'poll') => {
      if (!token || !sessionKey || !isCurrentSession(sessionKey)) {
        return;
      }
      if (mode === 'poll' && latestRequest.current?.pending) {
        return;
      }
      const controller = new AbortController();
      latestRequest.current?.controller.abort();
      const request = {controller, pending: true};
      latestRequest.current = request;
      const live = () =>
        isCurrentSession(sessionKey) &&
        latestRequest.current === request &&
        !controller.signal.aborted;
      if (mode === 'refresh') {
        setRefreshing(true);
      }
      try {
        let meResult: MobileMe;
        let alertsResult: Alert[];

        if (Features.mockBackendFallback && token === 'mock-session-token') {
          // Provide mock data for demo when backend is offline
          meResult = {
            user: {
              id: 'mock-user-id',
              email: 'driver1@evify.in',
              full_name: 'Ravi Kumar',
              role: 'driver',
            },
            driver: {
              id: 'mock-driver-id',
              driver_code: 'DRV-001',
              full_name: 'Ravi Kumar',
              style_label: 'Efficient',
            },
            vehicle: {
              id: 'mock-vehicle-id',
              vehicle_code: 'EV-X1',
              make: 'EVIFY',
              model: 'Cargo E3',
              battery_capacity_kwh: 15,
              max_range_km: 120,
              latest_dynamic_range_km: 84.5,
            },
            latest_telemetry: {
              id: 'mock-tel-id',
              soc: 72.4,
              speed: 0,
              recorded_at: new Date().toISOString(),
            },
            active_trip: null,
            active_waiting: null,
            active_charging: null,
          };
          alertsResult = [];
        } else {
          const results = await Promise.all([
            api.mobileMe(token, controller.signal),
            api
              .mobileAlerts(token, {limit: 50}, controller.signal)
              .catch(() => [] as Alert[]),
          ]);
          meResult = results[0];
          alertsResult = results[1];
        }

        if (!live()) {
          return;
        }
        if (meResult.user?.id !== userId) {
          throw new Error('Live data does not match the signed-in driver.');
        }
        rawChargingContext.current = {key: sessionKey, mobile: meResult};
        setContextValid(true);
        const driverId = meResult.driver.id;
        const vehicleId =
          meResult.vehicle?.id ?? meResult.active_trip?.vehicle_id ?? null;
        // GPS may finish after several polls. Retire it only when its assignment changes.
        if (
          foreground.current?.sessionKey !== sessionKey ||
          foreground.current.driverId !== driverId ||
          foreground.current.vehicleId !== vehicleId
        ) {
          setSocketReady(false);
          foreground.current = {
            sessionKey,
            driverId,
            vehicleId,
            lastPingAt: 0,
            location: null,
            socketPoint: null,
          };
        }
        const assignment = foreground.current;
        for (const reading of [
          meResult.vehicle?.latest,
          meResult.latest_telemetry,
        ]) {
          if (
            reading?.driver_id === driverId &&
            reading.vehicle_id === vehicleId
          ) {
            rememberMeasurements(
              assignment,
              utcTime(reading.recorded_at),
              reading.soc,
              reading.speed,
            );
          }
        }
        const liveMeResult = displayLiveLocation(meResult, assignment);
        meRef.current = liveMeResult;
        setMe(liveMeResult);
        setAlerts(alertsResult);

        setUser(meResult.user, sessionKey);
        setError(null);
        setLastUpdated(Date.now());

        if (
          Features.foregroundLocationPings &&
          token !== 'mock-session-token' &&
          Date.now() - assignment.lastPingAt >= LOCATION_PING_INTERVAL_MS
        ) {
          assignment.lastPingAt = Date.now();
          const ownsFix = () =>
            isCurrentSession(sessionKey) && foreground.current === assignment;
          postForegroundLocation(token, meResult, ownsFix)
            .then(location => {
              if (
                !ownsFix() ||
                !location ||
                location.driver_id !== driverId ||
                (location.vehicle_id ?? null) !== vehicleId
              ) {
                return;
              }
              const captured = utcTime(location.captured_at);
              if (
                !Number.isFinite(captured) ||
                captured > Date.now() ||
                (assignment.location &&
                  captured <= utcTime(assignment.location.captured_at))
              ) {
                return;
              }
              assignment.location = location;
              if (
                location.speed_mps != null &&
                Number.isFinite(location.speed_mps) &&
                (!assignment.speed || captured >= assignment.speed.captured)
              ) {
                // The same phone fix may have reached the socket first in metres per second.
                assignment.speed = {
                  value: Math.max(0, location.speed_mps * 3.6),
                  captured,
                };
              }
              setMe(prev => {
                const raw = rawChargingContext.current;
                if (!raw || !ownsFix() || assignment.location !== location) {
                  return prev;
                }
                const next = displayLiveLocation(raw.mobile, assignment);
                meRef.current = next;
                return next;
              });
            })
            .catch(err => {
              if (!ownsFix()) {
                return;
              }
              console.warn(
                'Foreground location ping failed',
                err instanceof Error ? err.message : err,
              );
            });
        }

        if (
          Features.backgroundLocationTracking &&
          token !== 'mock-session-token'
        ) {
          startBackgroundLocation(token, meResult).catch(err => {
            if (!live()) {
              return;
            }
            console.warn(
              'Background location start failed',
              err instanceof Error ? err.message : err,
            );
          });
        }

        if (
          Features.liveWebSocket &&
          appActive.current &&
          token !== 'mock-session-token'
        ) {
          // The socket is reused across polls for the authenticated driver.
          const socketIsCurrent = () =>
            isCurrentSession(sessionKey) &&
            rawChargingContext.current?.key === sessionKey &&
            rawChargingContext.current.mobile.driver?.id === driverId &&
            (rawChargingContext.current.mobile.vehicle?.id ??
              rawChargingContext.current.mobile.active_trip?.vehicle_id ??
              null) === vehicleId;
          startLiveMapSocket({
            token,
            driverId,
            vehicleId,
            sessionKey,
            onConnectionChange: connected => {
              if (!socketIsCurrent()) {
                return;
              }
              if (!connected) {
                setSocketReady(false);
                withdrawSupervision('disconnected');
              }
            },
            onSnapshot: snapshot => {
              const currentAssignment = foreground.current;
              if (
                !socketIsCurrent() ||
                !currentAssignment ||
                !Array.isArray(snapshot.vehicle_points)
              ) {
                return;
              }
              setSocketReady(true);
              refreshSupervision();
              const point = snapshot.vehicle_points.find(
                row =>
                  row.driver_id === currentAssignment.driverId &&
                  (row.vehicle_id ?? null) === currentAssignment.vehicleId,
              );
              const captured = utcTime(point?.recorded_at);
              if (
                !point ||
                !Number.isFinite(captured) ||
                captured > Date.now()
              ) {
                return;
              }
              const metricsChanged = rememberMeasurements(
                currentAssignment,
                captured,
                point.soc,
                point.speed,
              );
              const latestPhone = currentAssignment.location;
              const latestSocket = currentAssignment.socketPoint;
              if (
                (!latestPhone || captured > utcTime(latestPhone.captured_at)) &&
                (!latestSocket || captured > utcTime(latestSocket.recorded_at))
              ) {
                currentAssignment.socketPoint = point;
              } else if (!metricsChanged) {
                return;
              }
              setMe(prev => {
                const raw = rawChargingContext.current;
                if (
                  !raw ||
                  !socketIsCurrent() ||
                  foreground.current !== currentAssignment
                ) {
                  return prev;
                }
                const next = displayLiveLocation(raw.mobile, currentAssignment);
                meRef.current = next;
                return next;
              });
              setLastUpdated(Date.now());
            },
            onError: err => {
              if (!socketIsCurrent()) {
                return;
              }
              console.warn(
                'Live-map WebSocket unavailable',
                err instanceof Error ? err.message : err,
              );
            },
          });
        }
      } catch (err) {
        if (!live()) {
          return;
        }
        withdrawSupervision(
          'live_context_unavailable',
          err instanceof ApiError
            ? normalizeKnownSupervisorFault(err.data) || undefined
            : undefined,
        );
        setContextValid(false);
        if (err instanceof ApiError && err.isAuth) {
          await logout();
          return;
        }
        if (mode !== 'poll' || meRef.current === null) {
          setError(
            err instanceof ApiError ? err.message : 'Could not load live data.',
          );
        }
      } finally {
        request.pending = false;
        if (live()) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [
      token,
      userId,
      sessionKey,
      isCurrentSession,
      logout,
      setUser,
      withdrawSupervision,
      refreshSupervision,
    ],
  );

  const startCharging = useCallback(async () => {
    const raw = rawChargingContext.current;
    if (
      !token ||
      !sessionKey ||
      !raw ||
      raw.key !== sessionKey ||
      !isCurrentSession(sessionKey) ||
      raw.mobile.active_charging
    ) {
      return;
    }
    const {driver, vehicle, active_trip, user: owner} = raw.mobile;
    const vehicleId = vehicle?.id ?? active_trip?.vehicle_id ?? undefined;
    const isCurrent = () => {
      const latest = rawChargingContext.current;
      return (
        isCurrentSession(sessionKey) &&
        latest?.key === sessionKey &&
        latest.mobile.user.id === owner.id &&
        latest.mobile.driver.id === driver.id &&
        (latest.mobile.vehicle?.id ??
          latest.mobile.active_trip?.vehicle_id ??
          undefined) === vehicleId &&
        !latest.mobile.active_charging
      );
    };
    try {
      const result = await submitChargingStart(
        token,
        owner.id,
        driver.id,
        vehicleId,
        () => {
          const evidence = getChargingEvidence(vehicleId);
          return {
            trip_session_id: rawChargingContext.current?.mobile.active_trip?.id,
            location: evidence.location,
            soc_start: evidence.soc,
          };
        },
        isCurrent,
      );
      if (result?.status === 'cancelled' && isCurrent()) {
        DriverAlert.alert(
          'Earlier start cancelled',
          'An administrator cancelled the earlier start. Start again to record a new charge.',
        );
      } else if (result?.ended_at && isCurrent()) {
        DriverAlert.alert(
          'Earlier charge recovered',
          'That charge has ended. Start again to record a new charge.',
        );
      }
      return result;
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && isCurrent()) {
        await load('refresh');
      }
      throw error;
    }
  }, [token, sessionKey, getChargingEvidence, isCurrentSession, load]);

  const runNativeQuickAction = useCallback(
    async (action: NativeQuickAction) => {
      if (
        !token ||
        token === 'mock-session-token' ||
        !isCurrentSession(sessionKey)
      ) {
        return;
      }

      const current = meRef.current;
      if (!current?.driver) {
        return;
      }

      const activeTrip = current.active_trip ?? null;
      const activeCharging = current.active_charging ?? null;
      const location = currentLocationFromMe(current);
      const vehicleId =
        current.vehicle?.id ??
        activeTrip?.vehicle_id ??
        activeCharging?.vehicle_id ??
        undefined;

      try {
        if (action === 'sos') {
          await api.reportIssue(token, {
            issue_type: 'need_help',
            trip_session_id: activeTrip?.id,
            vehicle_id: vehicleId,
            location,
            idempotency_key: nativeActionKey('sos'),
          });
        } else if (action === 'trip') {
          if (activeTrip) {
            await api.endTrip(token, {
              trip_session_id: activeTrip.id,
              location,
              idempotency_key: nativeActionKey('trip-end'),
            });
          } else {
            await api.startTrip(token, {
              origin: location,
              vehicle_id: vehicleId,
              idempotency_key: nativeActionKey('trip-start'),
            });
          }
        } else if (action === 'charging') {
          if (rawChargingContext.current?.key !== sessionKey) {
            return;
          }
          if (activeCharging) {
            await api.endCharging(token, {
              charging_session_id: activeCharging.id,
              soc_end: getChargingEvidence(
                activeCharging.vehicle_id,
                activeCharging.started_at ?? null,
              ).soc,
              idempotency_key: nativeActionKey('charge-end'),
            });
          } else {
            await startCharging();
          }
        } else if (vehicleId) {
          await api.assistantMessage(token, {
            driver_id: current.driver.id,
            vehicle_id: vehicleId,
            message:
              'Give me the most important driving guidance right now based on my current mobility context.',
            channel: 'app',
            location,
          });
        }

        await load('refresh');
      } catch (err) {
        console.warn(
          'Native quick action failed',
          err instanceof Error ? err.message : err,
        );
      }
    },
    [
      token,
      sessionKey,
      isCurrentSession,
      load,
      getChargingEvidence,
      startCharging,
    ],
  );

  useEffect(() => {
    if (!token || token === 'mock-session-token') {
      stopNativeQuickAccessNotification();
      return;
    }

    startNativeQuickAccessNotification().catch(err => {
      console.warn(
        'Native quick access notification failed',
        err instanceof Error ? err.message : err,
      );
    });
    const sub = subscribeNativeQuickActions(action => {
      runNativeQuickAction(action).catch(err => {
        console.warn(
          'Native quick action handler failed',
          err instanceof Error ? err.message : err,
        );
      });
    });

    if (me?.driver?.id) {
      consumePendingNativeQuickAction()
        .then(action => {
          if (action) {
            return runNativeQuickAction(action);
          }
          return undefined;
        })
        .catch(err => {
          console.warn(
            'Could not consume pending native quick action',
            err instanceof Error ? err.message : err,
          );
        });
    }

    return () => sub.remove();
  }, [token, me?.driver?.id, runNativeQuickAction]);

  // Initial load whenever a token becomes available.
  useEffect(() => {
    rawChargingContext.current = null;
    foreground.current = null;
    meRef.current = null;
    setMe(null);
    setAlerts([]);
    setError(null);
    setLastUpdated(null);
    setRefreshing(false);
    setSocketReady(false);
    setContextValid(false);
    if (token) {
      setLoading(true);
      load('initial');
    } else {
      setLoading(false);
      stopBackgroundLocation().catch(() => undefined);
      stopLiveMapSocket();
    }
    return () => {
      foreground.current = null;
      latestRequest.current?.controller.abort();
      latestRequest.current = null;
      stopLiveMapSocket();
    };
  }, [token, sessionKey, load]);

  // Pause polling when the app is backgrounded to save battery/data.
  useEffect(() => {
    const sub = AppState.addEventListener('change', state => {
      const wasActive = appActive.current;
      appActive.current = state === 'active';
      setAppVisible(appActive.current);
      if (!appActive.current) {
        setContextValid(false);
        withdrawSupervision('view_unavailable');
        stopLiveMapSocket();
        setSocketReady(false);
        latestRequest.current?.controller.abort();
      }
      if (!wasActive && appActive.current && token) {
        void load('refresh');
      }
    });
    return () => sub.remove();
  }, [token, load, withdrawSupervision]);

  useEffect(() => {
    const unsubscribe = NetInfo.addEventListener(state => {
      const available =
        state.isConnected === true && state.isInternetReachable !== false;
      const previous = networkState.current;
      networkState.current = available;
      setOnline(available);
      if (!available) {
        setContextValid(false);
        withdrawSupervision('offline');
        stopLiveMapSocket();
        setSocketReady(false);
        latestRequest.current?.controller.abort();
      } else if (previous === false && appActive.current && token) {
        void load('refresh');
      }
    });
    return unsubscribe;
  }, [withdrawSupervision, token, load]);

  useInterval(
    () => {
      if (appActive.current && token) {
        load('poll');
      }
    },
    token ? LIVE_POLL_INTERVAL_MS : null,
  );

  const refresh = useCallback(async () => {
    await load('refresh');
  }, [load]);

  const ackAlert = useCallback(
    async (alertId: string) => {
      if (!token || !isCurrentSession(sessionKey)) {
        return;
      }
      // Optimistic removal; reconcile on next poll.
      setAlerts(prev => prev.filter(a => a.id !== alertId));
      try {
        await api.ackAlert(token, alertId);
      } catch {
        // Re-sync if the ack failed.
        load('poll');
      }
    },
    [token, sessionKey, isCurrentSession, load],
  );

  const value = useMemo<LiveDataValue>(
    () => ({
      me: visibleMe,
      alerts: visibleMe ? alerts : [],
      loading,
      refreshing,
      error,
      lastUpdated,
      refresh,
      ackAlert,
      startCharging,
      getChargingEvidence,
      supervision: supervisor.supervision,
      withdrawSupervision,
      telemetry:
        visibleMe?.latest_telemetry ?? visibleMe?.vehicle?.latest ?? null,
      vehicle: visibleMe?.vehicle ?? null,
      driver: visibleMe?.driver ?? null,
    }),
    [
      visibleMe,
      alerts,
      loading,
      refreshing,
      error,
      lastUpdated,
      refresh,
      ackAlert,
      startCharging,
      getChargingEvidence,
      supervisor.supervision,
      withdrawSupervision,
    ],
  );

  return (
    <LiveDataContext.Provider value={value}>
      {children}
    </LiveDataContext.Provider>
  );
};

export function useLiveData() {
  const value = useContext(LiveDataContext);
  if (!value) {
    throw new Error('useLiveData must be used inside LiveDataProvider');
  }
  return value;
}
