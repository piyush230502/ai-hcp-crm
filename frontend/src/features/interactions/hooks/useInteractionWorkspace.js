import { useCallback } from "react";
import { useDispatch, useSelector } from "react-redux";
import { useToast } from "@astryxdesign/core/Toast";
import {
  clearCurrentForm,
  closePreview,
  dismissFeedback,
  fetchInteractions,
  openInteractionPreview,
  saveOrUpdateInteraction,
  selectInteraction,
  sendAgentMessage,
  setModelVariant,
  startNewDraft,
} from "../state/interactionSlice";
import { hasRequiredFields } from "../utils/formFields";

export function useInteractionWorkspace() {
  const dispatch = useDispatch();
  const showToast = useToast();
  const state = useSelector((root) => root.interactions);

  const loadInteractions = useCallback(async () => {
    try {
      await dispatch(fetchInteractions()).unwrap();
    } catch {
      // Sidebar renders its own inline retry error state without noisy startup toasts.
    }
  }, [dispatch]);

  const handleSelectInteraction = async (interactionId) => {
    try {
      await dispatch(selectInteraction(interactionId)).unwrap();
    } catch (errorMessage) {
      showToast({
        body: errorMessage || "Failed to load interaction record.",
        type: "error",
        isAutoHide: false,
        uniqueID: "interaction-load",
      });
    }
  };

  const sendMessage = async (text) => {
    try {
      const result = await dispatch(sendAgentMessage(text)).unwrap();
      if (result?.saved_interaction) {
        const verb = result.action === "edit_interaction" ? "updated" : "saved";
        showToast({
          body: `Interaction #${result.saved_interaction.id} ${verb} successfully.`,
          type: "info",
          isAutoHide: true,
          autoHideDuration: 4500,
          uniqueID: "interaction-save",
        });
      } else if (result?.cleared) {
        showToast({
          body: "Form cleared. Saved records were not deleted.",
          type: "info",
          isAutoHide: true,
          autoHideDuration: 4000,
          uniqueID: "interaction-clear",
        });
      }
    } catch (errorMessage) {
      showToast({
        body: errorMessage || "Could not reach the AI assistant.",
        type: "error",
        isAutoHide: false,
        uniqueID: "interaction-agent-error",
      });
    }
  };

  const saveInteraction = async () => {
    try {
      const { mode, record } = await dispatch(saveOrUpdateInteraction()).unwrap();
      const verb = mode === "edit" ? "updated" : "saved";
      showToast({
        body: `Interaction #${record.id} ${verb} successfully.`,
        type: "info",
        isAutoHide: true,
        autoHideDuration: 4500,
        uniqueID: "interaction-save",
      });
    } catch (errorMessage) {
      showToast({
        body:
          errorMessage ||
          "Failed to save interaction. No record was saved.",
        type: "error",
        isAutoHide: false,
        uniqueID: "interaction-save",
      });
    }
  };

  const clearForm = async () => {
    try {
      const res = await dispatch(clearCurrentForm()).unwrap();
      showToast({
        body: res?.message || "Form cleared. Saved records were not deleted.",
        type: "info",
        isAutoHide: true,
        autoHideDuration: 4000,
        uniqueID: "interaction-clear",
      });
    } catch (errorMessage) {
      showToast({
        body: errorMessage || "Failed to clear form state.",
        type: "error",
        isAutoHide: false,
        uniqueID: "interaction-clear",
      });
    }
  };

  const openPreview = async () => {
    try {
      await dispatch(openInteractionPreview()).unwrap();
    } catch (errorMessage) {
      showToast({
        body: errorMessage || "Failed to load interaction preview.",
        type: "error",
        isAutoHide: false,
        uniqueID: "interaction-preview",
      });
    }
  };

  return {
    ...state,
    canSave: hasRequiredFields(state.formState) && state.status === "idle",
    isBusy: state.status !== "idle",
    loadInteractions,
    selectInteraction: handleSelectInteraction,
    startNewDraft: () => dispatch(startNewDraft()),
    sendMessage,
    saveInteraction,
    clearForm,
    openPreview,
    closePreview: () => dispatch(closePreview()),
    changeModelVariant: (variant) => dispatch(setModelVariant(variant)),
    dismissFeedback: () => dispatch(dismissFeedback()),
  };
}
