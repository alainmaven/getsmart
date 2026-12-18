import type { Conversation } from "@/types/search";

type SearchResultsProps = {
  conversation: Conversation;
};

const SearchResults = ({ conversation }: SearchResultsProps) => {

  return (
    <section className="space-y-6">
      <h1 className="text-2xl font-semibold">
        {conversation.title}
      </h1>

      {conversation.messages.map((message) => (
        <div key={message.id} className="space-y-4">
          <p className="text-xs uppercase tracking-wide text-zinc-500">
            {message.role}
          </p>
          <p>
            {message.content}
          </p>

          {message.findings?.map((finding) => (
            <article
              key={finding.id}
              className="rounded-xl border border-zinc-800 p-4"
            >
              <h2>{finding.title}</h2>
              <p className="mt-2 text-sm text-zinc-400">
                {finding.summary}
              </p>

              {finding.url && (
                <a
                  href={finding.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 inline-block text-sm text-blue-400"
                >
                  View source
                </a>
              )}
            </article>
          ))}
        </div>
      ))}
    </section>
  );
};

export default SearchResults;