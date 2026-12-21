import React, { useState } from "react";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Text } from "@astryxdesign/core/Text";
import { formatFieldValue } from "../../utils/formFields";

const LOCKED_TOOLTIP =
  "AI-populated only. Use the AI Assistant on the right to add or update this field.";

const SENTIMENT_OPTIONS = ["Positive", "Neutral", "Negative"];

// Top 2 rows hold 3 compact fields each (span 2 of 6); remaining fields pair 2 per row (span 3 of 6).
const TRIPLE_ROW_FIELDS = new Set([
  "hcp_name",
  "interaction_type",
  "interaction_date",
  "interaction_time",
  "attendees",
  "hcp_sentiment",
]);

export function InteractionField({ field, value }) {
  const [showAttemptHint, setShowAttemptHint] = useState(false);
  const formatted = formatFieldValue(field, value);
  const spanClass = TRIPLE_ROW_FIELDS.has(field.name)
    ? "field-span-2"
    : "field-span-3";

  const handleLockedAttempt = () => {
    setShowAttemptHint(true);
  };

  return (
    <div
      className={`locked-field ${spanClass}`}
      data-field-name={field.name}
      onClick={handleLockedAttempt}
      onKeyDown={handleLockedAttempt}
      onMouseLeave={() => setShowAttemptHint(false)}
    >
      <div className="locked-field-header">
        <div className="locked-field-meta">
          <Text type="label" weight="semibold">
            {field.label}
            {field.required ? " *" : ""}
          </Text>
        </div>
        <span className="lock-pill" title={LOCKED_TOOLTIP}>
          AI-only
        </span>
      </div>

      {field.control === "sentiment" ? (
        <div
          className="sentiment-row"
          role="group"
          aria-label={`${field.label} (AI-populated only)`}
          aria-disabled="true"
          tabIndex={0}
          title={LOCKED_TOOLTIP}
        >
          {SENTIMENT_OPTIONS.map((option) => {
            const isSelected = value === option;
            const modifier = isSelected
              ? `sentiment-pill--${option.toLowerCase()}`
              : "";
            return (
              <span
                key={option}
                className={`sentiment-pill ${modifier}`}
                aria-current={isSelected ? "true" : undefined}
              >
                {option}
              </span>
            );
          })}
        </div>
      ) : field.control === "textarea" ? (
        <TextArea
          label={field.label}
          isLabelHidden
          value={formatted}
          placeholder={field.placeholder}
          rows={2}
          isDisabled
          disabledMessage={LOCKED_TOOLTIP}
          isRequired={field.required}
        />
      ) : (
        <TextInput
          label={field.label}
          isLabelHidden
          value={formatted}
          placeholder={field.placeholder}
          isDisabled
          disabledMessage={LOCKED_TOOLTIP}
          isRequired={field.required}
        />
      )}

      {showAttemptHint && (
        <span className="locked-hint" role="status">
          {LOCKED_TOOLTIP}
        </span>
      )}
    </div>
  );
}
