import React, { useState } from "react";
import {
  ChatComposer,
  ChatMessageList,
  ChatSendButton,
} from "@astryxdesign/core/Chat";
import { Heading } from "@astryxdesign/core/Heading";
import {
  SegmentedControl,
  SegmentedControlItem,
} from "@astryxdesign/core/SegmentedControl";
import { Text } from "@astryxdesign/core/Text";
import { ChatMessage } from "../ChatMessage/ChatMessage";

const QUICK_PROMPTS = [
  "Today I met Dr. Amit about XYZ product. Positive feedback, shared Product Brochure.",
  "Clear form",
  "Preview form",
];

export function AIAssistant({
  messages,
  modelVariant,
  isSending,
  onSendMessage,
  onChangeModelVariant,
}) {
  const [draft, setDraft] = useState("");

  const handleSubmit = (value) => {
    const trimmed = (value ?? draft).trim();
    if (!trimmed || isSending) return;
    setDraft("");
    onSendMessage(trimmed);
  };

  return (
    <aside className="panel-card" aria-label="AI Interaction Assistant">
      <div className="panel-header">
        <div>
          <Heading level={2} weight="semibold">
            AI Assistant
          </Heading>
          <p className="panel-subtitle">
            Log, edit, clear, or preview via chat.
          </p>
        </div>

        <SegmentedControl
          value={modelVariant}
          onChange={onChangeModelVariant}
          label="OpenAI model variant"
          size="sm"
        >
          <SegmentedControlItem value="primary" label="GPT-6" />
          <SegmentedControlItem value="optional" label="GPT-5.6" />
        </SegmentedControl>
      </div>

      <div className="assistant-body">
        <div className="assistant-messages">
          <ChatMessageList align="top" isStreaming={isSending} gap={2}>
            {messages.map((message) => (
              <ChatMessage key={message.id} message={message} />
            ))}
          </ChatMessageList>
          {isSending && (
            <div style={{ marginTop: 8 }}>
              <Text type="supporting" color="secondary">
                Updating form…
              </Text>
            </div>
          )}
        </div>

        <div className="assistant-prompts">
          {QUICK_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="prompt-chip"
              disabled={isSending}
              onClick={() => handleSubmit(prompt)}
            >
              {prompt}
            </button>
          ))}
        </div>

        <div className="assistant-composer">
          <ChatComposer
            value={draft}
            onChange={setDraft}
            onSubmit={handleSubmit}
            isDisabled={isSending}
            elevation="none"
            placeholder="Describe your HCP interaction..."
            sendButton={
              <ChatSendButton
                isDisabled={isSending || !draft.trim()}
                onSend={() => handleSubmit(draft)}
              />
            }
          />
        </div>
      </div>
    </aside>
  );
}
