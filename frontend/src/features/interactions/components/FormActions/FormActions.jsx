import React from "react";
import { Button } from "@astryxdesign/core/Button";

export function FormActions({
  activeInteractionId,
  canSave,
  isBusy,
  status,
  onPreview,
  onClear,
  onSave,
}) {
  return (
    <div className="form-actions">
      <div className="form-actions-group">
        <Button
          label="Preview"
          variant="secondary"
          onClick={onPreview}
          isDisabled={isBusy}
          tooltip="Open a print-ready preview without saving"
        />
        <Button
          label="Clear Form"
          variant="ghost"
          onClick={onClear}
          isDisabled={isBusy}
          isLoading={status === "clearing"}
          tooltip="Clear current form fields without deleting saved records"
        />
      </div>

      <Button
        label={
          activeInteractionId !== null
            ? "Update Interaction"
            : "Log Interaction"
        }
        variant="primary"
        onClick={onSave}
        isDisabled={!canSave}
        isLoading={status === "saving"}
        tooltip={
          canSave
            ? "Persist this interaction to the backend"
            : "Populate HCP Name, Interaction Type, and Date via the AI Assistant first"
        }
      />
    </div>
  );
}
