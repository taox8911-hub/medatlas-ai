import { create } from "zustand";
import { persist } from "zustand/middleware";

import { dictionary, type Language, type TranslationKey } from "@/i18n";

interface UiState {
  language: Language;
  setLanguage: (language: Language) => void;
  t: (key: TranslationKey) => string;
}

export const useUiStore = create<UiState>()(
  persist(
    (set, get) => ({
      language: "zh",
      setLanguage: (language) => set({ language }),
      t: (key) => dictionary[get().language][key] ?? key,
    }),
    { name: "medatlas-ui" },
  ),
);
