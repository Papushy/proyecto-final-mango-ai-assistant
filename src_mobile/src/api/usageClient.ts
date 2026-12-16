import { apiRequest, readJson } from "./http";

export type TokenCounts = {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  calls: number;
};

export type ChatUsage = TokenCounts & { chat_id: string; updated_at: string };

export type UsageList = {
  total: TokenCounts & { chat_count: number };
  chats: ChatUsage[];
};

export async function listUsage(): Promise<UsageList> {
  const response = await apiRequest("/usage");
  return readJson<UsageList>(response);
}
