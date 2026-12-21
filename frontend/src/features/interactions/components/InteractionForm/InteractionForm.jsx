import React from "react";
import { Badge } from "@astryxdesign/core/Badge";
import { Heading } from "@astryxdesign/core/Heading";
import { Text } from "@astryxdesign/core/Text";
import { FORM_FIELDS } from "../../utils/formFields";
import { InteractionField } from "../InteractionField/InteractionField";
import { FormActions } from "../FormActions/FormActions";

export function InteractionForm({
  formState,
  activeInteractionId,
  canSave,
  isBusy,
  status,
  onPreview,
  onClear,
  onSave,
}) {
  return (
    <section className="panel-card" aria-label="HCP Interaction Form">
      <div className="panel-header">
        <div>
          <Heading level={2} weight="semibold">
            Log Interaction
          </Heading>
          <p className="panel-subtitle">
            AI-locked fields — populated via the assistant on the right.
          </p>
        </div>
        {activeInteractionId !== null ? (
          <Badge variant="success" label={`Saved #${activeInteractionId}`} />
        ) : (
          <Badge variant="neutral" label="Draft · Unsaved" />
        )}
      </div>

      <div className="form-body">
        <div className="fields-grid">
          {FORM_FIELDS.map((field) => (
            <InteractionField
              key={field.name}
              field={field}
              value={formState[field.name]}
            />
          ))}
        </div>
        <div className="form-footnote">
          <Text type="supporting" color="secondary">
            * Required to save (HCP Name, Interaction Type, Date). Unstated
            fields remain blank.
          </Text>
        </div>
      </div>

      <FormActions
        activeInteractionId={activeInteractionId}
        canSave={canSave}
        isBusy={isBusy}
        status={status}
        onPreview={onPreview}
        onClear={onClear}
        onSave={onSave}
      />
    </section>
  );
}
