import { createClient, type Session, type SupabaseClient } from "@supabase/supabase-js";

const SUPABASE_URL = import.meta.env.VITE_SUPABASE_URL || "";
const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY || "";

export const supabase: SupabaseClient | null =
  SUPABASE_URL && SUPABASE_ANON_KEY ? createClient(SUPABASE_URL, SUPABASE_ANON_KEY) : null;

let pendingSession: Promise<Session | null> | null = null;

async function resolveSession(client: SupabaseClient): Promise<Session | null> {
  const { data: existing, error: sessionErr } = await client.auth.getSession();
  if (sessionErr) throw sessionErr;
  if (existing.session) return existing.session;

  const { data: signedIn, error: signInErr } = await client.auth.signInAnonymously();
  if (signInErr) throw signInErr;
  return signedIn.session;
}

export async function ensureAnonSession(
  client: SupabaseClient | null = supabase
): Promise<Session | null> {
  if (!client) return null;
  if (client !== supabase) {
    return resolveSession(client);
  }
  if (!pendingSession) {
    pendingSession = resolveSession(client).finally(() => {
      pendingSession = null;
    });
  }
  return pendingSession;
}
