import type {
  JourneyRequest,
  JourneyStatus,
  RoadPosition,
} from '@trickee/driver-product/journey';
import type {
  ChargingCostView,
  DriverFinanceAsset,
  EconomicsData,
  TripEconomics,
  StatementReceipt,
} from './economicsTypes';
/**
 * Trickee API client.
 *
 * One typed surface over the FastAPI backend. Every call unwraps the standard
 * `{success, data, message, error}` envelope and throws a typed {@link ApiError}
 * on transport failure, timeout, non-2xx status, or `success: false`.
 *
 * The base URL comes from src/config — never hardcode a URL here.
 */
import {API_BASE_URL, REQUEST_TIMEOUT_MS} from '../config';
import {
  normalizeKnownSupervisorFault,
  type KnownSupervisorFault,
} from './supervisorState';
import type {
  Alert,
  ApiResponse,
  AssistantReply,
  ChargerRecommendation,
  IssueType,
  LoginResponse,
  SignupVehicleOption,
  MobileChargingSession,
  MobileIssueEvent,
  MobileLocationPoint,
  MobileMe,
  MobileTripSession,
  MobileWaitEvent,
  TrackingState,
  Trip,
  User,
  VoiceCopilotReply,
  VoiceLiveContext,
  VoiceDestinationResolution,
  VoiceTranscription,
} from './types';

/** Error thrown by every client method. `status` is 0 for network/timeout. */
export class ApiError extends Error {
  status: number;
  isNetwork: boolean;
  isAuth: boolean;
  data: KnownSupervisorFault | null;

  constructor(
    message: string,
    status: number,
    data: KnownSupervisorFault | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isNetwork = status === 0;
    this.isAuth = status === 401 || status === 403;
    this.data = data;
  }
}

type RequestOptions = {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  token?: string | null;
  /** Query params; undefined/null values are dropped. */
  query?: Record<string, string | number | boolean | undefined | null>;
  signal?: AbortSignal;
  noStore?: boolean;
  responseKind?: 'csv';
};

export type MobileLocationPayload = {
  lat: number;
  lng: number;
  captured_at?: string;
  accuracy_m?: number;
  speed_mps?: number;
  heading_deg?: number;
  battery_pct?: number;
  tracking_state?: TrackingState;
  vehicle_id?: string;
  idempotency_key?: string;
};

