if (window.APP_CONFIG_BLOCKED) {
  throw new Error("Supabase client initialization blocked by environment configuration.");
}

export const client = window.supabase.createClient(window.APP_CONFIG.supabaseUrl, window.APP_CONFIG.supabaseAnonKey, {
  ...(typeof window.createEgressDebugFetch === "function"
    ? { global: { fetch: window.createEgressDebugFetch() } }
    : {}),
  auth: { autoRefreshToken: true, persistSession: true, detectSessionInUrl: true }
});
