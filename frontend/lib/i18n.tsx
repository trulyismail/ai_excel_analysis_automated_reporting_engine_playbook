'use client';

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import french from './fr.json';

type Language = 'en' | 'fr';
const translations: Record<string, string> = french;
const LanguageContext = createContext({
  language: 'en' as Language,
  locale: 'en-GB',
  setLanguage: (_language: Language) => {},
  t: (text: string) => text,
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useState<Language>('en');
  useEffect(() => {
    try { if (localStorage.getItem('ledger-language') === 'fr') setLanguage('fr'); } catch { /* Storage can be disabled. */ }
  }, []);
  useEffect(() => { document.documentElement.lang = language; }, [language]);
  function chooseLanguage(value: Language) {
    setLanguage(value);
    try { localStorage.setItem('ledger-language', value); } catch { /* Switching still works without storage. */ }
  }
  function t(text: string) {
    if (language === 'en') return text;
    const key = text.trim();
    return translations[key] ? text.replace(key, translations[key]) : text;
  }
  return <LanguageContext.Provider value={{ language, locale: language === 'fr' ? 'fr-FR' : 'en-GB', setLanguage: chooseLanguage, t }}>{children}</LanguageContext.Provider>;
}

export const useLanguage = () => useContext(LanguageContext);

export function LanguageSwitch() {
  const { language, setLanguage } = useLanguage();
  const nextLanguage = language === 'fr' ? 'en' : 'fr';
  return <button type="button" className="language-switch" aria-label={language === 'fr' ? 'Switch to English' : 'Passer en français'} lang={nextLanguage} onClick={() => setLanguage(nextLanguage)}>{language === 'fr' ? 'English' : 'Français'}</button>;
}
