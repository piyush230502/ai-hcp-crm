import React from "react";
import { Badge } from "@astryxdesign/core/Badge";
import {
  ChatMessage as AstryxChatMessage,
  ChatMessageBubble,
} from "@astryxdesign/core/Chat";

export function ChatMessage({ message }) {
  const isUser = message.role === "user";

  return (
    <AstryxChatMessage sender={isUser ? "user" : "assistant"}>
      <ChatMessageBubble
        name={isUser ? "Field Rep" : "AI Assistant"}
        metadata={
          message.toolsUsed && message.toolsUsed.length > 0 ? (
            <div className="tool-tags">
              {message.toolsUsed.map((tool, index) => (
                <Badge
                  key={`${tool}-${index}`}
                  variant="info"
                  label={tool.replaceAll("_", " ")}
                />
              ))}
            </div>
          ) : null
        }
      >
        <span className={message.isError ? "message-error" : undefined}>
          {message.content}
        </span>
      </ChatMessageBubble>
    </AstryxChatMessage>
  );
}
