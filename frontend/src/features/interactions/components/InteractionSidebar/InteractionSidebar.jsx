import React, { useMemo, useState } from "react";
import { Button } from "@astryxdesign/core/Button";
import { Heading } from "@astryxdesign/core/Heading";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";

function getDisplayTitle(item) {
  if (item.title && item.title.trim()) return item.title.trim();
  return `${item.hcp_name} — ${item.interaction_type}`;
}

export function InteractionSidebar({
  items,
  activeInteractionId,
  listStatus,
  listError,
  isBusy,
  onSelect,
  onNewDraft,
  onRetry,
}) {
  const [search, setSearch] = useState("");

  const filteredItems = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return items;
    return items.filter((item) => {
      const title = getDisplayTitle(item).toLowerCase();
      const hcp = (item.hcp_name || "").toLowerCase();
      return title.includes(query) || hcp.includes(query);
    });
  }, [items, search]);

  return (
    <nav className="panel-card sidebar-card" aria-label="Interaction History">
      <div className="panel-header sidebar-header">
        <Heading level={2} weight="semibold">
          History
        </Heading>
        <Button
          label="+ New"
          variant="primary"
          size="sm"
          isDisabled={isBusy}
          onClick={onNewDraft}
          tooltip="Start a new blank interaction draft"
        />
      </div>

      <div className="sidebar-search">
        <TextInput
          type="search"
          size="sm"
          label="Search interactions"
          isLabelHidden
          value={search}
          onChange={setSearch}
          placeholder="Filter by title or HCP…"
        />
      </div>

      <div className="sidebar-list">
        {listStatus === "loading" && items.length === 0 && (
          <p className="sidebar-empty">Loading saved interactions…</p>
        )}

        {listStatus === "error" && (
          <div className="sidebar-error">
            <Text type="supporting" color="secondary">
              {listError || "Could not load history."}
            </Text>
            <Button
              label="Retry"
              variant="secondary"
              size="sm"
              onClick={onRetry}
            />
          </div>
        )}

        {listStatus !== "loading" &&
          listStatus !== "error" &&
          filteredItems.length === 0 && (
            <p className="sidebar-empty">
              {search.trim()
                ? "No matching interactions."
                : "No saved interactions yet."}
            </p>
          )}

        {filteredItems.map((item) => {
          const isActive = item.id === activeInteractionId;
          const sentimentClass = item.hcp_sentiment
            ? `sidebar-sentiment--${item.hcp_sentiment.toLowerCase()}`
            : "";

          return (
            <button
              key={item.id}
              type="button"
              className={`sidebar-item ${isActive ? "sidebar-item--active" : ""}`}
              aria-current={isActive ? "true" : undefined}
              disabled={isBusy}
              onClick={() => onSelect(item.id)}
            >
              <span className="sidebar-item-title">{getDisplayTitle(item)}</span>
              <span className="sidebar-item-meta">
                <span>{item.interaction_date}</span>
                {item.hcp_sentiment && (
                  <span className={`sidebar-sentiment ${sentimentClass}`}>
                    {item.hcp_sentiment}
                  </span>
                )}
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}
