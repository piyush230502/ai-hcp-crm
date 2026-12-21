import React, { useEffect } from "react";
import { Banner } from "@astryxdesign/core/Banner";
import { useInteractionWorkspace } from "../hooks/useInteractionWorkspace";
import { InteractionSidebar } from "../components/InteractionSidebar/InteractionSidebar";
import { InteractionForm } from "../components/InteractionForm/InteractionForm";
import { AIAssistant } from "../components/AIAssistant/AIAssistant";
import { PreviewDialog } from "../components/PreviewDialog/PreviewDialog";

export function LogInteractionPage({ onLogout }) {
  const {
    formState,
    activeInteractionId,
    modelVariant,
    lastModelUsed,
    messages,
    interactionsList,
    listStatus,
    listError,
    status,
    error,
    notice,
    preview,
    canSave,
    isBusy,
    loadInteractions,
    selectInteraction,
    startNewDraft,
    sendMessage,
    saveInteraction,
    clearForm,
    openPreview,
    closePreview,
    changeModelVariant,
    dismissFeedback,
  } = useInteractionWorkspace();

  useEffect(() => {
    loadInteractions();
  }, [loadInteractions]);

  const activeModel =
    lastModelUsed ||
    (modelVariant === "optional" ? "gpt-5.6-luna" : "gpt-6-luna");

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header-brand">
          <div className="brand-mark" aria-hidden="true">
            HC
          </div>
          <div>
            <h1 className="app-header-title">AI-First CRM · HCP Module</h1>
            <p className="app-header-subtitle">
              Field Representative Interaction Workspace
            </p>
          </div>
        </div>

        <div className="app-header-meta">
          <span className="header-chip">AI-Populated Form</span>
          <span className="header-chip">{`Model: ${activeModel}`}</span>
          {onLogout && (
            <button
              type="button"
              className="header-logout-btn"
              onClick={onLogout}
            >
              Logout
            </button>
          )}
        </div>
      </header>

      <main className="workspace-main">
        {error && (
          <Banner
            status="error"
            title="Action failed"
            description={error}
            isDismissable
            onDismiss={dismissFeedback}
            role="alert"
          />
        )}

        {!error && notice && (
          <Banner
            status="success"
            title={notice}
            isDismissable
            onDismiss={dismissFeedback}
          />
        )}

        <div className="split-grid">
          <InteractionSidebar
            items={interactionsList}
            activeInteractionId={activeInteractionId}
            listStatus={listStatus}
            listError={listError}
            isBusy={isBusy}
            onSelect={selectInteraction}
            onNewDraft={startNewDraft}
            onRetry={loadInteractions}
          />

          <InteractionForm
            formState={formState}
            activeInteractionId={activeInteractionId}
            canSave={canSave}
            isBusy={isBusy}
            status={status}
            onPreview={openPreview}
            onClear={clearForm}
            onSave={saveInteraction}
          />

          <AIAssistant
            messages={messages}
            modelVariant={modelVariant}
            isSending={status === "sending"}
            onSendMessage={sendMessage}
            onChangeModelVariant={changeModelVariant}
          />
        </div>
      </main>

      <PreviewDialog preview={preview} onClose={closePreview} />
    </div>
  );
}
