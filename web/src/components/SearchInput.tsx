"use client";

import { useState, type FormEvent } from "react";

type SearchInputProps = {
  onSearch: (query: string) => Promise<void>;
};

const SearchInput = ({ onSearch }: SearchInputProps) => {
  const [query, setQuery] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    const trimmedQuery = query.trim();

    if (!trimmedQuery || isSubmitting) return;

    setIsSubmitting(true);
    setError("");

    try {
      await onSearch(trimmedQuery);
      setQuery("");
    } catch {
      setError("Search failed. Please try again")
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="flex w-full max-w-2xl flex-col gap-4 rounded-2xl bg-zinc-800 p-4"
    >
      <textarea
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="What do you want to explore?"
        rows={2}
        className="w-full resize-none bg-transparent text-white outline-none placeholder:text-zinc-400"
      />

      <div className="flex justify-end">
        <button
          type="submit"
          disabled={!query.trim() || isSubmitting}
          className="rounded-full bg-white px-5 py-2 text-sm font-medium text-black hover:bg-zinc-200 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {isSubmitting ? "Searching..." : "Search"}
        </button>
      </div>

      {error && (
        <p role="alert" className="mt-2 text-sm text-red-400">
          {error}
        </p>
      )}
    </form>
  );
};

export default SearchInput;