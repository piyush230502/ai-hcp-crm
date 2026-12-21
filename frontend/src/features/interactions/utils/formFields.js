export const INITIAL_FORM_STATE = {
  hcp_name: null,
  interaction_type: null,
  interaction_date: null,
  interaction_time: null,
  attendees: null,
  topics_discussed: null,
  materials_shared: null,
  samples_distributed: null,
  hcp_sentiment: null,
  outcomes: null,
  follow_up_actions: null,
  ai_summary: null,
};

export const FORM_FIELDS = [
  {
    name: "hcp_name",
    label: "HCP Name",
    required: true,
    control: "text",
    placeholder: "Populated by AI assistant (e.g., Dr. Amit Sharma)",
  },
  {
    name: "interaction_type",
    label: "Interaction Type",
    required: true,
    control: "text",
    placeholder: "e.g., Meeting, Call, Email, Virtual Meeting",
  },
  {
    name: "interaction_date",
    label: "Date",
    required: true,
    control: "text",
    placeholder: "YYYY-MM-DD",
  },
  {
    name: "interaction_time",
    label: "Time",
    required: false,
    control: "text",
    placeholder: "HH:MM (left blank unless stated)",
  },
  {
    name: "attendees",
    label: "Attendees",
    required: false,
    control: "list",
    placeholder: "Names of people present",
  },
  {
    name: "topics_discussed",
    label: "Topics Discussed",
    required: false,
    control: "textarea",
    placeholder: "Products, clinical questions, or topics covered",
  },
  {
    name: "materials_shared",
    label: "Materials Shared",
    required: false,
    control: "list",
    placeholder: "Brochures, decks, or clinical papers shared",
  },
  {
    name: "samples_distributed",
    label: "Samples Distributed",
    required: false,
    control: "samples",
    placeholder: "Sample names and quantities (when mentioned)",
  },
  {
    name: "hcp_sentiment",
    label: "HCP Sentiment",
    required: false,
    control: "sentiment",
    placeholder: "Positive / Neutral / Negative",
  },
  {
    name: "outcomes",
    label: "Outcomes",
    required: false,
    control: "textarea",
    placeholder: "Key decisions, feedback, or next-step commitments",
  },
  {
    name: "follow_up_actions",
    label: "Follow-up Actions",
    required: false,
    control: "textarea",
    placeholder: "Scheduled follow-ups or reminders",
  },
  {
    name: "ai_summary",
    label: "AI Summary",
    required: false,
    control: "textarea",
    placeholder: "Auto-generated concise summary from the conversation",
  },
];

export function formatFieldValue(field, value) {
  if (value === null || value === undefined || value === "") return "";
  if (field.control === "list" && Array.isArray(value)) {
    return value.join(", ");
  }
  if (field.control === "samples" && Array.isArray(value)) {
    return value
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          return item.quantity ? `${item.name} (x${item.quantity})` : item.name;
        }
        return String(item);
      })
      .join(", ");
  }
  return String(value);
}

export function createEmptyFormState() {
  return { ...INITIAL_FORM_STATE };
}

export function hasRequiredFields(formState) {
  return Boolean(
    formState?.hcp_name &&
      formState?.interaction_type &&
      formState?.interaction_date
  );
}

export function extractFormFieldsFromRecord(record) {
  const next = createEmptyFormState();
  if (!record) return next;
  for (const key of Object.keys(INITIAL_FORM_STATE)) {
    if (key in record) next[key] = record[key];
  }
  return next;
}
