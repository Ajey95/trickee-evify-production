import React from 'react';
import {act, create} from 'react-test-renderer';
import vm from 'vm';
import OpenStreetMap from '../src/components/OpenStreetMap';

jest.mock('react-native-webview', () => ({WebView: 'WebView'}));
jest.mock('react-native-vector-icons/MaterialCommunityIcons', () => 'Icon');

test('map marker labels and identifiers stay data across the HTML and script boundaries', () => {
  const payload = `'</script><script>globalThis.compromised=true</script><img onerror="x">`;
  let view;
  act(() => {
    view = create(
      <OpenStreetMap
        markers={[
          {
            id: payload,
            title: payload,
            latitude: 21,
            longitude: 72,
            color: "red';globalThis.compromised=true;//",
          },
          {id: 'bad-coordinate', title: 'bad', latitude: NaN, longitude: 72},
        ]}
      />,
    );
  });
  try {
    const html = view.root.findByType('WebView').props.source.html;
    expect(html.includes(payload)).toBe(false);
    const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(
      -1,
    )[1];
    const popups = [],
      clicks = [],
      messages = [];
    const chain = {
      addTo() {
        return this;
      },
      bindPopup(value) {
        popups.push(value);
        return this;
      },
      on(name, handler) {
        clicks.push(handler);
        return this;
      },
    };
    const context = {
      L: {
        map: () => ({}),
        divIcon: x => x,
        marker: () => chain,
        tileLayer: () => chain,
      },
      document: {createElement: () => ({style: {}, textContent: ''})},
      window: {
        ReactNativeWebView: {
          postMessage: value => messages.push(JSON.parse(value)),
        },
      },
    };
    vm.runInNewContext(script, context);
    expect(context.compromised).toBeUndefined();
    expect(popups).toHaveLength(1);
    expect(popups[0].textContent).toBe(payload);
    clicks[0]();
    expect(messages.at(-1)).toEqual({type: 'marker', id: payload});
  } finally {
    act(() => view.unmount());
  }
});
