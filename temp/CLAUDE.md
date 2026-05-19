# UI Design Guidance

## Core UI Philosophy

The AquaSense AI interface should feel like:

* an industrial monitoring platform
* a modern SCADA-style dashboard
* a real-time operational intelligence system

The UI is not a marketing website.

Prioritise:

* operational clarity
* real-time visibility
* fast anomaly recognition
* predictive awareness
* resilience during degraded states

The UI should answer:

1. What is happening right now?
2. What will happen next?
3. What requires intervention?
4. Is the system trustworthy?

---

# Visual Direction

## Theme

Default to dark mode.

Reasoning:

* improves chart readability
* resembles industrial monitoring systems
* increases perceived professionalism
* makes alerts visually prominent

Avoid:

* bright white backgrounds
* playful gradients
* excessive glow effects
* consumer-style UI aesthetics

---

## Colour Palette

Use semantic colours consistently.

### Safe / Compliant

```text id="a7l4na"
Emerald / green
```

### Warning / Elevated Risk

```text id="8a0lra"
Amber / yellow
```

### Violation / Critical

```text id="k7iv4w"
Red
```

### Branding / Accent

```text id="obpk8h"
Cyan / teal
```

### Background Surfaces

```text id="g9n3b6"
Slate / charcoal neutrals
```

Never use semantic colours inconsistently.

Example:

* do not use red for decorative accents
* do not use green for non-compliance states

---

# Layout Principles

## Information Density

The dashboard should be information-dense but readable.

Prioritise:

* rapid scanning
* clear hierarchy
* low cognitive overhead

Avoid:

* oversized padding
* giant cards
* excessive whitespace
* hidden critical information

The UI should feel operational, not minimalistic.

---

## Dashboard Structure

Preferred layout:

```text id="m72g57"
Top Navigation
Sidebar
Status Summary Row
Main Chart Grid
Incident Timeline
```

---

## Top Navigation

Should contain:

* product branding
* facility selector
* websocket/system health indicator
* current timestamp
* active alert count

The top bar should remain compact.

Avoid tall hero-style headers.

---

## Sidebar

Primary navigation:

* Dashboard
* Alerts
* Reports
* Historical Trends
* Configuration

The sidebar should:

* collapse cleanly
* remain visually lightweight
* avoid excessive nesting

---

# Status Summary Cards

Status cards should surface:

* compliance state
* operational risk score
* active alert count
* sensor uptime

Cards must:

* support semantic colouring
* display current operational severity immediately
* remain readable at a glance

Example:

```text id="0lqf9j"
SAFE
Risk Score: 22/100
No Active Violations
```

Avoid verbose paragraphs inside summary cards.

---

# Chart Design

Charts are a core product feature.

Charts should communicate:

* current state
* historical trend
* predicted trajectory
* compliance proximity

Charts are not decorative.

---

## Required Sensor Charts

Support:

* pH
* COD
* BOD
* TSS
* temperature
* toxicity

Render within a responsive grid layout.

Preferred layout:

```text id="w0m8a7"
2 × 3 chart grid
```

---

# Threshold Overlays

All charts should support:

* warning thresholds
* legal thresholds
* compliance zones

Visual behaviour:

* safe zone → muted background
* warning zone → amber tint
* breach zone → red tint

Thresholds should remain visible without overwhelming the chart.

---

# Prediction Visualisation

Prediction rendering is a major differentiator.

Predicted values should:

* extend from live values
* use dotted lines
* visually distinguish future vs current state

Include:

* projected breach markers
* breach ETA indicators
* confidence indicators where available

Example:

```text id="ztb7ri"
COD projected breach in 38 minutes
```

Avoid rendering predictions identically to live data.

---

# Anomaly Markers

Anomalies should appear directly on charts.

Examples:

* spike markers
* shaded anomaly windows
* warning dots
* threshold-cross markers

Anomalies should correlate visually with:

* incident timeline events
* alert feed entries

