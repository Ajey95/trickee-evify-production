import React from 'react';
import {TextInput, TouchableOpacity} from 'react-native';
import {act, create} from 'react-test-renderer';
import AIAssistantScreen from '../src/screens/detail/AIAssistantScreen';
import {api} from '../src/services/api';
import {
  recordAssistantVoiceClip,
  transcribeVoiceClip,
} from '../src/services/voiceInput';

let mockAuth, mockLive, view;
jest.mock('../src/context/AuthContext', () => ({useAuth: () => mockAuth}));
jest.mock('../src/context/LiveDataContext', () => ({
  useLiveData: () => mockLive,
}));
jest.mock('../src/services/api', () => ({
  api: {assistantMessage: jest.fn(), voiceCopilot: jest.fn()},
  ApiError: class extends Error {},
}));
jest.mock('../src/services/voiceInput', () => ({
  recordAssistantVoiceClip: jest.fn(),
  transcribeVoiceClip: jest.fn(),
}));
jest.mock('../src/services/voiceReply', () => ({
  speakAssistantReply: jest.fn(),
  stopAssistantSpeech: jest.fn(),
}));
jest.mock('../src/components/DetailHeader', () => () => null);
jest.mock('react-native-vector-icons/MaterialCommunityIcons', () => 'Icon');
const origin = Date.parse('2026-12-09T09:00:00Z');
const supervision = {
  vehicle_id: 'vehicle-a',
  policy_version: 'ev-supervisor-v1',
  mode: 'verified',
  source: 'v4.1',
  can_authorize: true,
  evaluated_at: '2026-12-09T09:00:00Z',
  expires_at: '2026-12-09T09:00:15Z',
  estimated_soc_pct: 40,
  range_lower_km: 22,
  confidence: 'engineering_reserve',
  safety_revision: 4,
  reason_codes: [],
};
const reply = {answer: 'Scoped planning reserve 22 km', supervision};
const deferred = () => {
  let resolve;
  const promise = new Promise(done => {
    resolve = done;
  });
  return {promise, resolve};
};
const text = node =>
  typeof node === 'string'
    ? node
    : Array.isArray(node)
    ? node.map(text).join(' ')
    : node?.children?.map(text).join(' ') || '';
beforeEach(() => {
  jest.useFakeTimers({now: origin});
  jest.clearAllMocks();
  mockAuth = {
    token: 'test-only-a',
    sessionKey: {},
    isCurrentSession: key => key === mockAuth.sessionKey,
  };
  mockLive = {
    driver: {id: 'driver-a'},
    vehicle: {id: 'vehicle-a'},
    telemetry: {soc: 40},
    supervision,
    withdrawSupervision: jest.fn(),
  };
  api.assistantMessage.mockResolvedValue(reply);
});
afterEach(() => {
  if (view) {
    act(() => view.unmount());
  }
  view = null;
  jest.useRealTimers();
});
const mount = async () =>
  act(async () => {
    view = create(<AIAssistantScreen />);
  });
const send = async () => {
  await act(async () =>
    view.root.findByType(TextInput).props.onChangeText('How much reserve?'),
  );
  await act(async () => {
    view.root.findByType(TextInput).props.onSubmitEditing();
  });
};

test('a rendered assistant reserve withdraws at expiry without another reply or frame', async () => {
  await mount();
  await send();
  expect(text(view.toJSON())).toContain(reply.answer);
  await act(async () => jest.advanceTimersByTime(15_000));
  expect(text(view.toJSON())).not.toContain(reply.answer);
});

test('an old account assistant reply cannot append to the next account conversation', async () => {
  const old = deferred();
  api.assistantMessage.mockReturnValueOnce(old.promise);
  await mount();
  await send();
  mockAuth = {...mockAuth, token: 'test-only-b', sessionKey: {}};
  mockLive = {
    ...mockLive,
    driver: {id: 'driver-b'},
    vehicle: {id: 'vehicle-b'},
  };
  await act(async () => view.update(<AIAssistantScreen />));
  await act(async () => old.resolve(reply));
  expect(text(view.toJSON())).not.toContain(reply.answer);
});

test('a voice capture completed after account change cannot transcribe or submit using the retired account', async () => {
  const capture = deferred();
  recordAssistantVoiceClip.mockReturnValueOnce(capture.promise);
  transcribeVoiceClip.mockResolvedValue('Retired voice prompt');
  api.voiceCopilot.mockResolvedValue({...reply, voice_response: reply.answer});
  await mount();
  const mic = view.root
    .findAllByType(TouchableOpacity)
    .find(button => button.findAllByProps({name: 'microphone'}).length);
  let listening;
  await act(async () => {
    listening = mic.props.onPress();
  });
  mockAuth = {...mockAuth, token: 'test-only-b', sessionKey: {}};
  await act(async () => view.update(<AIAssistantScreen />));
  await act(async () => {
    capture.resolve('file:///test-only-clip.m4a');
    jest.advanceTimersByTime(1000);
  });
  expect(transcribeVoiceClip).not.toHaveBeenCalled();
  expect(api.voiceCopilot).not.toHaveBeenCalled();
  // The retired asynchronous operation may finish without publishing.
  void listening;
});
