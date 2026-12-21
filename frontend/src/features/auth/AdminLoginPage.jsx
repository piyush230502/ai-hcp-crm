import React, { useState } from "react";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Heading } from "@astryxdesign/core/Heading";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { authApi } from "./authApi";

export function AdminLoginPage({ onAuthenticated, expiredNotice = false }) {
  const [crmPassword, setCrmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(
    expiredNotice ? "Your 30-minute session expired. Please sign in again." : null
  );

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!crmPassword.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const session = await authApi.login(crmPassword);
      setCrmPassword("");
      onAuthenticated(session);
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-shell">
      <form className="login-card" onSubmit={handleSubmit} aria-label="Admin Login">
        <div className="login-brand">
          <div className="brand-mark brand-mark--dark" aria-hidden="true">
            HC
          </div>
          <div>
            <Heading level={1} weight="semibold">
              AI-First CRM · Admin Access
            </Heading>
            <Text type="supporting" color="secondary">
              Enter the CRM password to access the HCP workspace.
            </Text>
          </div>
        </div>

        {error && (
          <Banner
            status="error"
            title="Access denied"
            description={error}
            role="alert"
          />
        )}

        <div className="login-field">
          <TextInput
            type="password"
            label="crm_password"
            value={crmPassword}
            onChange={setCrmPassword}
            placeholder="Enter crm_password"
            autoComplete="current-password"
            isRequired
            isDisabled={submitting}
          />
        </div>

        <Button
          type="submit"
          label={submitting ? "Verifying…" : "Sign In"}
          variant="primary"
          isDisabled={!crmPassword.trim() || submitting}
          isLoading={submitting}
        />

        <p className="login-note">
          Sessions are stateless, HttpOnly, and automatically expire after{" "}
          <strong>30 minutes</strong> even if the browser tab is closed.
        </p>
      </form>
    </div>
  );
}
