import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { interactionApi } from "../services/interactionApi";
import {
  createEmptyFormState,
  extractFormFieldsFromRecord,
} from "../utils/formFields";

const WELCOME_MESSAGE = {
  id: "welcome",
  role: "assistant",
  content:
    "Describe your HCP interaction in natural language (English, Hindi, or mixed). I will extract only the facts you share and populate the locked form on the left. You can also ask me to log, edit, clear, or preview it.",
  toolsUsed: [],
};

function upsertInteractionInList(list, record) {
  if (!record || record.id == null) return list;
  const idx = list.findIndex((item) => item.id === record.id);
  if (idx === -1) {
    return [record, ...list];
  }
  const next = [...list];
  next[idx] = record;
  return next;
}

const initialState = {
  formState: createEmptyFormState(),
  draftTitle: null,
  activeInteractionId: null,
  lastSavedAt: null,
  modelVariant: "primary",
  lastModelUsed: null,
  messages: [WELCOME_MESSAGE],
  interactionsList: [],
  listStatus: "idle", // idle | loading | error
  listError: null,
  status: "idle", // idle | sending | saving | clearing | loadingRecord
  error: null,
  notice: null,
  preview: {
    open: false,
    loading: false,
    data: null,
    error: null,
  },
};

export const fetchInteractions = createAsyncThunk(
  "interactions/fetchInteractions",
  async (_, { rejectWithValue }) => {
    try {
      return await interactionApi.listInteractions({ limit: 50 });
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

export const selectInteraction = createAsyncThunk(
  "interactions/selectInteraction",
  async (interactionId, { rejectWithValue }) => {
    try {
      return await interactionApi.getInteraction(interactionId);
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

export const sendAgentMessage = createAsyncThunk(
  "interactions/sendAgentMessage",
  async (messageText, { getState, rejectWithValue }) => {
    const { interactions } = getState();
    const history = interactions.messages
      .filter((m) => m.id !== "welcome")
      .map(({ role, content }) => ({ role, content }));

    try {
      return await interactionApi.chatWithAgent({
        message: messageText,
        current_form_state: interactions.formState,
        active_interaction_id: interactions.activeInteractionId,
        history,
        model_variant: interactions.modelVariant,
      });
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

export const saveOrUpdateInteraction = createAsyncThunk(
  "interactions/saveOrUpdateInteraction",
  async (_, { getState, rejectWithValue }) => {
    const { formState, draftTitle, activeInteractionId } =
      getState().interactions;
    const payload = draftTitle ? { ...formState, title: draftTitle } : formState;
    try {
      if (activeInteractionId !== null) {
        return {
          mode: "edit",
          record: await interactionApi.updateInteraction(
            activeInteractionId,
            payload
          ),
        };
      }
      return {
        mode: "create",
        record: await interactionApi.createInteraction(payload),
      };
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

export const clearCurrentForm = createAsyncThunk(
  "interactions/clearCurrentForm",
  async (_, { rejectWithValue }) => {
    try {
      return await interactionApi.clearFormState();
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

export const openInteractionPreview = createAsyncThunk(
  "interactions/openInteractionPreview",
  async (_, { getState, rejectWithValue }) => {
    const { formState, activeInteractionId } = getState().interactions;
    try {
      if (activeInteractionId !== null) {
        return await interactionApi.previewSaved(activeInteractionId);
      }
      return await interactionApi.previewUnsaved(formState);
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

const interactionSlice = createSlice({
  name: "interactions",
  initialState,
  reducers: {
    setModelVariant(state, action) {
      state.modelVariant = action.payload;
    },
    startNewDraft(state) {
      state.formState = createEmptyFormState();
      state.draftTitle = null;
      state.activeInteractionId = null;
      state.lastSavedAt = null;
      state.messages = [WELCOME_MESSAGE];
      state.error = null;
      state.notice = null;
    },
    closePreview(state) {
      state.preview.open = false;
      state.preview.error = null;
    },
    dismissFeedback(state) {
      state.error = null;
      state.notice = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchInteractions.pending, (state) => {
        state.listStatus = "loading";
        state.listError = null;
      })
      .addCase(fetchInteractions.fulfilled, (state, action) => {
        state.listStatus = "idle";
        state.interactionsList = Array.isArray(action.payload)
          ? action.payload
          : [];
      })
      .addCase(fetchInteractions.rejected, (state, action) => {
        state.listStatus = "error";
        state.listError = action.payload || "Failed to load saved interactions.";
      })
      .addCase(selectInteraction.pending, (state) => {
        state.status = "loadingRecord";
        state.error = null;
        state.notice = null;
      })
      .addCase(selectInteraction.fulfilled, (state, action) => {
        const record = action.payload;
        state.status = "idle";
        state.formState = extractFormFieldsFromRecord(record);
        state.draftTitle = record.title || null;
        state.activeInteractionId = record.id;
        state.lastSavedAt = record.updated_at;
        state.interactionsList = upsertInteractionInList(
          state.interactionsList,
          record
        );
        state.messages = [
          {
            id: `loaded-${record.id}`,
            role: "assistant",
            content: `Loaded saved interaction #${record.id} (${
              record.title || record.hcp_name
            }). Ask me to update any field or preview it.`,
            toolsUsed: [],
          },
        ];
      })
      .addCase(selectInteraction.rejected, (state, action) => {
        state.status = "idle";
        state.error = action.payload || "Failed to load interaction record.";
      })
      .addCase(sendAgentMessage.pending, (state, action) => {
        state.status = "sending";
        state.error = null;
        state.notice = null;
        state.messages.push({
          id: `user-${Date.now()}`,
          role: "user",
          content: action.meta.arg,
          toolsUsed: [],
        });
      })
      .addCase(sendAgentMessage.fulfilled, (state, action) => {
        const res = action.payload;
        state.status = "idle";
        state.lastModelUsed = res.model_used;
        state.messages.push({
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: res.reply,
          toolsUsed: res.tools_used || [],
        });

        if (res.cleared) {
          state.formState = createEmptyFormState();
          state.draftTitle = null;
          state.activeInteractionId = null;
          state.lastSavedAt = null;
          state.notice =
            "Form cleared. Previously saved records were not deleted.";
        } else {
          state.formState = extractFormFieldsFromRecord(res.form_state);
          if (res.extracted_fields?.title) {
            state.draftTitle = res.extracted_fields.title;
          }
          if (res.saved_interaction) {
            state.activeInteractionId = res.saved_interaction.id;
            state.draftTitle = res.saved_interaction.title || state.draftTitle;
            state.lastSavedAt = res.saved_interaction.updated_at;
            state.interactionsList = upsertInteractionInList(
              state.interactionsList,
              res.saved_interaction
            );
            state.notice =
              res.action === "edit_interaction"
                ? `Updated interaction #${res.saved_interaction.id}.`
                : `Logged interaction #${res.saved_interaction.id}.`;
          }
        }

        if (res.preview_data) {
          state.preview = {
            open: true,
            loading: false,
            data: res.preview_data,
            error: null,
          };
        }
      })
      .addCase(sendAgentMessage.rejected, (state, action) => {
        state.status = "idle";
        state.error = action.payload || "Could not reach the AI assistant.";
        state.messages.push({
          id: `error-${Date.now()}`,
          role: "assistant",
          content: `Error: ${state.error}`,
          toolsUsed: [],
          isError: true,
        });
      })
      .addCase(saveOrUpdateInteraction.pending, (state) => {
        state.status = "saving";
        state.error = null;
        state.notice = null;
      })
      .addCase(saveOrUpdateInteraction.fulfilled, (state, action) => {
        const { mode, record } = action.payload;
        state.status = "idle";
        state.formState = extractFormFieldsFromRecord(record);
        state.draftTitle = record.title || state.draftTitle;
        state.activeInteractionId = record.id;
        state.lastSavedAt = record.updated_at;
        state.interactionsList = upsertInteractionInList(
          state.interactionsList,
          record
        );
        state.notice =
          mode === "edit"
            ? `Updated interaction #${record.id}.`
            : `Logged interaction #${record.id}.`;
      })
      .addCase(saveOrUpdateInteraction.rejected, (state, action) => {
        state.status = "idle";
        state.error = action.payload || "Failed to save interaction.";
      })
      .addCase(clearCurrentForm.pending, (state) => {
        state.status = "clearing";
        state.error = null;
      })
      .addCase(clearCurrentForm.fulfilled, (state, action) => {
        state.status = "idle";
        state.formState = extractFormFieldsFromRecord(action.payload.form_state);
        state.draftTitle = null;
        state.activeInteractionId = null;
        state.lastSavedAt = null;
        state.notice = action.payload.message;
      })
      .addCase(clearCurrentForm.rejected, (state, action) => {
        state.status = "idle";
        state.error = action.payload || "Failed to clear form state.";
      })
      .addCase(openInteractionPreview.pending, (state) => {
        state.preview = {
          open: true,
          loading: true,
          data: null,
          error: null,
        };
      })
      .addCase(openInteractionPreview.fulfilled, (state, action) => {
        state.preview = {
          open: true,
          loading: false,
          data: action.payload,
          error: null,
        };
      })
      .addCase(openInteractionPreview.rejected, (state, action) => {
        state.preview = {
          open: true,
          loading: false,
          data: null,
          error: action.payload || "Failed to load preview.",
        };
      });
  },
});

export const {
  setModelVariant,
  startNewDraft,
  closePreview,
  dismissFeedback,
} = interactionSlice.actions;
export default interactionSlice.reducer;
