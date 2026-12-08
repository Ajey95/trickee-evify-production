import {getStateFromPath, getPathFromState} from '@react-navigation/native';

test('navigation query decoder accepts ordinary and malformed UTF-8 without changing route serialization', () => {
  const config = {screens: {Detail: 'detail'}};
  const state = getStateFromPath(
    '/detail?amount=%E2%82%B9%2010&tag=a&tag=b&empty=&percent=%25',
    config,
  );
  expect(state.routes[0].params).toEqual({
    amount: '₹ 10',
    tag: ['a', 'b'],
    empty: '',
    percent: '%',
  });
  expect(getPathFromState(state, config)).toContain('/detail?');
  expect(() =>
    getStateFromPath('/detail?value=%E0%A4%A', config),
  ).not.toThrow();
});
