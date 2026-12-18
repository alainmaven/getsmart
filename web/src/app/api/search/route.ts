import { NextResponse } from "next/server";
import type { Conversation } from "@/types/search";

export const POST = async (request: Request) => {
  const body = await request.json();
  const query = body.query;

  if (typeof query !== "string" || !query.trim()) {
    return NextResponse.json(
      { error: "A valid search query is required" },
      { status: 400 }
    );
  }

  const cleanQuery = query.trim();

  //Temp
  const conversation: Conversation = {
    id: crypto.randomUUID(),
    title: cleanQuery.slice(0, 60),
    messages: [
      {
        id: crypto.randomUUID(),
        role: "assistant",
        content: "Domo search completed. Example findings",
        findings: [
          {
            id: crypto.randomUUID(),
            title: "Example finding 1",
            summary: `Placeholder result for: ${cleanQuery}`,
          },
          {
            id: crypto.randomUUID(),
            title: "Example finding 2",
            summary: "A second placeholder result for UI dev.",
          },
        ],
      },
    ],
  };

  return NextResponse.json(conversation)
};