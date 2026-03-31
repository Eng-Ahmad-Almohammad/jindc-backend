# External Entity Excel Workflow API

Employee-only workflow for submitting Excel templates to a chosen **directorate** and **liaison-officer role** (ضابط ارتباط), with review by the liaison, the directorate **data auditor** (مدقق بيانات), and the **directorate manager**.

## Permissions

- `applications.external_entity_excel.read_externalentityexcelapplication` — list external-entity Excel applications and liaison-officer roles.
- `applications.external_entity_excel.write_externalentityexcelapplication` — create external-entity Excel workflow applications.

Backfill assigns both permissions to role **External Entity Excel Submitter** (`01JDQKROLE000000000044`). Assign users to that role as needed.

## List liaison-officer roles

**GET** `/api/v1/applications/employee/liaison-officer-roles/`

Returns active `Role` rows with `is_liaison_officer=true`, ordered by Arabic name. Response items include `id`, `name`, `name_ar`.

## List & create applications (starts workflow)

**GET** `/api/v1/applications/employee/external-entity-excel/`

Returns a paginated list of external-entity Excel applications for employees, using the same shape as the detail serializer (application number, status, directorate, liaison role, template files, filled files, submitted_by, timestamps).

Supported query parameters:

- `application_number` — partial match on application number.
- `directorate` — filter by directorate ID (ULID).
- `liaison_officer_role` — filter by liaison-officer role ID (ULID).
- `search` — free-text search across:
  - `application_number`
  - submitter `full_name`
  - submitter `email`

**GET** `/api/v1/applications/employee/external-entity-excel/{id}/`

Returns a single external-entity Excel application in the same shape as the list items.

**POST** `/api/v1/applications/employee/external-entity-excel/`  
`Content-Type: multipart/form-data`

| Field | Type | Required |
|-------|------|----------|
| `note` | string | yes |
| `directorate` | ULID | yes (active directorate) |
| `liaison_officer_role` | ULID | yes (must be a liaison-officer role) |
| `template_files` | file[] | yes (1–20 files; XLS/XLSX/CSV; total ≤ 100 MB) |

On success returns **201** with the employee detail shape (including `application_number`, `status`, nested `template_files`, empty `filled_files` until the liaison uploads).

The workflow instance is created immediately; the first step uses the **External Entity Excel Submitter** role — reviewers **claim** the item from the pool, then POST workflow actions as usual.

## Workflow actions (liaison step)

When the current step is **External Entity Excel Liaison Officer Review**, approving to the data-auditor step requires multipart payload:

| Field | Required |
|-------|----------|
| `action_id` | yes (ActionExecution id) |
| `notes` | optional |
| `filled_excel_files` | yes (1–20 files; XLS/XLSX/CSV; **total** ≤ 100 MB) |

Frozen actions expose `payload_capabilities: ["can_submit_filled_excel"]` and `payload_required_fields: ["filled_excel_files"]` for this transition.

Original `template_files` on the application are unchanged; filled files are stored separately and replace any previous filled set for that application.

## Workflow definition (backfill)

- Fixture: `backfill/external-entity-excel-workflow.json`
- Roles fixture: `backfill/external-entity-excel-roles.json` (33 liaison roles + submitter)
- Content mapping: `external_entity_excel_application` → workflow `01JDQKWF000000000004`

## Directorate admin

Creating a directorate still creates **Directorate Manager of {name_en}**; it also creates **Data Auditor of {name_en}** (Arabic: **مدقق بيانات - {name_ar}**), both linked on `directorate.roles`. Renaming the directorate updates both role names.

## Final approval

When the directorate manager **approves**, `publish_content_version` runs a stub hook that prints a marker line and contains **TODO**s for future integrations (notifications, exports, etc.).
