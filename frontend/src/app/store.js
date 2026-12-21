import { configureStore } from "@reduxjs/toolkit";
import interactionsReducer from "../features/interactions/state/interactionSlice";

export function createAppStore(preloadedState) {
  return configureStore({
    reducer: {
      interactions: interactionsReducer,
    },
    preloadedState,
  });
}

export const store = createAppStore();
