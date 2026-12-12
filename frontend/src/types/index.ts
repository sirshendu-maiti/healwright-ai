export interface User {
  id: number;
  email: string;
  full_name: string;
  role: "admin" | "qa_engineer" | "developer" | "viewer";
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: number;
  name: string;
  description: string | null;
  target_url: string;
  environment: "development" | "staging" | "production";
  repository_url: string | null;
  browser_config: "chromium" | "firefox" | "webkit";
  owner_id: number;
  created_at: string;
  updated_at: string;
  suite_count: number;
  test_case_count: number;
  run_count: number;
  healing_count: number;
}

export interface Application {
  id: number;
  project_id: number;
  name: string;
  base_url: string;
  environment: string;
  browser: "chromium" | "firefox" | "webkit";
  auth_type: "none" | "basic" | "bearer" | "form" | "headers";
  masked_auth_config: Record<string, unknown>;
  timeout_ms: number;
  connection_status: "unknown" | "connected" | "unreachable" | "error";
  last_checked_at: string | null;
  last_status_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface TestCase {
  id: number;
  project_id: number;
  suite_id: number;
  name: string;
  description: string | null;
  script_path: string;
  script_content: string;
  expected_result: string | null;
  execution_status: string;
  is_enabled: boolean;
  timeout_seconds: number;
  created_at: string;
  updated_at: string;
}

export interface TestSuite {
  id: number;
  project_id: number;
  application_id: number | null;
  name: string;
  description: string | null;
  tags: string[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
  test_cases: TestCase[];
}

export interface TestRunResult {
  id: number;
  run_id: number;
  test_case_id: number;
  test_case_name: string | null;
  status: string;
  duration_ms: number;
  error_message: string | null;
  failure_classification: string | null;
  logs: string | null;
  screenshot_id: number | null;
  screenshot_url: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface TestRun {
  id: number;
  run_code: string;
  project_id: number;
  project_name: string | null;
  suite_id: number | null;
  suite_name: string | null;
  triggered_by_id: number | null;
  trigger_source: string;
  mode: "baseline" | "healing";
  browser: string;
  status: string;
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  healed_tests: number;
  duration_ms: number;
  logs: string | null;
  commit_sha: string | null;
  branch: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  results: TestRunResult[];
}

export interface ElementFingerprint {
  id: number;
  project_id: number;
  test_case_id: number | null;
  element_name: string;
  version: number;
  is_active: boolean;
  tag_name: string;
  element_id: string | null;
  css_classes: string[];
  inner_text: string | null;
  xpath: string | null;
  css_selector: string | null;
  aria_role: string | null;
  attributes: Record<string, unknown>;
  bbox_x: number;
  bbox_y: number;
  bbox_width: number;
  bbox_height: number;
  viewport_width: number;
  viewport_height: number;
  parent_tag: string | null;
  parent_id: string | null;
  children_count: number;
  children_tags: string[];
  page_url: string;
  screenshot_path: string | null;
  created_at: string;
  updated_at: string;
}

export interface HealingCandidate {
  locator: string;
  css_selector?: string;
  xpath?: string;
  tag_name: string;
  element_id: string | null;
  inner_text: string | null;
  css_classes: string[];
  aria_role: string | null;
  confidence_score: number;
  similarity_breakdown: Record<string, unknown>;
}

export interface HealingEvent {
  id: number;
  run_id: number;
  run_result_id: number | null;
  project_id: number;
  project_name: string | null;
  test_case_id: number;
  test_case_name: string | null;
  fingerprint_id: number | null;
  element_name: string;
  original_locator: string;
  replacement_locator: string | null;
  confidence_score: number;
  healing_type: string;
  decision: string;
  decision_reason: string;
  failure_classification: string;
  execution_result: string;
  similarity_breakdown: Record<string, unknown>;
  candidates: HealingCandidate[];
  old_screenshot_path: string | null;
  new_screenshot_path: string | null;
  page_url: string | null;
  created_at: string;
}

export interface LocatorHistoryItem {
  id: number;
  project_id: number;
  test_case_id: number | null;
  fingerprint_id: number | null;
  healing_event_id: number | null;
  element_name: string;
  previous_locator: string;
  new_locator: string;
  previous_fingerprint: Record<string, unknown>;
  updated_fingerprint: Record<string, unknown>;
  confidence_score: number;
  change_reason: string;
  created_at: string;
}

export interface ThresholdConfig {
  id?: number;
  configuration_id?: number;
  confidence_threshold: number;
  ambiguity_margin: number;
  weight_text: number;
  weight_class: number;
  weight_attribute: number;
  weight_position: number;
  weight_parent: number;
  weight_role: number;
  weight_semantic: number;
}

export interface Configuration {
  id: number;
  project_id: number | null;
  browser: "chromium" | "firefox" | "webkit";
  headless: boolean;
  execution_timeout_ms: number;
  retry_attempts: number;
  retry_delay_ms: number;
  capture_screenshots: boolean;
  baseline_update_policy: "auto_on_heal" | "manual_approval" | "never";
  enable_semantic_similarity: boolean;
  logging_level: "DEBUG" | "INFO" | "WARNING" | "ERROR";
  threshold: ThresholdConfig;
  created_at: string;
  updated_at: string;
}

export interface ReportItem {
  id: number;
  project_id: number;
  run_id: number;
  format: "html" | "json" | "pdf";
  title: string;
  file_path: string;
  summary_json: Record<string, unknown>;
  generated_by_id: number | null;
  created_at: string;
}

export interface IntegrationItem {
  id: number;
  project_id: number;
  provider: string;
  repository_owner: string;
  repository_name: string;
  default_branch: string;
  workflow_path: string;
  is_enabled: boolean;
  has_webhook_secret: boolean;
  has_api_token: boolean;
  last_triggered_at: string | null;
  last_status: string | null;
  created_at: string;
  updated_at: string;
}
