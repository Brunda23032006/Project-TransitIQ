// Mirrors the Pydantic response models in backend/app/schemas/.
// Keep these in step with the backend: /docs shows the authoritative shapes.

export type FeedbackCategoryKey =
  | "crowding"
  | "punctuality"
  | "cleanliness"
  | "service_driver"
  | "route_stop"
  | "other";

export type SeverityKey = "low" | "medium" | "high" | "critical";

export type TrendStatus = "improving" | "stable" | "deteriorating" | "insufficient_data";

export type TripStatus = "scheduled" | "completed" | "delayed" | "cancelled";

export type ClassificationSource = "manual" | "model" | "rules";

export type DataSource = "generated" | "nyc_311" | "user_submitted";

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface Route {
  id: number;
  route_number: string;
  route_name: string;
  origin: string;
  destination: string;
  active: boolean;
  created_at: string;
}

export interface Stop {
  id: number;
  route_id: number;
  stop_name: string;
  sequence: number;
}

export interface RouteDetail extends Route {
  stops: Stop[];
}

export interface Bus {
  id: number;
  registration_number: string;
  model: string;
  capacity: number;
  active: boolean;
  created_at: string;
}

export interface Trip {
  id: number;
  route_id: number;
  bus_id: number | null;
  scheduled_departure: string;
  scheduled_arrival: string;
  actual_departure: string | null;
  actual_arrival: string | null;
  status: TripStatus;
  created_at: string;
  departure_delay_minutes: number | null;
  arrival_delay_minutes: number | null;
}

export interface Feedback {
  id: number;
  route_id: number;
  trip_id: number | null;
  bus_id: number | null;
  overall_rating: number;
  punctuality_rating: number;
  cleanliness_rating: number;
  crowding_rating: number;
  driver_behavior_rating: number;
  comment: string | null;
  category: FeedbackCategoryKey;
  severity: SeverityKey;
  classified_by: ClassificationSource;
  data_source: DataSource;
  submitted_at: string;
}

export interface FeedbackDetail extends Feedback {
  route_number: string | null;
  route_name: string | null;
  is_complaint: boolean;
  time_slot: string | null;
  time_slot_label: string | null;
}

export interface RatingSummary {
  feedback_count: number;
  average_overall_rating: number | null;
  average_punctuality_rating: number | null;
  average_cleanliness_rating: number | null;
  average_crowding_rating: number | null;
  average_driver_behavior_rating: number | null;
}

export interface ComplaintSummary {
  total_feedback: number;
  total_complaints: number;
  complaints_this_month: number;
  complaints_this_week: number;
  severe_complaints: number;
  complaint_rate: number;
  severe_rate: number;
}

export interface CategoryCount {
  category: FeedbackCategoryKey;
  label: string;
  count: number;
  share: number;
}

export interface SeverityCount {
  severity: SeverityKey;
  label: string;
  count: number;
  share: number;
}

export interface TimeSlotStat {
  time_slot: string;
  label: string;
  feedback_count: number;
  complaint_count: number;
  severe_count: number;
  complaint_rate: number;
  average_overall_rating: number | null;
}

export interface Insight {
  key: string;
  text: string;
  tone: "positive" | "negative" | "neutral";
  value: number | null;
  route_id?: number | null;
  category?: string | null;
  time_slot?: string | null;
  route_ids?: number[] | null;
}

export interface TrendPoint {
  period_start: string;
  feedback_count: number;
  complaint_count: number;
  severe_count: number;
  complaint_rate: number;
  average_overall_rating: number | null;
  average_punctuality_rating: number | null;
  rating_moving_average: number | null;
}

export interface TrendResponse {
  period: string;
  route_id: number | null;
  points: TrendPoint[];
}

export interface PeriodComparison {
  period_days: number;
  current_period_start: string;
  current_period_end: string;
  previous_period_start: string;
  previous_period_end: string;
  current: Record<string, number | null>;
  previous: Record<string, number | null>;
  changes: Record<string, number | null>;
  rating_change_pct: number | null;
  status: TrendStatus;
  has_enough_data: boolean;
  min_feedback_per_period: number;
}

export interface HealthScoreComponents {
  raw?: Record<string, number | null>;
  normalised?: Record<string, number>;
  weighted_contribution?: Record<string, number>;
}

export interface HealthScore {
  health_score: number | null;
  feedback_count: number;
  confident: boolean;
  reason: string | null;
  components: HealthScoreComponents;
  weights: Record<string, number>;
  trend_status: TrendStatus | null;
}

export interface RouteRanking extends HealthScore {
  rank: number;
  route_id: number;
  route_number: string;
  route_name: string;
}

export interface RouteSummary {
  route_id: number;
  route_number: string;
  route_name: string;
  ratings: RatingSummary;
  complaints: ComplaintSummary;
  top_issues: CategoryCount[];
  worst_time_slot: TimeSlotStat | null;
  categories: CategoryCount[];
  severities: SeverityCount[];
  time_slots: TimeSlotStat[];
  health: HealthScore;
  comparison: PeriodComparison;
  insights: Insight[];
}

export interface Overview {
  ratings: RatingSummary;
  complaints: ComplaintSummary;
  active_routes: number;
  total_routes: number;
  deteriorating_routes: number;
  categories: CategoryCount[];
  severities: SeverityCount[];
  time_slots: TimeSlotStat[];
  insights: Insight[];
  generated_at: string;
}

export interface RouteAnalyticsRow {
  route_id: number;
  route_number: string;
  route_name: string;
  active: boolean;
  feedback_count: number;
  average_overall_rating: number | null;
  complaint_count: number;
  complaint_rate: number;
  severe_count: number;
  health_score: number | null;
  confident: boolean;
  trend_status: TrendStatus;
  rating_change_pct: number | null;
  top_issue: string | null;
  worst_time_slot: string | null;
}

export interface Methodology {
  health_score_weights: Record<string, number>;
  deterioration_threshold_pct: number;
  improvement_threshold_pct: number;
  min_feedback_per_period: number;
  min_feedback_for_confident_score: number;
  trend_saturation_pct: number;
  low_rating_threshold: number;
  time_slots: { key: string; label: string; start_hour: number; end_hour: number }[];
  severity_rule: Record<string, string>;
}

export interface Classification {
  category: FeedbackCategoryKey;
  label: string;
  source: ClassificationSource;
  confidence: number | null;
}

export interface AIStatus {
  ai_enabled: boolean;
  model_available: boolean;
  model_path: string;
  min_confidence: number;
  active_strategy: "model" | "keyword_rules";
}

export interface FeedbackCreate {
  route_id: number;
  trip_id?: number | null;
  bus_id?: number | null;
  overall_rating: number;
  punctuality_rating: number;
  cleanliness_rating: number;
  crowding_rating: number;
  driver_behavior_rating: number;
  comment?: string | null;
  category?: FeedbackCategoryKey | null;
  severity?: SeverityKey | null;
}
