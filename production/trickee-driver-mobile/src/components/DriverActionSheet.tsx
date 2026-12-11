import React, {useState} from 'react';
import {
  Modal,
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
  ScrollView,
  Alert,
} from 'react-native';
import Icon from 'react-native-vector-icons/MaterialCommunityIcons';
import {Colors} from '../constants/Colors';
import {api} from '../services/api';
import {useAuth} from '../context/AuthContext';
import {useLiveData} from '../context/LiveDataContext';
import type {IssueType,MobileTripSession} from '../services/types';
import TripEarningsSheet from './TripEarningsSheet';
import {EarningsField} from './EarningsControls';
import {reportedChargingKwh} from '../services/chargingEvidence';
import {captureAndTranscribeVoice} from '../services/voiceInput';

type Props = {visible: boolean; onClose: () => void};

const ISSUE_OPTIONS: {type: IssueType; label: string; icon: string}[] = [
  {type: 'need_help', label: 'Need help', icon: 'hand-back-right'},
  {type: 'breakdown', label: 'Breakdown', icon: 'car-wrench'},
  {type: 'low_battery', label: 'Low battery', icon: 'battery-alert'},
  {type: 'puncture', label: 'Puncture', icon: 'tire'},
  {type: 'charger_not_working', label: 'Charger down', icon: 'ev-station'},
  {type: 'unsafe_route', label: 'Unsafe route', icon: 'shield-alert'},
  {type: 'accident', label: 'Accident', icon: 'alert-octagon'},
];

const key = (action: string) => `${action}-${Date.now()}`;

