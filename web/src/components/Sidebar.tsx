
import type { Conversation } from "@/types/search";

type SidebarProps = {
  conversations: Conversation[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNewSearch: () => void;
}


const Sidebar = (
  {
    conversations,
    activeId,
    onSelect,
    onNewSearch,
  }: SidebarProps) => {
  return (
    <aside className="w-64 h-screen shrink-0 bg-zinc-900 p-4">
      <h1 className="mb-8 text-xl font-semibold tracking-tight text-white">
        GETSMART
      </h1>

      <button
        type="button"
        onClick={onNewSearch}
        className="mb-8 rounded-l bg-zinc-800 px-4 py-3 text-left text-sm hover:bg-zinc-700"
      >
        + New Search
      </button>
      <h2 className="mb-3 text-sm text-zinc-400">
        Recent Searches
      </h2>
      <nav>
        {conversations?.map((conversation) => (
          <button
            key={conversation.id}
            type="button"
            onClick={() => onSelect(conversation.id)}
            className={`w-full truncate rounded-lg px-3 py-2 text-left text-sm hover:bg-zinc-800 ${activeId === conversation.id ? "bg-zinc-800 text-white" : "text-zinc-400"
              }`}
          >
            {conversation.title}
          </button>
        ))}
      </nav>
    </aside>
  );
};

export default Sidebar;