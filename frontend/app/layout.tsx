import type { Metadata } from 'next';
import './globals.css';
import { LanguageProvider } from '../lib/i18n';
export const metadata: Metadata = { title: 'Ledger · Sales intelligence', description: 'From workbook to a clearer picture of your business.' };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  // Extensions such as ClickUp add body attributes before React hydrates.
  // Limit suppression to the document wrappers; child mismatches still surface.
  return <html lang="en" suppressHydrationWarning><body suppressHydrationWarning><LanguageProvider>{children}</LanguageProvider></body></html>;
}

