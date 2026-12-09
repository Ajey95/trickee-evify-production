import {useEffect} from 'react';

// Session withdrawal can originate in the live-data provider, independently
// of the menu's sign-out button. Hide its tree before replacing the route.
export function useAuthenticatedScreen(
  token: string | null,
  navigation: {replace: (screen: 'Auth') => void},
) {
  useEffect(() => {
    if (!token) navigation.replace('Auth');
  }, [token, navigation]);
  return Boolean(token);
}
