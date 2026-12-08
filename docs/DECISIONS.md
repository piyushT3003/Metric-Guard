# Engineering decisions

Use character offsets with half-open intervals against the original query string for evidence. Keep SQL execution out of the audit path. Use the certified dictionary as a reference even when only one implementation is supplied. Use JSON-compatible YAML for the bundled dictionary so the web client can consume the same file. Treat fan-out as a schema-backed risk, not a measured cardinality.

