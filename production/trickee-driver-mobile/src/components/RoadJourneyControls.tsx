import React from 'react';
import {Text, View, TouchableOpacity} from 'react-native';
import {Colors} from '../constants/Colors';
import type {useRoadJourney} from '../hooks/useRoadJourney';

export function RoadJourneyControls({
  journey,
  hasDestination,
}: {
  journey: ReturnType<typeof useRoadJourney>;
  hasDestination: boolean;
}) {
  return (
    <View style={{padding: 16, gap: 10}}>
      <Text style={{color: Colors.secondaryText}}>
        {journey.error ||
          (journey.status
            ? `Journey preview: ${journey.status.state}. ${
                journey.status.reason || ''
              }`
            : 'Prepare the selected destination using a fresh phone GPS fix. Road readiness does not authorize driving.')}
      </Text>
      {!hasDestination && (
        <Text style={{color: Colors.secondaryText}}>
          Set a trip destination first.
        </Text>
      )}
      <TouchableOpacity
        accessibilityRole="button"
        accessibilityLabel="Prepare journey preview"
        disabled={!hasDestination || journey.preparing}
        onPress={() => void journey.prepareSelected()}
        style={{padding: 12, opacity: hasDestination ? 1 : 0.5}}>
        <Text style={{color: Colors.trickeeYellow}}>
          Prepare journey preview
        </Text>
      </TouchableOpacity>
      {journey.status && (
        <TouchableOpacity
          accessibilityRole="button"
          accessibilityLabel="Cancel journey preview"
          onPress={() => void journey.cancel()}
          style={{padding: 12}}>
          <Text style={{color: Colors.trickeeYellow}}>
            Cancel journey preview
          </Text>
        </TouchableOpacity>
      )}
    </View>
  );
}
