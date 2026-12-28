# Product Requirements Document (PRD): SmartTask AI Assistant (v1.0)
Author: Jane Doe (Product Manager) | Status: In Review | Target Release: Q3 2026

## Executive Summary
TaskBuddy is an AI-powered mobile productivity layer designed to help knowledge workers automatically schedule daily tasks.

## Problem Statement & Context
Modern professionals spend up to 20% of their day manually sorting and rescheduling lists. 65% abandon productivity apps within 2 weeks.

## Product Scope
### In-Scope (MVP)
- Cross-platform mobile application (iOS & Android).
- Natural language task input and local push notifications.

### Out of Scope (Non-Goals)
- Desktop / Web application.
- Team collaboration and shared workspaces.
- Two-way Google Calendar / Outlook sync.
- Voice-to-text dictation.

## User Stories & Acceptance Criteria
- Given the user is on the main task screen, when they type "Review budget tomorrow at 2pm", then the system extracts title, date, and time (14:00).
- Given no open slots exist, when auto-scheduling fails, then the system flags the task as Unscheduled and offers 3 alternative slots.

## Non-Functional Requirements
- Performance: natural language parsing returns in < 500ms.
- Security: all task data encrypted at rest using AES-256.
- Reliability: offline queue persists and syncs on reconnection.
