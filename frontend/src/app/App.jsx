import React, { useCallback, useEffect, useState } from "react";
import { Provider } from "react-redux";
import { Theme } from "@astryxdesign/core/theme";
import { ToastViewport } from "@astryxdesign/core/Toast";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import { store as defaultStore } from "./store";
import { LogInteractionPage } from "../features/interactions/pages/LogInteractionPage";
import { AdminLoginPage } from "../features/auth/AdminLoginPage";
import { authApi } from "../features/auth/authApi";
import { setUnauthorizedHandler } from "../features/interactions/services/interactionApi";

export function App({ store = defaultStore }) {
  const [authState, setAuthState] = useState({
    checking: true,
    authenticated: false,
    expiresAt: null,
    expiredNotice: false,
  });

  const handleForceLogout = useCallback((expired = true) => {
    setAuthState({
      checking: false,
      authenticated: false,
      expiresAt: null,
      expiredNotice: expired,
    });
  }, []);

  useEffect(() => {
    let active = true;
    setUnauthorizedHandler(() => handleForceLogout(true));

    authApi
      .checkSession()
      .then((session) => {
        if (!active) return;
        setAuthState({
          checking: false,
          authenticated: Boolean(session?.authenticated),
          expiresAt: session?.expires_at || null,
          expiredNotice: false,
        });
      })
      .catch(() => {
        if (!active) return;
        setAuthState({
          checking: false,
          authenticated: false,
          expiresAt: null,
          expiredNotice: false,
        });
      });

    return () => {
      active = false;
      setUnauthorizedHandler(null);
    };
  }, [handleForceLogout]);

  // Automatically return to login right when the 30-minute server session expires.
  useEffect(() => {
    if (!authState.authenticated || !authState.expiresAt) return undefined;
    const msRemaining = new Date(authState.expiresAt).getTime() - Date.now();
    if (msRemaining <= 0) {
      handleForceLogout(true);
      return undefined;
    }
    const timer = window.setTimeout(() => handleForceLogout(true), msRemaining);
    return () => window.clearTimeout(timer);
  }, [authState.authenticated, authState.expiresAt, handleForceLogout]);

  const handleAuthenticated = useCallback((session) => {
    setAuthState({
      checking: false,
      authenticated: true,
      expiresAt: session?.expires_at || null,
      expiredNotice: false,
    });
  }, []);

  const handleLogout = useCallback(async () => {
    await authApi.logout();
    handleForceLogout(false);
  }, [handleForceLogout]);

  return (
    <Theme theme={neutralTheme}>
      <ToastViewport position="topEnd" maxVisible={3}>
        {authState.checking ? (
          <div className="login-shell" aria-busy="true">
            <p className="login-note">Checking session…</p>
          </div>
        ) : !authState.authenticated ? (
          <AdminLoginPage
            onAuthenticated={handleAuthenticated}
            expiredNotice={authState.expiredNotice}
          />
        ) : (
          <Provider store={store}>
            <LogInteractionPage onLogout={handleLogout} />
          </Provider>
        )}
      </ToastViewport>
    </Theme>
  );
}

export default App;
