import React from 'react';
import {View, Text, StyleSheet} from 'react-native';
import {
  FAULT_INSTRUCTION,
  type SupervisorStatus,
} from '../services/supervisorState';

export default function SupervisorNotice({
  status,
}: {
  status: SupervisorStatus | null | undefined;
}) {
  const mode = status?.mode || 'unavailable';
  const title =
    mode === 'fault'
      ? 'Vehicle fault · inspection required'
      : mode === 'verified'
      ? 'Model policy eligible · reserve estimate'
      : mode === 'estimated'
      ? 'GPS baseline estimate · informational only'
      : 'Vehicle guidance unavailable';
  return (
    <View style={styles.box} accessibilityLiveRegion="polite">
      <Text style={styles.title}>{title}</Text>
      {mode === 'fault' && (
        <Text accessibilityRole="alert" style={styles.fault}>
          {status?.instruction || FAULT_INSTRUCTION}
        </Text>
      )}
      <Text style={styles.text}>
        {mode === 'estimated'
          ? 'GPS/vehicle baseline accuracy is unvalidated. '
          : mode === 'verified'
          ? 'Engineering reserve; not a calibrated probability. '
          : ''}
        No route approval or driving permission is implied.
      </Text>
      {status?.input_end_at &&
        (mode === 'verified' || mode === 'estimated') && (
          <Text style={styles.text}>
            Input through {new Date(status.input_end_at).toLocaleString()};
            expires{' '}
            {status.expires_at
              ? new Date(status.expires_at).toLocaleString()
              : 'unavailable'}
            .
          </Text>
        )}
      {status?.reason_codes?.length ? (
        <Text style={styles.text}>
          {status.reason_codes.join(', ').replace(/_/g, ' ')}
        </Text>
      ) : null}
    </View>
  );
}
const styles = StyleSheet.create({
  box: {
    padding: 12,
    gap: 5,
    borderRadius: 12,
    backgroundColor: 'rgba(255,255,255,0.04)',
  },
  title: {color: '#FFCA20', fontSize: 12, fontWeight: '700'},
  text: {color: '#9CA3AF', fontSize: 11, lineHeight: 16},
  fault: {color: '#FF6B6B', fontSize: 13, lineHeight: 18},
});
