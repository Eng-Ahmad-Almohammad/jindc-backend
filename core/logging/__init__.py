"""Structured logging utilities for the jindc-backend service.

Canonical JSON Log Schema
--------------------------
Every log line emitted by this service is a single-line JSON object. The
following keys are always present:

Required fields
~~~~~~~~~~~~~~~
timestamp   str     ISO-8601 UTC timestamp, e.g. "2026-04-07T12:34:56.789Z"
level       str     Python log level: DEBUG | INFO | WARNING | ERROR | CRITICAL
message     str     Human-readable log message
logger      str     Dotted module name of the logger, e.g. "workflow.services"
service     str     Service identifier — always "jindc-backend"
env         str     Deployment environment — development | staging | production

Correlation fields (present on HTTP requests and Celery jobs)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
request_id  str     UUID4 generated per HTTP request, or Celery task_id for jobs
user_id     str     Authenticated user primary key (omitted for anonymous calls)
trace_id    str     OpenTelemetry trace ID when tracing is enabled

HTTP-specific fields (logged by RequestLoggingMiddleware)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
event       str     Structured event name, e.g. "http.request.completed"
method      str     HTTP method: GET | POST | PUT | PATCH | DELETE
path        str     URL path, e.g. "/api/v1/workflow/instances/"
status_code int     HTTP response status code
duration_ms int     Wall-clock request duration in milliseconds

Celery-specific fields (logged via Celery signals)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
event       str     e.g. "celery.task.started" | "celery.task.completed"
task_name   str     Fully-qualified task name
task_id     str     Same as request_id for easy cross-querying
task_state  str     Celery task state on completion

Exception fields (added automatically when exc_info is set)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
exc_info    str     Formatted traceback string

Allowed Loki labels (low-cardinality only)
------------------------------------------
The Promtail pipeline promotes ONLY the following keys to Loki stream labels.
All other fields remain inside the log line body (searchable via LogQL `|=`
and `| json` filters, but not used as stream selectors).

  service   — e.g. "jindc-backend"
  env       — e.g. "production"
  level     — e.g. "ERROR"
  container — populated by Promtail/Docker discovery
  namespace — populated by Promtail/Kubernetes discovery (if applicable)

HIGH-CARDINALITY fields (request_id, user_id, path, task_id, …) MUST NEVER
become Loki labels.  They are queryable via `| json` inside a log panel or
alert rule.

Event taxonomy
--------------
Use the ``event`` field with a dot-separated namespace to enable easy
structured filtering in Grafana / Loki:

  http.request.started
  http.request.completed
  celery.task.started
  celery.task.completed
  celery.task.failed
  auth.login_failed
  auth.login_succeeded
  auth.token_refreshed
  workflow.transition.started
  workflow.transition.completed
  workflow.transition.failed
  notification.send.started
  notification.send.failed

Sensitive data policy
---------------------
The SensitiveDataFilter strips the following keys from ``record.args`` dicts
before they reach the handler.  Never log raw values for these fields; log
categories or hashed identifiers instead.

  password, password1, password2, new_password, old_password
  token, access_token, refresh_token
  secret, api_key, apikey
  otp, otp_code
  authorization, x-api-key, cookie, set-cookie
  private_key, rsa_private_key
  national_id
"""