function buildUrl(path: string, query?: RequestOptions['query']): string {
  let url = `${API_BASE_URL}${path}`;
  if (query) {
    const parts = Object.entries(query)
      .filter(([, v]) => v !== undefined && v !== null)
      .map(
        ([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`,
      );
    if (parts.length) {
      url += `?${parts.join('&')}`;
    }
  }
  return url;
}

async function request<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {method = 'GET', body, token, query, signal, noStore} = options;

  // Timeout via AbortController, merged with any caller-supplied signal.
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  const onAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener('abort', onAbort);
    }
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        ...(token ? {Authorization: `Bearer ${token}`} : {}),
        ...(noStore ? {'Cache-Control': 'no-store'} : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
      ...(noStore ? {cache: 'no-store' as const} : {}),
    });
  } catch (err) {
    const aborted = (err as Error)?.name === 'AbortError';
    throw new ApiError(
      aborted
        ? 'Request timed out. Check your connection and that the backend is running.'
        : 'Network error. Is the backend reachable?',
      0,
    );
  } finally {
    clearTimeout(timeout);
    if (signal) {
      signal.removeEventListener('abort', onAbort);
    }
  }

  let envelope: ApiResponse<T> | null = null;
  if (options.responseKind === 'csv' && response.ok && response.headers.get('content-type')?.includes('text/csv')) {
    return (await response.text()) as T;
  }
  try {
    envelope = (await response.json()) as ApiResponse<T>;
  } catch {
    envelope = null;
  }

  if (!response.ok || !envelope || !envelope.success) {
    const fault =
      response.status === 503 && envelope?.success === false
        ? normalizeKnownSupervisorFault(envelope.data)
        : null;
    const message =
      response.status === 503
        ? fault?.instruction ||
          'Current operational data is unavailable. Try again.'
        : envelope?.error ||
          envelope?.message ||
          `Request failed (${response.status})`;
    throw new ApiError(message, response.status, fault);
  }

  return envelope.data;
}

async function requestForm<T>(
  path: string,
  formData: FormData,
  options: Pick<RequestOptions, 'token' | 'query' | 'signal'> = {},
): Promise<T> {
  const {token, query, signal} = options;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  const onAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener('abort', onAbort);
    }
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        ...(token ? {Authorization: `Bearer ${token}`} : {}),
      },
      body: formData,
      signal: controller.signal,
    });
  } catch (err) {
    const aborted = (err as Error)?.name === 'AbortError';
    throw new ApiError(
      aborted
        ? 'Request timed out. Check your connection and that the backend is running.'
        : 'Network error. Is the backend reachable?',
      0,
    );
  } finally {
    clearTimeout(timeout);
    if (signal) {
      signal.removeEventListener('abort', onAbort);
    }
  }

  let envelope: ApiResponse<T> | null = null;
  try {
    envelope = (await response.json()) as ApiResponse<T>;
  } catch {
    envelope = null;
  }

  if (!response.ok || !envelope || !envelope.success) {
    const fault =
      response.status === 503 && envelope?.success === false
        ? normalizeKnownSupervisorFault(envelope.data)
        : null;
    const message =
      response.status === 503
        ? fault?.instruction ||
          'Current operational data is unavailable. Try again.'
        : envelope?.error ||
          envelope?.message ||
          `Request failed (${response.status})`;
    throw new ApiError(message, response.status, fault);
  }

  return envelope.data;
}

// ---- API surface ------------------------------------------------------------

export const api = {
  exportEarnings(token: string, assetId: string, start: string, end: string) {
    return request<string>('/mobile/finance/economics/export.csv', {
      token, responseKind: 'csv', noStore: true,
      query: {asset_id: assetId, start_date: start, end_date: end},
    });
  },
  // -- Auth --
  login(email: string, password: string) {
    return request<LoginResponse>('/auth/login', {
      method: 'POST',
      body: {email: email.trim().toLowerCase(), password},
    });
  },

  googleLogin(idToken: string) {
    return request<LoginResponse>('/auth/google-login', {
      method: 'POST',
      body: {id_token: idToken},
    });
  },

  refresh(refreshToken: string) {
    return request<LoginResponse>('/auth/refresh', {
      method: 'POST',
      body: {refresh_token: refreshToken},
    });
  },

  me(token: string, signal?: AbortSignal) {
    return request<User>('/auth/me', {token, signal});
  },

  logout(token: string, refreshToken?: string | null) {
    return request<{logged_out: boolean}>('/auth/logout', {
      method: 'POST',
      token,
      body: refreshToken ? {refresh_token: refreshToken} : undefined,
    });
  },

  signupOptions(signal?: AbortSignal) {
    return request<{vehicles: SignupVehicleOption[]}>('/auth/signup-options', {
      signal,
    });
  },

  accessRequest(payload: {
    email: string;
    full_name: string;
    company?: string;
    requested_role?: 'driver' | 'fleet_operator' | 'trickee_admin';
    requested_vehicle_id?: string;
  }) {
    return request<{status: string}>('/auth/access-request', {
      method: 'POST',
      body: payload,
    });
  },

  wsTicket(token: string, signal?: AbortSignal) {
    return request<{ticket: string; expires_in_seconds: number}>(
      '/auth/ws-ticket',
      {token, signal, noStore: true},
    );
  },

  supervisorStatus(token: string, vehicleId: string, signal?: AbortSignal) {
    return request<unknown>(
      `/predictions/${encodeURIComponent(vehicleId)}/status`,
      {
        token,
        signal,
        noStore: true,
      },
    );
  },

  registerFcmToken(
    token: string,
    fcmToken: string,
    platform: 'android' | 'ios' | 'web' = 'android',
    deviceLabel?: string,
  ) {
    return request<unknown>('/auth/fcm-token', {
      method: 'POST',
      token,
      body: {token: fcmToken, platform, device_label: deviceLabel},
    });
  },

  unregisterFcmToken(
    token: string,
    fcmToken: string,
    platform: 'android' | 'ios' | 'web' = 'android',
    deviceLabel?: string,
  ) {
    return request<{registered: boolean}>('/auth/fcm-token', {
      method: 'DELETE',
      token,
      body: {token: fcmToken, platform, device_label: deviceLabel},
    });
  },

  // -- Driver (mobile) --
  mobileMe(token: string, signal?: AbortSignal) {
    return request<MobileMe>('/mobile/me', {token, signal});
  },

  mobileAlerts(
    token: string,
    opts: {unresolvedOnly?: boolean; limit?: number} = {},
    signal?: AbortSignal,
  ) {
    return request<Alert[]>('/mobile/alerts', {
      token,
      signal,
      query: {unresolved_only: opts.unresolvedOnly, limit: opts.limit},
    });
  },

  ackAlert(token: string, alertId: string) {
    return request<Alert>(`/mobile/alerts/${alertId}/ack`, {
      method: 'POST',
      token,
    });
  },

  postLocation(token: string, payload: MobileLocationPayload) {
    return request<MobileLocationPoint>('/mobile/location', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  startTrip(
    token: string,
    payload: {
      destination_text?: string;
      destination_lat?: number;
      destination_lng?: number;
      origin?: {lat: number; lng: number};
      vehicle_id?: string;
      confidence?: number;
      idempotency_key?: string;
    } = {},
  ) {
    return request<MobileTripSession>('/mobile/trips/start', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  endTrip(
    token: string,
    payload: {
      trip_session_id?: string;
      location?: {lat: number; lng: number};
      idempotency_key?: string;
      commercial_ride_id?: string;
    } = {},
  ) {
    return request<MobileTripSession>('/mobile/trips/end', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  economicsContext(token: string) {
    return request<{
      assets: DriverFinanceAsset[];
      automatic_bill_collection: string;
    }>('/mobile/finance/economics/context', {token});
  },
  economicsDaily(
    token: string,
    assetId: string,
    startDate: string,
    endDate = startDate,
  ) {
    return request<EconomicsData>('/mobile/finance/economics', {
      token,
      query: {asset_id: assetId, start_date: startDate, end_date: endDate},
    });
  },
  economicsTrip(token: string, sessionId: string, assetId: string) {
    return request<TripEconomics>(
      `/mobile/finance/economics/trips/${encodeURIComponent(sessionId)}`,
      {token, query: {asset_id: assetId}},
    );
  },
  saveEconomicsStatement(
    token: string,
    sessionId: string,
    body: Record<string, unknown>,
  ) {
    return request<StatementReceipt>(
      `/mobile/finance/economics/trips/${encodeURIComponent(
        sessionId,
      )}/statement`,
      {token, method: 'POST', body},
    );
  },
  saveEconomicsExpense(token: string, body: Record<string, unknown>) {
    return request<StatementReceipt>('/mobile/finance/economics/expenses', {
      token,
      method: 'POST',
      body,
    });
  },
  saveEconomicsCoverage(token: string, body: Record<string, unknown>) {
    return request<StatementReceipt>('/mobile/finance/economics/coverage', {
      token,
      method: 'POST',
      body,
    });
  },
  saveEconomicsCharging(
    token: string,
    sessionId: string,
    body: Record<string, unknown>,
  ) {
    return request<ChargingCostView>(
      `/mobile/finance/economics/charging/${encodeURIComponent(sessionId)}`,
      {token, method: 'POST', body},
    );
  },
  tripEarningsCollection(token: string, sessionId: string) {
    return request<{
      enrolled: boolean;
      jobs: {
        id: string;
        asset_id: string;
        ride_id: string | null;
        status: string;
      }[];
    }>(`/mobile/finance/trips/${encodeURIComponent(sessionId)}/collection`, {
      token,
    });
  },

  submitTripEarnings(
    token: string,
    sessionId: string,
    body: {
      asset_id: string;
      ride_id: string;
      gross?: string;
      payout?: string;
      currency: string;
      source_reference: string;
    },
  ) {
    return request<{id: string; evidence_level: string}>(
      `/mobile/finance/trips/${encodeURIComponent(sessionId)}/earnings`,
      {method: 'POST', token, body},
    );
  },

  chargingSubmission(token: string, actionId: string, vehicleId?: string) {
    return request<MobileChargingSession | null>(
      '/mobile/charging/submission',
      {
        token,
        query: {action_id: actionId, vehicle_id: vehicleId},
      },
    );
  },

  startCharging(
    token: string,
    payload: {
      trip_session_id?: string;
      location?: {lat: number; lng: number};
      vehicle_id?: string;
      charger_name?: string;
      started_at?: string;
      soc_start?: number;
      idempotency_key?: string;
    } = {},
  ) {
    return request<MobileChargingSession>('/mobile/charging/start', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  endCharging(
    token: string,
    payload: {
      charging_session_id?: string;
      soc_end?: number;
      charged_kwh?: number;
      idempotency_key?: string;
    } = {},
  ) {
    return request<MobileChargingSession>('/mobile/charging/end', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  startWaiting(
    token: string,
    payload: {
      trip_session_id?: string;
      location?: {lat: number; lng: number};
      vehicle_id?: string;
      wait_type?: string;
      idempotency_key?: string;
    } = {},
  ) {
    return request<MobileWaitEvent>('/mobile/waiting/start', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  endWaiting(
    token: string,
    payload: {wait_event_id?: string; idempotency_key?: string} = {},
  ) {
    return request<MobileWaitEvent>('/mobile/waiting/end', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  reportIssue(
    token: string,
    payload: {
      issue_type: IssueType;
      message?: string;
      location?: {lat: number; lng: number};
      vehicle_id?: string;
      trip_session_id?: string;
      idempotency_key?: string;
    },
  ) {
    return request<MobileIssueEvent>('/mobile/issues', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  resolveVoiceDestination(
    token: string,
    payload: {
      transcript: string;
      current_location?: {lat: number; lng: number};
    },
  ) {
    return request<VoiceDestinationResolution>(
      '/mobile/voice/resolve-destination',
      {
        method: 'POST',
        token,
        body: payload,
      },
    );
  },

  voiceCopilot(
    token: string,
    payload: {
      transcript: string;
      vehicle_id?: string;
      current_location?: {lat: number; lng: number};
      live_context?: VoiceLiveContext;
    },
  ) {
    return request<VoiceCopilotReply>('/mobile/voice/copilot', {
      method: 'POST',
      token,
      body: payload,
    });
  },

  transcribeAssistantAudio(
    token: string,
    payload: {
      uri: string;
      name?: string;
      type?: string;
    },
  ) {
    const formData = new FormData();
    formData.append('file', {
      uri: payload.uri,
      name: payload.name || 'trickee-voice.m4a',
      type: payload.type || 'audio/mp4',
    } as unknown as Blob);
    return requestForm<VoiceTranscription>('/assistant/transcribe', formData, {
      token,
    });
  },

  postRoadPosition(token: string, body: RoadPosition) {
    return request<{accepted: boolean; reason: string}>('/routes/position', {
      method: 'POST',
      token,
      body,
    });
  },
  prepareJourney(token: string, body: JourneyRequest) {
    return request<JourneyStatus>('/routes/journeys', {
      method: 'POST',
      token,
      body,
    });
  },
  journeyStatus(token: string, generation: string) {
    return request<JourneyStatus>(
      `/routes/journeys/${encodeURIComponent(generation)}`,
      {token},
    );
  },
  cancelJourney(token: string, generation: string) {
    return request(`/routes/journeys/${encodeURIComponent(generation)}`, {
      method: 'DELETE',
      token,
    });
  },
  // -- Intelligence --
  recommendChargers(
    token: string,
    payload: {
      driver_id: string;
      vehicle_id: string;
      lat: number;
      lng: number;
      soc: number;
      destination_km: number;
      available_time_min: number;
    },
    signal?: AbortSignal,
  ) {
    return request<ChargerRecommendation>('/chargers/recommend', {
      method: 'POST',
      token,
      body: payload,
      signal,
    });
  },

  driverTrips(
    token: string,
    driverId: string,
    limit = 50,
    signal?: AbortSignal,
  ) {
    return request<Trip[]>(`/drivers/${driverId}/trips`, {
      token,
      query: {limit},
      signal,
    });
  },

  driverProfile(token: string, driverId: string, signal?: AbortSignal) {
    return request<Record<string, unknown>>(`/drivers/${driverId}/profile`, {
      token,
      signal,
    });
  },

  assistantMessage(
    token: string,
    payload: {
      driver_id: string;
      vehicle_id: string;
      message: string;
      channel?: 'app' | 'whatsapp';
      location?: {lat: number; lng: number};
    },
  ) {
    return request<AssistantReply>('/assistant/message', {
      method: 'POST',
      token,
      body: payload,
    });
  },
};
