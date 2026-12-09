import React from 'react';
import {act, create} from 'react-test-renderer';
import {useAuthenticatedScreen} from '../src/navigation/useAuthenticatedScreen';
let tree;
afterEach(() => {
  if (tree) act(() => tree.unmount());
  tree = null;
});
function Screen({token, navigation}) {
  return useAuthenticatedScreen(token, navigation) ? <privateRecords /> : null;
}
test('credential rotation keeps a signed-in screen available', () => {
  const navigation = {reset: jest.fn()};
  act(() => {
    tree = create(<Screen token="before" navigation={navigation} />);
  });
  act(() => {
    tree.update(<Screen token="after" navigation={navigation} />);
  });
  expect(tree.toJSON().type).toBe('privateRecords');
  expect(navigation.reset).not.toHaveBeenCalled();
});
test('session withdrawal immediately hides the private tab tree and returns to sign-in', () => {
  const navigation = {reset: jest.fn()};
  act(() => {
    tree = create(<Screen token="before" navigation={navigation} />);
  });
  act(() => {
    tree.update(<Screen token={null} navigation={navigation} />);
  });
  expect(tree.toJSON()).toBeNull();
  expect(navigation.reset).toHaveBeenCalledWith({index: 0, routes: [{name: 'Auth'}]});
});
test('an unauthenticated main screen never renders private tabs', () => {
  const navigation = {reset: jest.fn()};
  act(() => {
    tree = create(<Screen token={null} navigation={navigation} />);
  });
  expect(tree.toJSON()).toBeNull();
  expect(navigation.reset).toHaveBeenCalledTimes(1);
});
