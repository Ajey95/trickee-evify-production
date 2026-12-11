import {useEffect, useMemo, useState} from 'react';
import {AppState} from 'react-native';
import {useIsFocused} from '@react-navigation/native';
import {useJourney} from '@trickee/driver-product/useJourney';
import {journeyDistance} from '@trickee/driver-product/journey';
import {useAuth} from '../context/AuthContext';
import {useLiveData} from '../context/LiveDataContext';
import {api} from '../services/api';

export function useRoadJourney(
  destination?: {lat: number; lng: number} | null,
) {
  const {token} = useAuth();
  const {driver, vehicle} = useLiveData();
  const focused = useIsFocused();
  const [foreground, setForeground] = useState(
    AppState.currentState === 'active',
  );
  useEffect(() => {
    const listener = AppState.addEventListener('change', state =>
      setForeground(state === 'active'),
    );
    return () => listener.remove();
  }, []);
  const transport = useMemo(
    () => ({
      prepare: (body: Parameters<typeof api.prepareJourney>[1]) =>
        api.prepareJourney(token || '', body),
      status: (generation: string) =>
        api.journeyStatus(token || '', generation),
      cancel: (generation: string) =>
        api.cancelJourney(token || '', generation),
    }),
    [token],
  );
  const scope = JSON.stringify([driver?.id, vehicle?.id, destination]);
  const journey = useJourney(
    scope,
    transport,
    Boolean(token && focused && foreground),
  );
  return {
    ...journey,
    distanceKm: journeyDistance(journey.status),
    prepareSelected: () => {
      if (!driver || !vehicle || !destination) return;
      return journey.prepare({
        vehicle_id: vehicle.id,
        driver_id: driver.id,
        waypoints: [destination],
        preview: true,
        trip_id: null,
      });
    },
  };
}
