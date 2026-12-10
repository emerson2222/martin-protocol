# Martin Protocol production database design

**As inspected:** 10 December 2026. The live Supabase `public` schema contains 30 tables: 15 application tables and 15 Django or security-support tables. The ERD covers all 15 application tables and their live foreign-key relationships.

![Production application ERD](production-erd.png)

[Mermaid source](production-erd.mmd)

## Application data and current row counts

These counts were queried from production on 10 December 2026. The catalogue contains the three canonical service groups and 15 services. Counts include active and inactive rows.

| Table | Rows | What it stores |
|---|---:|---|
| `website_servicegroup` | 3 | Service categories, descriptions, display order and an optional default staff role. The groups are VIP and Protocol Support, Registration and Access, and Event Coordination. |
| `website_service` | 15 | Real service offerings in those categories, with optional role assignment and optional homepage-card title and gallery-photo link. Names are unique within each category. |
| `bookings_staffrole` | 4 | Staff positions, RWF hourly rate, default staffing and hours, selection defaults, tooltip and generated unique code. |
| `bookings_region` | 6 | Regions available for quote requests. |
| `bookings_booking` | 6 | Booking enquiries with generated reference, contact details, occasion label stored as text, requested-service text, date, guest count, notes, status and timestamps. |
| `bookings_blockeddate` | 1 | Dates marked unavailable, with an internal reason. Each date is unique. |
| `bookings_quoterequest` | 5 | Quote enquiries with contact details, date, duration, region, guests, occasion, USD and RWF estimate totals, status and notes. |
| `bookings_quoteline` | 5 | Staff-role line items for a quote. Role names and rates are snapshots, with staffing quantity and hours. |
| `bookings_subscriber` | 3 | Mailing-list subscriber name, unique email, active state and signup time. |
| `website_galleryimage` | 6 | Ordered, visible gallery photos with alt text and an optional service-category association. |
| `website_heroimage` | 4 | Ordered, visible homepage hero images and alt text. |
| `website_partner` | 7 | Partner name, logo image or URL, text style, display order and visibility. |
| `website_stat` | 3 | Website statistic value and label, display order and visibility. |
| `website_whytile` | 8 | “Why choose us” content tiles, represented as text or photo entries with title, text, icon, image and alt text fields. |
| `website_sitesettings` | 1 | Brand and site copy, SEO and social-sharing values, contact details, location and social profile links. The live schema also has `whatsapp_number`, which is absent from the checked-out Django model and tracked migrations. |

Uploaded image files are stored outside PostgreSQL. The database stores their paths or image URLs. Website copy supports the agency’s VIP and protocol support, registration and access, and event coordination services for conferences, summits, galas, weddings and private or official gatherings.

## Relationship and integrity rules

- Each service belongs to one service category. A category can have multiple services and gallery photos. A category or service can optionally use a staff role; a service role can override the category’s default role.
- A service can optionally link to a gallery photo for its homepage card. The portal limits the photo choices to the service’s category.
- A region can be used by many quote requests. Each quote request has one region and may contain multiple quote lines. Each quote line belongs to one quote.
- Booking `occasion` and `service_requested` are text fields, not foreign keys. Historical event labels remain readable without a link to an event-type table.
- Quote-line role names and rates are copied into each quote so saved estimates retain their original values if current role rates change.
- Booking status values are `new`, `contacted`, `confirmed`, `completed` and `cancelled`. Quote-request status values are `new`, `contacted`, `accepted` and `closed`.
- The Django model allows at most one confirmed booking per event date. It also prevents confirmation on a blocked date. Blocked dates are stored separately from bookings.
- The production service uniqueness constraint is unconditional: two rows cannot share the same service name in one category. Names may be reused in different categories.

## Field inventory by application table

The field names below were read from the live production schema. `id` is the primary key except where noted. `FK` marks a foreign key and `UK` marks a unique field.

