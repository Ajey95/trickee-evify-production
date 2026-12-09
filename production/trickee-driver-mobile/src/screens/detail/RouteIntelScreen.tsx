import {useRoadJourney} from '../../hooks/useRoadJourney';
import {RoadJourneyControls} from '../../components/RoadJourneyControls';
import React, {useCallback, useEffect, useState} from 'react';
import {View, Text, StyleSheet, ScrollView} from 'react-native';
import Icon from 'react-native-vector-icons/MaterialCommunityIcons';
import {Colors} from '../../constants/Colors';
import DetailHeader from '../../components/DetailHeader';
import GlassCard from '../../components/GlassCard';
import {LoadingState, EmptyState} from '../../components/StateViews';
import {useAuth} from '../../context/AuthContext';
import {useLiveData} from '../../context/LiveDataContext';
import {api} from '../../services/api';
import type {ChargerRecommendation} from '../../services/types';
import {useOperationalResponse} from '../../hooks/useOperationalResponse';
import SupervisorNotice from '../../components/SupervisorNotice';
import {observedSoc} from '../../services/observedTelemetry';

const fmt = (v: number | null | undefined, d = 1) =>
  typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '--';

const RouteIntelScreen: React.FC = () => {
  const {token} = useAuth();
  const {me, driver, vehicle, telemetry, supervision} = useLiveData();
  const trip = me?.active_trip;
  const destination =
    trip?.destination_lat != null && trip.destination_lng != null
      ? {lat: trip.destination_lat, lng: trip.destination_lng}
      : null;
  const journey = useRoadJourney(destination);
  const distanceKm = journey.distanceKm;
  const driverId = driver?.id,
    vehicleId = vehicle?.id;
  const latitude = telemetry?.lat,
    longitude = telemetry?.lng;
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const observation = observedSoc(telemetry);
  const soc = observation?.value;
  const requestSoc = telemetry?.soc ?? 0;
  const publication = useOperationalResponse<ChargerRecommendation>(
    JSON.stringify([
      driver?.id,
      vehicle?.id,
      telemetry?.lat,
      telemetry?.lng,
      requestSoc,
    ]),
    vehicle?.id,
  );
  const rec = publication.data;
  const {
    begin: beginResponse,
    receive: receiveResponse,
    fail: failResponse,
  } = publication;
  const status =
    publication.supervision?.mode === 'fault'
      ? publication.supervision
      : supervision;
  const range =
    status?.mode === 'verified' || status?.mode === 'estimated'
      ? status.range_lower_km
      : null;

  const load = useCallback(
    async (signal?: AbortSignal) => {
      if (
        !token ||
        !driverId ||
        !vehicleId ||
        latitude == null ||
        longitude == null ||
        distanceKm === null
      ) {
        setLoading(false);
        return;
      }
      setLoading(true);
      setError(null);
      const request = beginResponse();
      try {
        const result = await api.recommendChargers(
          token,
          {
            driver_id: driverId,
            vehicle_id: vehicleId,
            lat: latitude,
            lng: longitude,
            soc: requestSoc,
            destination_km: distanceKm,
            available_time_min: 30,
          },
          signal,
        );
        receiveResponse(request, result, signal);
      } catch (failure) {
        if (!signal?.aborted) {
          failResponse(request, failure, signal);
          setError('Could not load route intelligence.');
        }
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [
      token,
      driverId,
      vehicleId,
      latitude,
      longitude,
      requestSoc,
      distanceKm,
      beginResponse,
      receiveResponse,
      failResponse,
    ],
  );

  useEffect(() => {
    const c = new AbortController();
    load(c.signal);
    return () => c.abort();
  }, [load]);

  const best =
    status?.can_authorize &&
    rec?.decision_authorized === true &&
    rec.availability_confirmed === true
      ? rec.recommended_charger
      : null;

  return (
    <View style={styles.container}>
      <DetailHeader title="Route Intel" subtitle="Range & charging guidance" />
      {loading ? (
        <LoadingState label="Analyzing route…" />
      ) : !vehicle ? (
        <EmptyState
          icon="map-marker-off"
          title="No vehicle linked"
          subtitle="Route intelligence needs an assigned vehicle."
        />
      ) : (
        <ScrollView
          contentContainerStyle={styles.content}
          showsVerticalScrollIndicator={false}>
          <SupervisorNotice status={status} />
          <RoadJourneyControls
            journey={journey}
            hasDestination={Boolean(destination)}
          />
          {/* Range summary */}
          <GlassCard cornerRadius={18}>
            <View style={styles.rangeRow}>
              <View style={styles.rangeStat}>
                <Text style={styles.rangeValue}>{fmt(soc)}%</Text>
                <Text style={styles.rangeLabel}>REPORTED SOC</Text>
                <Text style={styles.rangeLabel}>
                  {observation
                    ? `Recorded ${new Date(
                        observation.recordedAt,
                      ).toLocaleString()}`
                    : 'Observation unavailable'}
                </Text>
              </View>
              <View style={styles.rangeDivider} />
              <View style={styles.rangeStat}>
                <Text style={[styles.rangeValue, {color: Colors.white}]}>
                  {fmt(range)} km
                </Text>
                <Text style={styles.rangeLabel}>PLANNING RESERVE ESTIMATE</Text>
              </View>
            </View>
            <View
              style={[
                styles.banner,
                {
                  backgroundColor: 'rgba(255,255,255,0.04)',
                },
              ]}>
              <Icon
                name="information-outline"
                size={16}
                color={Colors.trickeeYellow}
              />
              <Text style={styles.bannerText}>
                Range estimates do not approve this journey. Charger
                availability is unconfirmed.
              </Text>
            </View>
          </GlassCard>

          {/* Recommendation */}
          <View style={styles.sectionHeader}>
            <Icon name="ev-station" size={14} color={Colors.trickeeYellow} />
            <Text style={styles.sectionLabel}>RECOMMENDED CHARGER</Text>
          </View>

          {error || publication.error ? (
            <GlassCard cornerRadius={16}>
              <EmptyState
                icon="cloud-alert"
                title="Unavailable"
                subtitle={
                  publication.error ||
                  error ||
                  'Current guidance is unavailable.'
                }
              />
            </GlassCard>
          ) : best ? (
            <GlassCard cornerRadius={16}>
              <View style={styles.recContent}>
                <View style={styles.recTop}>
                  <View style={styles.recIcon}>
                    <Icon
                      name="ev-station"
                      size={22}
                      color={Colors.neonGreen}
                    />
                  </View>
                  <View style={{flex: 1}}>
                    <Text style={styles.recName}>{best.name || 'Charger'}</Text>
                    <Text style={styles.recMeta}>
                      {best.distance_km != null
                        ? `${best.distance_km.toFixed(1)} km away`
                        : ''}
                      {best.charger_type ? ` · ${best.charger_type}` : ''}
                    </Text>
                  </View>
                  {best.estimated_soc_gain != null && (
                    <View style={styles.gainPill}>
                      <Text style={styles.gainText}>
                        +{best.estimated_soc_gain}%
                      </Text>
                    </View>
                  )}
                </View>
                {rec?.reason ? (
                  <Text style={styles.reason}>{rec.reason}</Text>
                ) : null}
              </View>
            </GlassCard>
          ) : (
            <GlassCard cornerRadius={16}>
              <EmptyState
                icon="power-plug-off"
                title="No charger recommendation"
                subtitle="No charger context is available for your current location."
              />
            </GlassCard>
          )}

          {/* Alternatives */}
          {rec &&
            status?.mode !== 'fault' &&
            status?.mode !== 'unavailable' &&
            rec.alternatives.length > 0 && (
              <>
                <View style={styles.sectionHeader}>
                  <Icon
                    name="format-list-bulleted"
                    size={14}
                    color={Colors.trickeeYellow}
                  />
                  <Text style={styles.sectionLabel}>ALTERNATIVES</Text>
                </View>
                {rec.alternatives.map((c, i) => (
                  <GlassCard
                    key={`${c.name}-${i}`}
                    cornerRadius={14}
                    style={styles.altCard}>
                    <View style={styles.altRow}>
                      <Icon
                        name="ev-station"
                        size={18}
                        color={Colors.neonBlue}
                      />
                      <Text style={styles.altName}>{c.name || 'Charger'}</Text>
                      <Text style={styles.altDist}>
                        {c.distance_km != null
                          ? `${c.distance_km.toFixed(1)} km`
                          : '--'}
                      </Text>
                    </View>
                  </GlassCard>
                ))}
              </>
            )}
        </ScrollView>
      )}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {flex: 1, backgroundColor: Colors.appBackground},
  content: {padding: 16, gap: 14, paddingBottom: 40},
  rangeRow: {flexDirection: 'row', padding: 18, alignItems: 'center'},
  rangeStat: {flex: 1, alignItems: 'center', gap: 4},
  rangeValue: {fontSize: 30, fontWeight: '900', color: Colors.trickeeYellow},
  rangeLabel: {
    fontSize: 9,
    fontWeight: '700',
    color: 'rgba(255,255,255,0.4)',
    letterSpacing: 1,
  },
  rangeDivider: {
    width: 1,
    height: 44,
    backgroundColor: 'rgba(255,255,255,0.1)',
  },
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginHorizontal: 14,
    marginBottom: 14,
    padding: 12,
    borderRadius: 12,
  },
  bannerText: {
    flex: 1,
    fontSize: 12,
    color: 'rgba(255,255,255,0.85)',
    lineHeight: 17,
  },
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 4,
  },
  sectionLabel: {
    fontSize: 11,
    fontWeight: '700',
    color: 'rgba(255,255,255,0.5)',
    letterSpacing: 1,
  },
  recContent: {padding: 16, gap: 12},
  recTop: {flexDirection: 'row', alignItems: 'center', gap: 12},
  recIcon: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: 'rgba(57,255,20,0.1)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  recName: {fontSize: 16, fontWeight: '700', color: Colors.white},
  recMeta: {fontSize: 12, color: Colors.secondaryText, marginTop: 2},
  gainPill: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 12,
    backgroundColor: 'rgba(57,255,20,0.12)',
  },
  gainText: {fontSize: 13, fontWeight: '800', color: Colors.neonGreen},
  reason: {fontSize: 13, color: 'rgba(255,255,255,0.7)', lineHeight: 19},
  altCard: {marginBottom: 2},
  altRow: {flexDirection: 'row', alignItems: 'center', gap: 12, padding: 14},
  altName: {flex: 1, fontSize: 14, fontWeight: '600', color: Colors.white},
  altDist: {fontSize: 13, fontWeight: '700', color: Colors.trickeeYellow},
});

export default RouteIntelScreen;
