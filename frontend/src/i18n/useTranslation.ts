import { useChat } from '../contexts/ChatContext';
import { translations, Language, Translations } from './translations';

/**
 * Hook to get translated strings based on the current language setting
 * @returns Object with translation function and current language
 */
export const useTranslation = () => {
  const { settings } = useChat();
  const language: Language = settings.language || 'en';
  
  const t: Translations = translations[language];
  
  return {
    t,
    language,
  };
};

export { translations, type Language, type Translations };

