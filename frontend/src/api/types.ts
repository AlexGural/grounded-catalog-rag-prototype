export interface ExperienceSummary {
  id: number;
  title: string;
  category: string;
  city: string;
  venue: string;
  date_from: string;
  date_to: string;
  price_from: string;
  currency: string;
  distance_km: number | null;
}

export interface HotelSummary {
  id: number;
  name: string;
  city: string;
}

export interface AddonSummary {
  id: number;
  name: string;
  description: string;
  price: string;
  currency: string;
}

export interface HotelPackageSummary {
  experience_id: number | null;
  hotel: HotelSummary;
  addons: AddonSummary[];
}

export interface SessionEventData {
  session_id: string;
}

export interface ErrorEventData {
  message: string;
}

export type PartyType = "romantic" | "family" | "business";

export interface ChatMessage {
  role: "user" | "assistant";
  text: string;
}