const DriverActionSheet: React.FC<Props> = ({visible, onClose}) => {
  const {token, user, sessionKey, isCurrentSession} = useAuth();
  const {me, telemetry, refresh, getChargingEvidence, startCharging} =
    useLiveData();
  const [busy, setBusy] = useState<string | null>(null);
  const [showIssues, setShowIssues] = useState(false);
  const [completedTrip,setCompletedTrip] = useState<MobileTripSession|null>(null);
  const [meter, setMeter] = useState<{sessionId: string; value: string} | null>(null);

  const activeTrip = me?.active_trip ?? null;
  const activeCharging = me?.active_charging ?? null;
  const meterKwh = meter && meter.sessionId === activeCharging?.id ? meter.value : '';
  const activeWaiting = me?.active_waiting ?? null;
  const vehicleId = me?.vehicle?.id ?? activeTrip?.vehicle_id ?? undefined;
  const currentLocation =
    telemetry?.lat != null && telemetry?.lng != null
      ? {lat: telemetry.lat, lng: telemetry.lng}
      : undefined;

  const run = async (label: string, fn: () => Promise<unknown>) => {
    if (!token || busy) {
      return;
    }
    setBusy(label);
    try {
      await fn();
      await refresh();
    } catch (err) {
      Alert.alert(
        'Action failed',
        err instanceof Error ? err.message : 'Please try again.',
      );
    } finally {
      setBusy(null);
    }
  };

  const reportIssue = (issue: IssueType) =>
    run(`issue-${issue}`, async () => {
      await api.reportIssue(token!, {
        issue_type: issue,
        trip_session_id: activeTrip?.id,
        vehicle_id: vehicleId,
        location: currentLocation,
        idempotency_key: key(issue),
      });
      setShowIssues(false);
      Alert.alert('Reported', 'Your issue was sent to the fleet operator.');
    });

  function changeCharging() {
    if (!token || !user || user.id !== me?.user.id || !isCurrentSession(sessionKey)) return;
    let chargedKwh: number | undefined;
    try {
      if (activeCharging) chargedKwh = reportedChargingKwh(meterKwh);
    } catch (e) {
      Alert.alert('Check purchased energy', e instanceof Error ? e.message : 'Enter the meter kWh or leave it blank.');
      return;
    }
    void run('charging', async () => {
      if (activeCharging) {
        await api.endCharging(token, {
          charging_session_id: activeCharging.id,
          soc_end: getChargingEvidence(activeCharging.vehicle_id, activeCharging.started_at ?? null).soc,
          charged_kwh: chargedKwh,
          idempotency_key: key('charge-end'),
        });
        setMeter(null);
      } else {
        await startCharging();
      }
    });
  }

  const startTripWithVoice = () => {
    if (!token || !user || user.id !== me?.user.id || !isCurrentSession(sessionKey)) return;
    void run('trip', async () => {
      const transcript = await captureAndTranscribeVoice(token);
      if (!isCurrentSession(sessionKey)) return;
      const resolution = await api.resolveVoiceDestination(token, {
        transcript,
        current_location: currentLocation,
      });
      if (!isCurrentSession(sessionKey)) return;
      if (!resolution.destination_text || resolution.needs_confirmation) {
        throw new Error('Say the destination again before starting the trip.');
      }
      await api.startTrip(token, {
        destination_text: resolution.destination_text,
        destination_lat: resolution.destination_lat ?? undefined,
        destination_lng: resolution.destination_lng ?? undefined,
        origin: currentLocation,
        vehicle_id: vehicleId,
        confidence: resolution.confidence ?? undefined,
        idempotency_key: key('trip-voice-start'),
      });
      if (isCurrentSession(sessionKey)) {
        Alert.alert('Trip started', `Destination captured: ${resolution.destination_text}`);
      }
    });
  };

  return (
    <><Modal
      visible={visible&&!completedTrip}
      animationType="slide"
      transparent
      onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <TouchableOpacity style={styles.backdropTouch} onPress={onClose} />
        <View style={styles.sheet}>
          <View style={styles.handle} />
          <View style={styles.headerRow}>
            <Text style={styles.title}>Driver Actions</Text>
            <TouchableOpacity onPress={onClose}>
              <Icon name="close" size={22} color={Colors.secondaryText} />
            </TouchableOpacity>
          </View>

          {/* Status summary */}
          <View style={styles.statusRow}>
            <StatusPill
              active={!!activeTrip}
              label={activeTrip ? 'On a trip' : 'Idle'}
              icon="navigation-variant"
            />
            {activeCharging && (
              <StatusPill active label="Charging" icon="ev-station" />
            )}
            {activeWaiting && (
              <StatusPill active label="Waiting" icon="timer-sand" />
            )}
          </View>

          <ScrollView
            style={styles.body}
            contentContainerStyle={styles.bodyContent}
            keyboardShouldPersistTaps="handled"
            showsVerticalScrollIndicator={false}>
            {!showIssues ? (
              <>
                <ActionButton
                  label={activeTrip ? 'End trip' : 'Start trip with voice'}
                  icon={activeTrip ? 'flag-checkered' : 'microphone'}
                  tone={activeTrip ? 'neutral' : 'primary'}
                  loading={busy === 'trip'}
                  onPress={() =>
                    run('trip', async () => {
                      if(activeTrip) {
                        const completed=await api.endTrip(token!, {
                            trip_session_id: activeTrip.id,
                            location: currentLocation,
                            idempotency_key: key('trip-end'),
                          });
                        setCompletedTrip(completed);
                      } else {
                        await api.startTrip(token!, {
                            origin: currentLocation,
                            vehicle_id: vehicleId,
                            idempotency_key: key('trip-start'),
                          });
                      }
                    })
                  }
                />
                {!activeTrip && (
                  <ActionButton
                    label="Start trip by voice"
                    icon="microphone"
                    tone="neutral"
                    loading={busy === 'trip'}
                    onPress={startTripWithVoice}
                  />
                )}
                {activeCharging && (
                  <EarningsField
                    label="Purchased meter kWh (optional)"
                    value={meterKwh}
                    onChange={value => setMeter({sessionId: activeCharging.id, value})}
                    numeric
                  />
                )}
                <ActionButton
                  label={activeCharging ? 'End charging' : 'Start charging'}
                  icon="ev-station"
                  tone="neutral"
                  loading={busy === 'charging'}
                  onPress={changeCharging}
                />
                <ActionButton
                  label={activeWaiting ? 'End waiting' : 'Start waiting'}
                  icon="timer-sand"
                  tone="neutral"
                  loading={busy === 'waiting'}
                  onPress={() =>
                    run('waiting', () =>
                      activeWaiting
                        ? api.endWaiting(token!, {
                            wait_event_id: activeWaiting.id,
                            idempotency_key: key('wait-end'),
                          })
                        : api.startWaiting(token!, {
                            trip_session_id: activeTrip?.id,
                            location: currentLocation,
                            vehicle_id: vehicleId,
                            wait_type: 'unknown',
                            idempotency_key: key('wait-start'),
                          }),
                    )
                  }
                />
                <ActionButton
                  label="Report issue / SOS"
                  icon="alert"
                  tone="danger"
                  onPress={() => setShowIssues(true)}
                />
              </>
            ) : (
              <>
                <TouchableOpacity
                  style={styles.backLink}
                  onPress={() => setShowIssues(false)}>
                  <Icon
                    name="chevron-left"
                    size={18}
                    color={Colors.trickeeYellow}
                  />
                  <Text style={styles.backLinkText}>Back to actions</Text>
                </TouchableOpacity>
                <Text style={styles.issuePrompt}>What's happening?</Text>
                <View style={styles.issueGrid}>
                  {ISSUE_OPTIONS.map(opt => (
                    <TouchableOpacity
                      key={opt.type}
                      style={styles.issueChip}
                      disabled={!!busy}
                      onPress={() => reportIssue(opt.type)}>
                      {busy === `issue-${opt.type}` ? (
                        <ActivityIndicator color={Colors.redSoft} />
                      ) : (
                        <>
                          <Icon
                            name={opt.icon}
                            size={20}
                            color={Colors.redSoft}
                          />
                          <Text style={styles.issueChipText}>{opt.label}</Text>
                        </>
                      )}
                    </TouchableOpacity>
                  ))}
                </View>
              </>
            )}
          </ScrollView>
        </View>
      </View>
    </Modal>{completedTrip&&<TripEarningsSheet visible sessionId={completedTrip.id} vehicleId={completedTrip.vehicle_id} completedAt={completedTrip.ended_at} onClose={()=>{setCompletedTrip(null);onClose();}}/>}</>
  );
};

