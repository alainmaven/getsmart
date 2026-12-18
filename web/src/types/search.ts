export type Finding = {
  id: string;
  title: string;
  summary: string;
  url?: string;
}

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  findings?: Finding[];
}

export type Conversation = {
  id: string;
  title: string;
  messages: Message[];
}