---

# Real-Time Behaviour

## Websocket Resilience

The websocket connection must be visible in the UI.

Supported states:

* connected
* reconnecting
* degraded
* disconnected

Never silently fail websocket updates.

---

## Stale Data Handling

Do not clear readings during outages.

Maintain:

* last valid numeric value

Overlay stale indicators:

```text id="yo3e40"
ERR
STALE
RECONNECTING
```

The UI should preserve operator context during failures.

Avoid:

* blanking charts
* removing values entirely
* flickering reconnect states

---

## Partial Payload Handling

Malformed websocket payloads should:

* partially apply valid fields
* preserve previous valid values
* generate alert feed events

Do not discard entire updates when partial data remains usable.

Example:

```json id="2i95vu"
{
  "ph": 7.2,
  "cod": null,
  "bod": 180
}
```

Expected behaviour:

* update pH
* update BOD
* preserve previous COD value
* raise degraded-data alert

---

# Alert System

The alert system should have multiple layers.

## Layer 1 — Toast Notifications

For transient operational events.

Examples:

* websocket reconnect
* anomaly detected
* prediction generated

---

## Layer 2 — Persistent Banners

For active critical states.

Examples:

* active compliance breach
* degraded monitoring
* sensor outage

---

## Layer 3 — Incident Feed

Persistent chronological event history.

Include:

* timestamp
* severity
* parameter
* event description

---

# Incident Timeline Design

The incident feed is operationally important.

Display:

* newest first
* severity indicators
* parameter labels
* resolution status

Event types:

* warnings
* violations
* anomaly detections
* predictive breach alerts
* websocket degradation events
* recovery events

The incident timeline should remain continuously visible.

Avoid hiding it behind modal flows.

---

# Risk Score UX

Risk score should appear globally visible.

Recommended:

* summary card
* trend arrow
* semantic severity colouring

Example:

```text id="e5emr6"
Risk Score: 71 ↑
HIGH RISK
```

Risk scores should update live.

---

# Performance Guidance

Avoid excessive React state.

Prefer:

* derived values
* memoised selectors
* isolated websocket hooks

Avoid:

* duplicated state trees
* unnecessary rerenders
* global state for transient values

---

# Websocket Architecture

Extract websocket logic into:

* reusable hooks
* helper services
* isolated state handlers

The websocket layer should:

* reconnect safely
* debounce reconnect spam
* preserve previous valid values
* isolate malformed payload handling

---

# Rendering Stability

The dashboard must remain stable during:

* malformed payloads
* websocket reconnects
* partial outages
* stale sensor data

Avoid:

* full-page rerenders
* layout jumps
* chart remounting

---

# PDF Report Design Consistency

PDF reports should visually match the dashboard.

Shared styling:

* colour palette
* typography
* semantic severity colours
* chart styling
* threshold overlays

The report should feel like:

* a continuation of the dashboard
* an enterprise operational artifact

---

# PDF Report Sections

Required sections:

* executive summary
* risk score summary
* embedded charts
* predicted breach timeline
* incident chronology
* auto recommendations

Reports should prioritise:

* readability
* operational clarity
* regulator-facing professionalism

---

# Recommendation Rendering

Recommendations should:

* be concise
* operationally actionable
* tied directly to observed conditions

Example:

```text id="k5v7me"
Investigate recurring evening COD spikes.
Inspect suspended solids filtration system.
```

Avoid vague recommendations.

---

# UI Anti-Patterns

Avoid:

* consumer-style animations
* excessive motion
* neon cyberpunk aesthetics
* oversized typography
* hidden operational information
* modal-heavy workflows
* decorative dashboards
* empty-state-heavy layouts

This system is an operational monitoring tool first.

---

# Overall UX Goal

The UI should consistently communicate:

```text id="py6l0n"
What is happening now.
What is likely to happen next.
What requires intervention.
Whether the monitoring system itself is trustworthy.
```
