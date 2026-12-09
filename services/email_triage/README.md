# email_triage

**Status:** not started. **Milestone:** M5.

SES writes raw mail to S3. This Lambda screens the body, classifies it with Haiku 5.5 (application_received, rejection, interview_request, scheduling_confirmation, assessment, other), extracts dates and links, and matches it to an application. It prefers no match over a wrong match. Confirmed interview times go to the calendar through the Gateway.

- **Triggered by:** S3 event from SES
- **Writes:** email_events, application status changes, calendar events

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