const StatusPill: React.FC<{active: boolean; label: string; icon: string}> = ({
  active,
  label,
  icon,
}) => (
  <View style={[styles.pill, active && styles.pillActive]}>
    <Icon
      name={icon}
      size={13}
      color={active ? Colors.neonGreen : Colors.secondaryText}
    />
    <Text style={[styles.pillText, active && styles.pillTextActive]}>
      {label}
    </Text>
  </View>
);

const ActionButton: React.FC<{
  label: string;
  icon: string;
  tone: 'primary' | 'neutral' | 'danger';
  loading?: boolean;
  onPress: () => void;
}> = ({label, icon, tone, loading, onPress}) => (
  <TouchableOpacity
    style={[
      styles.action,
      tone === 'primary' && styles.actionPrimary,
      tone === 'danger' && styles.actionDanger,
    ]}
    onPress={onPress}
    disabled={loading}
    activeOpacity={0.8}>
    {loading ? (
      <ActivityIndicator
        color={tone === 'primary' ? Colors.buttonText : Colors.white}
      />
    ) : (
      <>
        <Icon
          name={icon}
          size={20}
          color={
            tone === 'primary'
              ? Colors.buttonText
              : tone === 'danger'
              ? Colors.redSoft
              : Colors.white
          }
        />
        <Text
          style={[
            styles.actionText,
            tone === 'primary' && styles.actionTextPrimary,
            tone === 'danger' && styles.actionTextDanger,
          ]}>
          {label}
        </Text>
      </>
    )}
  </TouchableOpacity>
);

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    justifyContent: 'flex-end',
    backgroundColor: 'rgba(0,0,0,0.55)',
  },
  backdropTouch: {...StyleSheet.absoluteFillObject},
  sheet: {
    backgroundColor: '#0B1018',
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    paddingHorizontal: 20,
    paddingBottom: 32,
    paddingTop: 10,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.08)',
    maxHeight: '80%',
  },
  handle: {
    width: 40,
    height: 4,
    borderRadius: 2,
    backgroundColor: 'rgba(255,255,255,0.2)',
    alignSelf: 'center',
    marginBottom: 12,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 14,
  },
  title: {fontSize: 20, fontWeight: '700', color: Colors.white},
  statusRow: {flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 8},
  pill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.05)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.08)',
  },
  pillActive: {
    backgroundColor: 'rgba(57,255,20,0.1)',
    borderColor: 'rgba(57,255,20,0.3)',
  },
  pillText: {fontSize: 12, fontWeight: '700', color: Colors.secondaryText},
  pillTextActive: {color: Colors.neonGreen},
  body: {marginTop: 6},
  bodyContent: {gap: 12, paddingBottom: 8},
  action: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
    height: 54,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.06)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.1)',
  },
  actionPrimary: {
    backgroundColor: Colors.trickeeYellow,
    borderColor: Colors.trickeeYellow,
  },
  actionDanger: {
    backgroundColor: 'rgba(255,68,68,0.1)',
    borderColor: 'rgba(255,138,128,0.4)',
  },
  actionText: {fontSize: 15, fontWeight: '700', color: Colors.white},
  actionTextPrimary: {color: Colors.buttonText},
  actionTextDanger: {color: Colors.redSoft},
  backLink: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginBottom: 4,
  },
  backLinkText: {fontSize: 14, fontWeight: '600', color: Colors.trickeeYellow},
  issuePrompt: {
    fontSize: 15,
    fontWeight: '700',
    color: Colors.white,
    marginBottom: 4,
  },
  issueGrid: {flexDirection: 'row', flexWrap: 'wrap', gap: 10},
  issueChip: {
    width: '47%',
    flexGrow: 1,
    height: 64,
    borderRadius: 14,
    backgroundColor: 'rgba(255,68,68,0.06)',
    borderWidth: 1,
    borderColor: 'rgba(255,138,128,0.25)',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  issueChipText: {fontSize: 12, fontWeight: '700', color: Colors.white},
});

export default DriverActionSheet;
