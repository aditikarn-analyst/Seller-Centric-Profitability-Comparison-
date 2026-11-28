import axios from "axios";

// Base URL of the backend API. Set VITE_API_BASE_URL (preferred) or VITE_API_URL
// in frontend/.env or Vercel Environment Variables (e.g. https://your-api.onrender.com/api/v1).
// Falls back to a same-origin relative path for reverse-proxy deployments.
const env = import.meta.env as Record<string, string | undefined>;
const rawBaseUrl = env["VITE_API_BASE_URL"]?.trim() || env["VITE_API_URL"]?.trim() || "";
export const API_BASE_URL = rawBaseUrl ? rawBaseUrl.replace(/\/+$/, "") : "/api/v1";
export const TOKEN_KEY = "mpa_token";
export const AUTH_EXPIRED_EVENT = "mpa:auth-expired";

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45_000, // accounts for Render free-tier cold starts
});

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = window.localStorage.getItem(TOKEN_KEY);
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (
      typeof window !== "undefined" &&
      axios.isAxiosError(error) &&
      error.response?.status === 401
    ) {
      const hadToken = Boolean(window.localStorage.getItem(TOKEN_KEY));
      const url = error.config?.url ?? "";
      // Only trigger session-expiry logout when a stored token was rejected on
      // non-login/register requests.
      if (hadToken && !url.includes("/auth/login") && !url.includes("/auth/register")) {
        window.localStorage.removeItem(TOKEN_KEY);
        window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
      }
    }
    return Promise.reject(error);
  },
);

export function apiErrorMessage(err: unknown, fallback = "Something went wrong."): string {
  if (axios.isAxiosError(err)) {
    if (err.code === "ECONNABORTED") {
      return "The request timed out. If the backend was sleeping, please try again in a few seconds.";
    }
    if (!err.response) {
      return "Unable to reach the API server. Please check your connection and try again.";
    }
    const d = err.response.data as
      { detail?: unknown; message?: string; error?: string } | undefined;
    const detail = d?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length) {
      const first = detail[0] as { msg?: string; loc?: unknown[] };
      if (first?.msg) {
        return first.msg.replace(/^Value error,\s*/i, "");
      }
    }
    if (d?.message) return d.message;
    if (d?.error) return d.error;
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return fallback;
}

export interface User {
  user_id: string | number;
  email: string;
  name: string;
  is_admin?: boolean;
  created_at: string;
}

export interface ProductCategoryInfo {
  name: string;
  marketplaces: Record<
    string,
    {
      mapped_category: string;
      confidence_note: string;
    }
  >;
}

export interface CategoriesResponse {
  fee_dataset_version: string;
  data_collection_date: string;
  last_verification_date: string;
  disclaimer: string;
  categories: ProductCategoryInfo[];
}

export interface FeeBreakdownItem {
  component: string;
  value_kind: string;
  amount_min: string | null;
  amount_max: string | null;
  verification_status: string;
  source_type: string;
  source_name: string | null;
  source_url: string | null;
  last_verified: string | null;
  notes: string | null;
}

export interface ResearchResult {
  marketplace: string;
  status: "COMPLETE" | "PARTIAL" | "UNAVAILABLE";
  definitive_candidate: boolean;
  ranking_eligible: boolean;
  total_fee_min: string | null;
  total_fee_max: string | null;
  net_profit_min: string | null;
  net_profit_max: string | null;
  profit_margin_min: string | null;
  profit_margin_max: string | null;
  fee_breakdown: FeeBreakdownItem[];
  verified_components: string[];
  partial_components: string[];
  unavailable_components: string[];
  missing_components: string[];
  assumptions: string[];
  limitations: string[];
  sources: { name: string | null; url: string | null; type: string }[];
}

export interface ResearchResponse {
  research_comparison_id?: number;
  product: {
    name: string;
    category: string;
    cost_price: string;
    selling_price: string;
    weight_g: number;
    fulfillment_type?: string | null;
  };
  dataset_version: string;
  disclaimer: string;
  definitive_winner: string | null;
  definitive_candidates: string[];
  recommendation_note: string;
  excluded: { platform: string; reasons: string[] }[];
  results: ResearchResult[];
}

export interface ResearchComparisonHistoryItem {
  research_comparison_id: number;
  product_id: number | null;
  product_name: string;
  category: string;
  cost_price: string;
  selling_price: string;
  weight_g: number;
  fulfillment_type: string | null;
  dataset_version: string;
  definitive_winner: string | null;
  recommendation_note: string;
  results: ResearchResult[];
  computed_at: string;
}

export interface ResearchHistoryResponse {
  total: number;
  limit: number;
  offset: number;
  items: ResearchComparisonHistoryItem[];
}
