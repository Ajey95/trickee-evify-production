import {useEffect} from 'react';

// Session withdrawal can originate in the live-data provider, independently
// of the menu's sign-out button. Hide its tree before resetting the entire root stack.
export function useAuthenticatedScreen(
  token: string | null,
  navigation: {reset: (state: {index: number; routes: {name: 'Auth'}[]}) => void},
) {
  useEffect(() => {
    if (!token) navigation.reset({index: 0, routes: [{name: 'Auth'}]});
  }, [token, navigation]);
  return Boolean(token);
}
