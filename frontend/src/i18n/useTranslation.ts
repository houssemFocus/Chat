import { useContext } from 'react';
import { ChatContext } from '../contexts/ChatContext';
import { translations, Language, Translations } from './translations';

/**
 * Hook to get translated strings based on the current language setting
 * Falls back to French if ChatContext is not available (e.g., in SharedConversation)
 * @returns Object with translation function and current language
 */
export const useTranslation = () => {
  // Use useContext directly to avoid throwing when context is not available
  const context = useContext(ChatContext);
  const language: Language = context?.settings?.language || 'fr';

  const t: Translations = translations[language];

  return {
    t,
    language,
  };
};

export { translations, type Language, type Translations };

