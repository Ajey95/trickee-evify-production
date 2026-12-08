import React, {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {
  AppState,
  ScrollView,
  Share,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native';
import {useIsFocused} from '@react-navigation/native';
import NetInfo from '@react-native-community/netinfo';
import DetailHeader from '../../components/DetailHeader';
import {
  EarningsButton,
  EarningsChoice,
  earningsStyles as s,
} from '../../components/EarningsControls';
import {useAuth} from '../../context/AuthContext';
import {API_BASE_URL} from '../../config';
import {CommandBook} from '@trickee/driver-product/model';
import {privateClient} from '@trickee/driver-product/session';
import {UIContext, ClientContext, type UI} from '@trickee/driver-product/ui';
import {DriverProduct, type Destination} from '@trickee/driver-product/Driver';

const controls: UI = {
  Section: ({title, children}) => (
    <View style={s.card}>
      {title && (
        <Text accessibilityRole="header" style={s.title}>
          {title}
        </Text>
      )}
      {children}
    </View>
  ),
  Text: ({children}) => (
    <Text selectable style={s.text}>
      {children}
    </Text>
  ),
  Status: ({children}) =>
    children ? (
      <Text accessibilityLiveRegion="polite" style={s.error}>
        {children}
      </Text>
    ) : null,
  Field: ({label, value, onChange, kind, secret}) => (
    <View style={s.field}>
      <Text style={s.label}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        secureTextEntry={secret}
        value={value}
        onChangeText={onChange}
        keyboardType={
          kind === 'integer'
            ? 'number-pad'
            : kind === 'decimal'
            ? 'decimal-pad'
            : 'default'
        }
        autoCorrect={false}
        autoCapitalize="none"
        placeholder={kind === 'date' ? 'YYYY-MM-DD' : undefined}
        placeholderTextColor="#778495"
        style={s.input}
      />
    </View>
  ),
  Choose: ({label, value, options, onChange}) => (
    <EarningsChoice
      label={label}
      value={value}
      onChange={onChange}
      options={options.map(o => ({value: o, label: o.replace(/_/g, ' ')}))}
    />
  ),
  Check: ({label, value, onChange}) => (
    <View style={s.field}>
      <Text style={s.label}>{label}</Text>
      <Switch
        accessibilityLabel={label}
        value={value}
        onValueChange={onChange}
      />
    </View>
  ),
  Button: EarningsButton,
};
function OwnerScreen({destination}: {destination: Destination}) {
  const {user, token, sessionKey, isCurrentSession} = useAuth();
  const focused = useIsFocused();
  const [online, connect] = useState<boolean | null>(null),
    [foreground, setForeground] = useState(AppState.currentState === 'active');
  const [commands] = useState(() => new CommandBook());
  useEffect(() => {
    const off = NetInfo.addEventListener(state =>
      connect(
        state.isConnected === true && state.isInternetReachable !== false,
      ),
    );
    const app = AppState.addEventListener('change', v =>
      setForeground(v === 'active'),
    );
    return () => {
      off();
      app.remove();
      commands.clear();
    };
  }, [commands]);
  const live = useRef(false);
  useLayoutEffect(() => {
    live.current = focused && online === true && foreground;
    return () => {
      live.current = false;
    };
  }, [focused, online, foreground]);
  const active = useCallback(
    () => live.current && isCurrentSession(sessionKey),
    [sessionKey, isCurrentSession],
  );
  const client = useMemo(
    () =>
      privateClient({
        base: API_BASE_URL,
        account: user?.id ?? '',
        token: token ?? '',
        active,
        commands,
        exportCsv: async text => {
          if (active()) {
            await Share.share({title: 'Monthly carbon CSV', message: text});
          }
        },
      }),
    [active, token, user?.id, commands],
  );
  return (
    <View style={s.page}>
      <DetailHeader title={destination} subtitle="Private driver records" />
      {!token || !user || user.role !== 'driver' ? (
        <Text accessibilityRole="alert" style={s.error}>
          Sign in with a driver account.
        </Text>
      ) : !online || !foreground || !focused ? (
        <Text accessibilityLiveRegion="polite" style={s.text}>
          {online === false
            ? 'Offline. Reconnect to load private records.'
            : 'Checking connection…'}
        </Text>
      ) : (
        <ScrollView
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={s.content}>
          <UIContext.Provider value={controls}>
            <ClientContext.Provider value={client}>
              <DriverProduct destination={destination} />
            </ClientContext.Provider>
          </UIContext.Provider>
        </ScrollView>
      )}
    </View>
  );
}
export default function ProductScreen({
  route,
}: {
  route: {name: 'WorkPlan' | 'Programmes'};
}) {
  const {user, token} = useAuth();
  return (
    <OwnerScreen
      key={JSON.stringify([user?.id, user?.driver_id, token])}
      destination={route.name === 'WorkPlan' ? 'Work plan' : 'Programmes'}
    />
  );
}