| Table | Production fields |
|---|---|
| `bookings_blockeddate` | `id` bigint; `date` date (UK); `reason` varchar. |
| `bookings_region` | `id` bigint; `name` varchar (UK); `order` integer; `is_active` boolean. |
| `bookings_staffrole` | `id` bigint; `name` varchar (UK); `order` integer; `is_active` boolean; `hourly_rate` integer; `default_staff`, `default_hours` smallints; `selected_by_default` boolean; `tooltip` varchar; `code` varchar (UK). |
| `bookings_booking` | `id` bigint; `reference` varchar (UK); `full_name`, `phone`, `email`; `event_date` date; `guests` integer; `notes` text; `status` varchar; `internal_notes` text; `created_at`, `updated_at` timestamps; `service_requested`, `occasion` varchars. There is no `event_type_id` column. |
| `bookings_quoterequest` | `id` bigint; `reference` varchar (UK); `full_name`, `email`, `phone`; `notes` text; `start_date` date; `days` smallint; `guests` integer; `occasion` varchar; `total_usd`, `total_rwf` integers; `status` varchar; `internal_notes` text; `created_at` timestamp; `region_id` bigint FK. |
| `bookings_quoteline` | `id` bigint; `role_name` varchar; `hourly_rate`, `hourly_rate_rwf` integers; `staff`, `hours` smallints; `quote_id` bigint FK. |
| `bookings_subscriber` | `id` bigint; `name` varchar; `email` varchar (UK); `is_active` boolean; `created_at` timestamp. |
| `website_servicegroup` | `id` bigint; `order` integer; `is_active` boolean; `title` varchar; `column` smallint; `description` text; nullable `default_role_id` bigint FK. |
| `website_service` | `id` bigint; `order` integer; `is_active` boolean; `name`, `occasion`, `card_title` varchars; nullable `role_id` bigint FK; `group_id` bigint FK; nullable `card_image_id` bigint FK. Unique together: `group_id`, `name`. |
| `website_galleryimage` | `id` bigint; `order` integer; `is_active` boolean; `image`, `image_url`, `alt_text` varchars; nullable `service_group_id` bigint FK. |
| `website_heroimage` | `id` bigint; `order` integer; `is_active` boolean; `image`, `image_url`, `alt_text` varchars. |
| `website_partner` | `id` bigint; `order` integer; `is_active` boolean; `name`, `logo`, `logo_url` varchars; `text_style` smallint. |
| `website_sitesettings` | `id` bigint; `brand_name`, `seo_title`, `seo_description`, `share_image_url`, `google_site_verification` varchars; `hero_text`, `about_text`, `services_intro`, `why_intro` text; `email`, `phone`, `location`, `x_url`, `linkedin_url`, `instagram_url`, `whatsapp_number` varchars. |
| `website_stat` | `id` bigint; `order` integer; `is_active` boolean; `value`, `label` varchars. |
| `website_whytile` | `id` bigint; `order` integer; `is_active` boolean; `image`, `image_url`, `kind`, `title`, `icon`, `alt_text` varchars; `text` text. |

## Django and security-support tables

The other 15 public tables support Django authentication, permissions, admin history, sessions, caching and login protection. Their production counts are: `django_migrations` 50; `django_content_type` 25; `auth_permission` 100; `auth_group` 2; `auth_group_permissions` 50; `auth_user` 1; `auth_user_groups` 0; `auth_user_user_permissions` 0; `django_admin_log` 37; `axes_accessattempt` 0; `axes_accesslog` 20; `axes_accessfailurelog` 0; `axes_accessattemptexpiration` 0; `django_session` 16; and `django_cache` 52.

These tables track applied migrations, app/model permissions, user and group membership, admin changes, login attempts and access logs, sessions and cached values. The user table holds Django password hashes rather than plaintext passwords. These are operational records, not website catalogue content.

| Table | Production fields |
|---|---|
| `django_migrations` | `id` bigint PK; `app`, `name` varchars; `applied` timestamp. |
| `django_content_type` | `id` integer PK; `app_label`, `model` varchars. |
| `auth_permission` | `id` integer PK; `name`, `codename` varchars; `content_type_id` integer FK. |
| `auth_group` | `id` integer PK; unique `name` varchar. |
| `auth_group_permissions` | `id` bigint PK; `group_id`, `permission_id` integers FK. |
| `auth_user` | `id` integer PK; `password`, `username`, `first_name`, `last_name`, `email` varchars; nullable `last_login` timestamp; `is_superuser`, `is_staff`, `is_active` booleans; `date_joined` timestamp. |
| `auth_user_groups` | `id` bigint PK; `user_id`, `group_id` integers FK. |
| `auth_user_user_permissions` | `id` bigint PK; `user_id`, `permission_id` integers FK. |
| `django_admin_log` | `id` integer PK; `action_time` timestamp; `object_id`, `change_message` text; `object_repr` varchar; `action_flag` smallint; nullable `content_type_id` integer FK; `user_id` integer FK. |
| `axes_accessattempt` | `id` integer PK; `user_agent`, `http_accept`, `path_info` varchars; nullable `ip_address` inet and `username` varchar; `attempt_time` timestamp; `get_data`, `post_data` text; `failures_since_start` integer. |
| `axes_accesslog` | `id` integer PK; `user_agent`, `http_accept`, `path_info`, `session_hash` varchars; nullable `ip_address` inet and `username` varchar; `attempt_time` timestamp; nullable `logout_time` timestamp. |
| `axes_accessfailurelog` | `id` integer PK; `user_agent`, `http_accept`, `path_info` varchars; nullable `ip_address` inet and `username` varchar; `attempt_time` timestamp; `locked_out` boolean. |
| `axes_accessattemptexpiration` | `access_attempt_id` integer PK and FK to `axes_accessattempt`; `expires_at` timestamp. |
| `django_session` | `session_key` varchar PK; `session_data` text; `expire_date` timestamp. |
| `django_cache` | `cache_key` varchar PK; `value` text; `expires` timestamp. |

Framework foreign keys connect permissions to content types, membership rows to users, groups and permissions, admin-log entries to users and content types, and login-attempt expirations to access attempts. The two legacy content types and their eight permissions were removed. Their two admin-log rows were kept with `content_type_id` set to null.

## Production security state

RLS is disabled on all 30 public tables. Supabase flags this as a critical exposure: the `anon` and `authenticated` client roles can read or modify rows through Supabase client APIs. RLS was left unchanged as directed. This is separate from Django portal login and permissions. Turning RLS on without suitable policies could block legitimate application access, so no RLS or policy change was made.

## Schema difference to resolve

Production `website_sitesettings` contains `whatsapp_number`, but the checked-out `website/models.py` and tracked migrations do not define that field. The database can store it, but Django currently has no model field for reading or editing it. This schema drift remains separate from the service-catalog cleanup.
