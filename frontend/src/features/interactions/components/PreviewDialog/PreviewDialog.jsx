import React from "react";
import { Badge } from "@astryxdesign/core/Badge";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import {
  Layout,
  LayoutContent,
  LayoutFooter,
} from "@astryxdesign/core/Layout";
import { Text } from "@astryxdesign/core/Text";
import { FORM_FIELDS, formatFieldValue } from "../../utils/formFields";

export function PreviewDialog({ preview, onClose }) {
  const { open, loading, data, error } = preview;
  const fields = data?.fields || {};

  return (
    <Dialog
      isOpen={open}
      onOpenChange={(isOpen) => {
        if (!isOpen) onClose();
      }}
      width={860}
      maxHeight="88dvh"
      purpose="info"
    >
      <Layout
        header={
          <DialogHeader
            title="Interaction Form Preview"
            subtitle="Read-only print layout — previewing never saves or modifies records."
            onOpenChange={(isOpen) => {
              if (!isOpen) onClose();
            }}
            hasDivider
          />
        }
        content={
          <LayoutContent>
            {loading && (
              <Text type="body" color="secondary">
                Preparing print-ready preview…
              </Text>
            )}

            {error && (
              <Banner
                status="error"
                title="Could not load preview"
                description={error}
              />
            )}

            {!loading && !error && data && (
              <article className="paper-preview" aria-label="Printable Interaction Record">
                <header className="paper-header">
                  <div>
                    <div className="paper-eyebrow">
                      AI-First CRM · HCP Module
                    </div>
                    <h1 className="paper-title">{data.document_title}</h1>
                  </div>
                  <div className="paper-meta">
                    <div style={{ marginBottom: 6 }}>
                      <Badge
                        variant={data.is_saved ? "success" : "neutral"}
                        label={
                          data.is_saved
                            ? `Saved Record #${data.id}`
                            : "Unsaved Draft"
                        }
                      />
                    </div>
                    <div>
                      Generated:{" "}
                      {new Date(data.generated_at).toLocaleString()}
                    </div>
                  </div>
                </header>

                <div className="paper-grid">
                  {FORM_FIELDS.map((field) => {
                    const value = formatFieldValue(field, fields[field.name]);
                    const isFull =
                      field.control === "textarea" ||
                      field.control === "list" ||
                      field.control === "samples";
                    return (
                      <div
                        key={field.name}
                        className={isFull ? "paper-field-full" : undefined}
                      >
                        <div className="paper-label">
                          {field.label}
                          {field.required ? " *" : ""}
                        </div>
                        <div
                          className={`paper-value ${
                            value ? "" : "paper-value--empty"
                          }`}
                        >
                          {value || "Not provided"}
                        </div>
                      </div>
                    );
                  })}
                </div>

                <footer className="paper-footer">
                  <span>
                    Populated via LangGraph AI Assistant (no fabricated fields)
                  </span>
                  <span>
                    {data.is_saved
                      ? `Record ID: ${data.id}`
                      : "Preview only — not saved"}
                  </span>
                </footer>
              </article>
            )}
          </LayoutContent>
        }
        footer={
          <LayoutFooter hasDivider>
            <div className="form-actions-group" style={{ marginLeft: "auto" }}>
              <Button
                label="Close"
                variant="ghost"
                onClick={onClose}
              />
              <Button
                label="Print"
                variant="primary"
                isDisabled={loading || !data}
                onClick={() => window.print()}
              />
            </div>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}
