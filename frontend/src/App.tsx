import { useState, useEffect, useRef } from 'react';
import { AnimatePresence } from 'framer-motion';
import { LandingPage } from '@/components/landing-page';
import { Workspace } from '@/components/workspace';
import { API_URL } from '@/services/api';

export default function App() {
  const [hasStarted, setHasStarted] = useState(false);

  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleClearChat = () => {
    setMessages([]);
  };

  const startChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    setMessages([]);
    setIsLoading(true);

    try {
      const res = await fetch(`${API_URL}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ query }),
      });

      if (!res.ok) throw new Error('Failed to start chat');

      const reader = res.body?.getReader();
      const decoder = new TextDecoder('utf-8');

      if (reader) {
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          const chunk = decoder.decode(value, { stream: true });

          const lines = chunk.split('\n');
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const dataStr = line.replace('data: ', '');
              try {
                const data = JSON.parse(dataStr);
                if (data.text) {
                  setMessages((prev) => [...prev, data.text]);
                }
              } catch {
                // Ignore parse errors on partial chunks
              }
            }
          }
        }
      }
    } catch (e) {
      console.error(e);
      setMessages((prev) => [...prev, 'Error connecting to server.']);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <AnimatePresence mode="wait">
      {!hasStarted ? (
        <LandingPage key="landing" onStart={() => setHasStarted(true)} />
      ) : (
        <Workspace
          key="workspace"
          query={query}
          messages={messages}
          isLoading={isLoading}
          messagesEndRef={messagesEndRef}
          onQueryChange={setQuery}
          onSubmit={startChat}
          onClear={handleClearChat}
          onBackHome={() => setHasStarted(false)}
        />
      )}
    </AnimatePresence>
  );
}
