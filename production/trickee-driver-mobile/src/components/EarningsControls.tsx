import React from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
} from 'react-native';
import {Colors} from '../constants/Colors';
export function EarningsField({
  label,
  value,
  onChange,
  numeric = false,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  numeric?: boolean;
  placeholder?: string;
}) {
  return (
    <View style={earningsStyles.field}>
      <Text style={earningsStyles.label}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        value={value}
        onChangeText={onChange}
        keyboardType={numeric ? 'decimal-pad' : 'default'}
        maxLength={255}
        autoCapitalize="none"
        placeholder={placeholder}
        placeholderTextColor="#778495"
        style={earningsStyles.input}
      />
    </View>
  );
}
export function EarningsChoice({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: {value: string; label: string}[];
}) {
  return (
    <View style={earningsStyles.field}>
      <Text style={earningsStyles.label}>{label}</Text>
      <View style={earningsStyles.choices}>
        {options.map(option => (
          <TouchableOpacity
            accessibilityRole="button"
            accessibilityState={{selected: option.value === value}}
            key={option.value}
            onPress={() => onChange(option.value)}
            style={[
              earningsStyles.choice,
              option.value === value && earningsStyles.selected,
            ]}>
            <Text style={earningsStyles.text}>{option.label}</Text>
          </TouchableOpacity>
        ))}
      </View>
    </View>
  );
}
export function EarningsButton({
  label,
  onPress,
  disabled = false,
  busy = false,
}: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  busy?: boolean;
}) {
  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={label}
      disabled={disabled || busy}
      onPress={onPress}
      style={[earningsStyles.button, (disabled || busy) && {opacity: 0.45}]}>
      {busy ? (
        <ActivityIndicator color={Colors.buttonText} />
      ) : (
        <Text style={earningsStyles.buttonText}>{label}</Text>
      )}
    </TouchableOpacity>
  );
}
export const earningMoney = (
  value: number | null | undefined,
  currency = 'INR',
) =>
  value == null
    ? 'Unavailable'
    : `${currency} ${value.toLocaleString('en-IN', {
        maximumFractionDigits: 2,
      })}`;
export function earningsDay(iso: string, zone = 'Asia/Kolkata') {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date(iso));
  return ['year', 'month', 'day']
    .map(k => parts.find(p => p.type === k)?.value)
    .join('-');
}
export const earningsStyles = StyleSheet.create({
  page: {flex: 1, backgroundColor: '#04060A'},
  content: {padding: 18, paddingBottom: 45, gap: 18},
  card: {
    backgroundColor: '#0c131c',
    borderColor: '#27333f',
    borderWidth: 1,
    borderRadius: 16,
    padding: 16,
    gap: 12,
  },
  title: {color: Colors.white, fontSize: 21, fontWeight: '700'},
  subtitle: {color: Colors.secondaryText, fontSize: 13, lineHeight: 20},
  text: {color: Colors.white, fontSize: 14, lineHeight: 21},
  accent: {color: Colors.trickeeYellow, fontSize: 13, lineHeight: 20},
  error: {color: '#ffb779', fontSize: 13, lineHeight: 20},
  field: {gap: 7},
  label: {color: Colors.secondaryText, fontSize: 12},
  input: {
    borderColor: '#34414e',
    borderWidth: 1,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 12,
    color: Colors.white,
    fontSize: 14,
    backgroundColor: '#070c12',
  },
  choices: {flexDirection: 'row', flexWrap: 'wrap', gap: 8},
  choice: {
    borderWidth: 1,
    borderColor: '#34414e',
    borderRadius: 10,
    padding: 10,
  },
  selected: {borderColor: Colors.trickeeYellow, backgroundColor: '#403712'},
  button: {
    backgroundColor: Colors.trickeeYellow,
    borderRadius: 10,
    padding: 13,
    alignItems: 'center',
  },
  buttonText: {color: Colors.buttonText, fontSize: 14, fontWeight: '700'},
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 10,
  },
  large: {color: Colors.white, fontSize: 25, fontWeight: '700'},
  divider: {borderTopColor: '#27333f', borderTopWidth: 1, paddingTop: 12},
  link: {color: Colors.trickeeYellow, fontSize: 13, lineHeight: 20},
  check: {flexDirection: 'row', alignItems: 'center', gap: 10},
  checkLabel: {color: Colors.white, fontSize: 13, flex: 1, lineHeight: 20},
  badge: {color: '#74d9b8', fontSize: 12},
  small: {color: Colors.secondaryText, fontSize: 11, lineHeight: 17},
  close: {padding: 8, alignSelf: 'flex-end'},
  modal: {flex: 1, backgroundColor: '#04060A', paddingTop: 20},
  modalTitle: {paddingHorizontal: 18, paddingBottom: 12},
  chartRow: {flexDirection: 'row', alignItems: 'center', gap: 10},
  chartTrack: {
    flex: 1,
    height: 10,
    backgroundColor: '#253442',
    borderRadius: 6,
  },
  chartFill: {height: 10, borderRadius: 6, backgroundColor: '#56d4b1'},
  chartLabel: {color: Colors.secondaryText, width: 82, fontSize: 11},
});
