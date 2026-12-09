import React, {memo, useEffect, useMemo, useRef, useState} from 'react';
import {
  AppState,
  ScrollView,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native';
import {useIsFocused} from '@react-navigation/native';
import NetInfo from '@react-native-community/netinfo';
import DetailHeader from '../../components/DetailHeader';
import {saveReport} from '../../services/saveReport';
import {FinancialBars} from '../../components/FinancialBars';
import {
  EarningsButton,
  EarningsChoice,
  earningsStyles as s,
} from '../../components/EarningsControls';
import {useAuth} from '../../context/AuthContext';
import {API_BASE_URL} from '../../config';
import {
  usePrivateWorkspace,
  workspaceIdentity,
} from '@trickee/driver-product/usePrivateWorkspace';
import {UIContext, ClientContext, type UI} from '@trickee/driver-product/ui';
import {DriverProduct, type Destination} from '@trickee/driver-product/Driver';

const controls: UI = {
  Bars: FinancialBars,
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
const RetainedTree = memo(function RetainedTree({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
});
function OwnerScreen({destination}: {destination: Destination}) {
  const {user, token, loading, sessionKey, isCurrentSession} = useAuth();
  const focused = useIsFocused();
  const [online, connect] = useState<boolean | null>(null);
  const [foreground, setForeground] = useState(
    AppState.currentState === 'active',
  );
  useEffect(() => {
    const off = NetInfo.addEventListener(state =>
      connect(
        state.isConnected === true && state.isInternetReachable !== false,
      ),
    );
    const app = AppState.addEventListener('change', state =>
      setForeground(state === 'active'),
    );
    return () => {
      off();
      app.remove();
    };
  }, []);
  // Parent identity key guarantees a signed-in driver for this mounted owner.
  const workspace = usePrivateWorkspace({
    user: user!,
    base: API_BASE_URL,
    token: token || '',
    reauthorizing: loading,
    readOnly: user?.access_mode === 'read_only',
    available: focused && online === true && foreground,
    generation: sessionKey,
    credentialCurrent: () => isCurrentSession(sessionKey),
    exportCsv: async (text, filename='trickee-monthly-carbon.csv', current, refresh) => {
      return saveReport(text, filename, () => isCurrentSession(sessionKey) && Boolean(current?.()), refresh);
    },
  });
  const {
    client,
    phase,
    retained,
    commands,
    held,
    activeLabel,
    everReady,
    treeVersion,
    current,
    discard,
  } = workspace;
  const display = useRef({retained});
  display.current.retained = retained;
  const adapted = useMemo<UI>(
    () => ({
      ...controls,
      Text: props =>
        display.current.retained ? null : <controls.Text {...props} />,
      Status: ({children}) => (
        <controls.Status>
          {display.current.retained && children === 'Loading�'
            ? 'Awaiting record refresh.'
            : display.current.retained && children === 'Recorded by server.'
            ? 'Request receipt retained; awaiting record reconciliation.'
            : children}
        </controls.Status>
      ),
      Field: props => (
        <View
          pointerEvents={
            held.current && commands.entries.size ? 'none' : 'auto'
          }>
          <controls.Field
            {...props}
            onChange={value => {
              if (!held.current || !commands.entries.size)
                props.onChange(value);
            }}
          />
        </View>
      ),
      Choose: props => (
        <View
          pointerEvents={
            held.current && commands.entries.size ? 'none' : 'auto'
          }>
          <controls.Choose
            {...props}
            onChange={value => {
              if (!held.current || !commands.entries.size)
                props.onChange(value);
            }}
          />
        </View>
      ),
      Check: props => (
        <View
          pointerEvents={
            held.current && commands.entries.size ? 'none' : 'auto'
          }>
          <controls.Check
            {...props}
            onChange={value => {
              if (!held.current || !commands.entries.size)
                props.onChange(value);
            }}
          />
        </View>
      ),
      Button: props => {
        const pinned = held.current && commands.entries.size > 0;
        const matches = [...commands.entries.values()].filter(
          entry => entry.label === props.label,
        );
        const retryReady =
          matches.some(entry => !entry.busy) &&
          !matches.some(entry => entry.busy);
        return (
          <controls.Button
            {...props}
            disabled={pinned ? !retryReady : props.disabled}
            onPress={() => {
              activeLabel.current = props.label;
              props.onPress();
            }}
          />
        );
      },
    }),
    [commands, held, activeLabel],
  );
  const children = <DriverProduct destination={destination} />;
  const frozen = useRef({children, controls: adapted});
  const visible = phase === 'ready' && current();
  if (visible) frozen.current = {children, controls: {...adapted}};
  return (
    <View style={s.page}>
      <DetailHeader title={destination} subtitle="Private driver records" />
      {phase === 'blocked' ? (
        <Text accessibilityRole="alert" style={s.error}>
          Account, assignment or permission changed. Reopen the workspace.
        </Text>
      ) : (
        <>
          {!visible && (
            <Text accessibilityLiveRegion="polite" style={s.text}>
              {online === false
                ? 'Offline. Reconnect to reauthorize the retained draft.'
                : 'Reauthorizing private workspace. Facts and controls withheld.'}
            </Text>
          )}
          {retained && visible && (
            <View style={s.card}>
              <Text accessibilityLiveRegion="polite" style={s.text}>
                Retained draft from{' '}
                {workspace.savedAt.current
                  ? new Date(workspace.savedAt.current).toLocaleString()
                  : 'the earlier view'}
                . Awaiting record refresh/reconciliation. Read-only facts and
                handles are withheld.
                {commands.entries.size > 0
                  ? ' Retry the same pending change or discard its draft. Discarding does not cancel a request already recorded by the server.'
                  : ''}
              </Text>
              <EarningsButton
                label="Discard retained draft and refresh records"
                disabled={[...commands.entries.values()].some(
                  entry => entry.busy,
                )}
                onPress={discard}
              />
            </View>
          )}
          {everReady.current && (
            <View
              style={visible ? {flex: 1} : {display: 'none'}}
              pointerEvents={visible ? 'auto' : 'none'}
              accessibilityElementsHidden={!visible}
              importantForAccessibility={
                visible ? 'auto' : 'no-hide-descendants'
              }>
              <ScrollView
                keyboardShouldPersistTaps="handled"
                contentContainerStyle={s.content}>
                <UIContext.Provider value={frozen.current.controls}>
                  <ClientContext.Provider value={client}>
                    <RetainedTree key={treeVersion}>
                      {frozen.current.children}
                    </RetainedTree>
                  </ClientContext.Provider>
                </UIContext.Provider>
              </ScrollView>
            </View>
          )}
        </>
      )}
    </View>
  );
}
export default function ProductScreen({
  route,
}: {
  route: {name: 'WorkPlan' | 'Programmes' | 'VehicleHistory'};
}) {
  const {user, token} = useAuth();
  if (!token || !user || user.role !== 'driver')
    return (
      <Text accessibilityRole="alert" style={s.error}>
        Sign in with a driver account.
      </Text>
    );
  return (
    <OwnerScreen
      key={JSON.stringify([API_BASE_URL, workspaceIdentity(user)])}
      destination={route.name === 'WorkPlan' ? 'Work plan' : route.name==='VehicleHistory'?'Vehicle history':'Programmes'}
    />
  );
}
