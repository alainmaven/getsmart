"use client"

import { Conversation } from "@/types/search";
import Sidebar from "./Sidebar";
import SearchInput from "./SearchInput";
import { useState } from "react";
import SearchResults from "./SearchResults";

const SearchWorkspace = () => {

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);

  const activeConversation =
    conversations.find((conversation: Conversation) => conversation.id === activeId)
    ?? null;

  const handleSearch = async (query: string) => {
    const response = await fetch("/api/search", {
      method: "POST",
      headers: {
        "Content-type": "application/json"
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error("Search request failed");
    }

    const conversation: Conversation = await response.json();

    setConversations((previous: Conversation[]) => [conversation, ...previous]);
    setActiveId(conversation.id);
  };

  return (
    <div className="flex h-screen bg-black text-white">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelect={setActiveId}
        onNewSearch={() => setActiveId(null)}
      />
      <main className="flex min-w-0 flex-1 flex-col items-center justify-center overflow-y-auto px-6 py-8">

        {activeConversation ? (
          <div className="w-full max-w-2xl space-y-8">

            <SearchResults conversation={activeConversation} />

            <SearchInput onSearch={handleSearch} />
          </div>

        ) : (
          <div className="flex w-full flex-col items-center gap-8">
            <h1 className="text-3xl font-semibold">What do you want to explore?</h1>
            <SearchInput onSearch={handleSearch} />
          </div>
        )}
      </main>
    </div>
  );
};

export default SearchWorkspace;