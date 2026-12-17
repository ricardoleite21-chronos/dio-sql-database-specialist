-- Apply only once, after capturing the baseline plan; scripts/validate.py does this automatically.
CREATE INDEX idx_event_type_time ON ops_events(event_type,occurred_at);
