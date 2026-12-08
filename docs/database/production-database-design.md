# Martin Protocol production database design

**As inspected:** 8 December 2026. The live Supabase `public` schema contains 32 tables: 17 application tables and 15 Django or security-support tables. The application tables store website content, service offerings, event enquiries, quote requests, and mailing-list subscriptions. The ERD below covers all 17 application tables and their live foreign-key relationships.

![Production application ERD](production-erd.png)

[Mermaid source](production-erd.mmd)

## Application data and current row counts

Row counts below were queried from production on 8 December 2026. “Active” records are controlled by Boolean flags for website/service options; counts include both active and inactive records.

| Table | Rows | What it stores |
|---|---:|---|
| `website_servicegroup` | 5 | Service categories, their descriptions and website display position, plus an optional default staff role. |
| `website_service` | 33 | Individual services grouped under a category, optional role and occasion label, order and visibility. Production has 33 services with no duplicate names within a category. An unconditional unique constraint on `(group_id, name)` blocks duplicates even when a row is inactive. |
| `bookings_staffrole` | 4 | Staff positions, RWF hourly rate, default staffing and hours, selection defaults, tooltip and generated unique code. |
| `bookings_eventtype` | 7 | Event types used on the site and optionally linked to a booking or occasion card. |
| `bookings_region` | 6 | Regions available for quote requests. |
| `bookings_booking` | 6 | Event booking enquiries: generated reference, contact details, optional event type, requested service text, date, guest count, public notes, status, private internal notes and timestamps. |
| `bookings_blockeddate` | 1 | Dates marked unavailable, with an internal reason. Each date is unique. |
| `bookings_quoterequest` | 5 | Quote enquiry: generated reference, contact details, date, duration, region, guests, occasion, USD legacy and RWF estimate totals, status, notes and creation time. |
| `bookings_quoteline` | 5 | Staff-role line items for a quote: copied role name and rate values, staffing quantity and hours. Names/rates are stored as snapshots rather than linked to the current role record. |
| `bookings_subscriber` | 3 | Mailing-list subscriber name, unique email, active state and signup time. |
| `website_occasioncard` | 6 | Occasion cards and images for the website. Optional event type is one-to-one; optional gallery group identifies the service gallery opened by the card. Includes the general-card flag. |
| `website_galleryimage` | 7 | Ordered, visible gallery photos with alt text and optional service-category association. |
| `website_heroimage` | 4 | Ordered, visible hero images and alt text. |
| `website_partner` | 7 | Partner name, logo image or URL, text style, order and visibility. |
| `website_stat` | 3 | Website statistic value and label, order and visibility. |
| `website_whytile` | 8 | “Why choose us” content tiles, represented as text or photo entries with title, text, icon, image and alt text fields. |
| `website_sitesettings` | 1 | Main brand and site copy, SEO/social-sharing values, contact details, location and social profile links. The live schema also has `whatsapp_number`; that column is absent from the checked-out Django model and migrations. |

The database stores uploaded-image paths and/or image URLs in its image fields; the image files themselves are held outside PostgreSQL. Website copy supports the agency’s VIP/protocol support, registration/access and event-coordination services, along with conferences, summits, galas, weddings and private or official gatherings.

## Relationship and integrity rules

- One service category has zero or more services. Each service belongs to one category. Each category and each service can optionally refer to a staff role. A category’s default role can be overridden by a service-specific role.
- A region can be used by many quote requests. Each quote request has one region and may contain multiple quote lines. Each quote line belongs to one quote.
- An event type can classify many bookings. A booking’s event type is optional. An event type may be linked to at most one occasion card; that link is optional.
- A service category can be linked to multiple gallery images and occasion cards. Those image/card links are optional.
- Booking `service_requested` is free text, not a foreign key to `website_service`. The database therefore does not enforce that a booking names an existing catalogue service.
- The current design stores estimates in integer USD and RWF fields. Quote-line rate values are copied into the quote so historical estimates can retain their original pricing if role rates later change.
- Booking status values in the application are `new`, `contacted`, `confirmed`, `completed` and `cancelled`. Quote-request status values are `new`, `contacted`, `accepted` and `closed`.
- The Django model allows at most one confirmed booking per event date. It also validates that a blocked date cannot be confirmed. Blocked dates are stored separately from booking records.
- The production service uniqueness constraint is unconditional: two rows cannot share the same service name in the same category. Names may be reused in different categories.

## Field inventory by application table

The following fields were read from production. `id` is the primary key except for framework tables described later. `FK` marks a foreign key and `UK` marks a unique field. Database types are shown where useful; labels in the first section above explain the stored content.

| Table | Production fields |
|---|---|
| `bookings_blockeddate` | `id` bigint; `date` date (unique); `reason` varchar. |
| `bookings_eventtype` | `id` bigint; `name` varchar (unique); `order` integer; `is_active` boolean. |
| `bookings_region` | `id` bigint; `name` varchar (unique); `order` integer; `is_active` boolean. |
| `bookings_staffrole` | `id` bigint; `name` varchar (unique); `order` integer; `is_active` boolean; `hourly_rate` integer; `default_staff` smallint; `default_hours` smallint; `selected_by_default` boolean; `tooltip` varchar; `code` varchar (unique). |
| `bookings_booking` | `id` bigint; `reference` varchar (unique); `full_name`, `phone`, `email`; `event_date` date; `guests` integer; `notes` text; `status` varchar; `internal_notes` text; `created_at`, `updated_at` timestamps; nullable `event_type_id` FK; `service_requested` varchar. |
| `bookings_quoterequest` | `id` bigint; `reference` varchar (unique); `full_name`, `email`, `phone`; `notes` text; `start_date` date; `days` smallint; `guests` integer; `occasion` varchar; `total_usd`, `total_rwf` integers; `status` varchar; `internal_notes` text; `created_at` timestamp; `region_id` bigint FK. |
| `bookings_quoteline` | `id` bigint; `role_name` varchar; `hourly_rate`, `hourly_rate_rwf` integers; `staff`, `hours` smallints; `quote_id` bigint FK. |
| `bookings_subscriber` | `id` bigint; `name` varchar; `email` varchar (unique); `is_active` boolean; `created_at` timestamp. |
| `website_servicegroup` | `id` bigint; `order` integer; `is_active` boolean; `title` varchar; `column` smallint; `description` text; nullable `default_role_id` bigint FK. |
| `website_service` | `id` bigint; `order` integer; `is_active` boolean; `name`, `occasion` varchars; nullable `role_id` bigint FK; `group_id` bigint FK. Unique together: `group_id`, `name`. |
| `website_occasioncard` | `id` bigint; `order` integer; `is_active` boolean; `image`, `image_url`, `title`, `alt_text`; nullable, unique `event_type_id` bigint FK; nullable `gallery_group_id` bigint FK; `is_general` boolean. |
| `website_galleryimage` | `id` bigint; `order` integer; `is_active` boolean; `image`, `image_url`, `alt_text`; nullable `service_group_id` bigint FK. |
| `website_heroimage` | `id` bigint; `order` integer; `is_active` boolean; `image`, `image_url`, `alt_text`. |
| `website_partner` | `id` bigint; `order` integer; `is_active` boolean; `name`, `logo`, `logo_url`; `text_style` smallint. |
| `website_sitesettings` | `id` bigint; `brand_name`, `seo_title`, `seo_description`, `share_image_url`, `google_site_verification`; `hero_text`, `about_text`, `services_intro`, `why_intro`; `email`, `phone`, `location`; `x_url`, `linkedin_url`, `instagram_url`; `whatsapp_number` (live-schema-only drift noted above). |
| `website_stat` | `id` bigint; `order` integer; `is_active` boolean; `value`, `label` varchars. |
| `website_whytile` | `id` bigint; `order` integer; `is_active` boolean; `image`, `image_url`, `kind`, `title`; `text` text; `icon`, `alt_text` varchars. |

## Django and security-support tables

The other 15 public tables support Django authentication, permissions, admin history, sessions, caching and login protection. Their production counts are: `django_migrations` 45; `django_content_type` 27; `auth_permission` 108; `auth_group` 2; `auth_group_permissions` 50; `auth_user` 1; `auth_user_groups` 0; `auth_user_user_permissions` 0; `django_admin_log` 37; `axes_accessattempt` 0; `axes_accesslog` 17; `axes_accessfailurelog` 0; `axes_accessattemptexpiration` 0; `django_session` 13; and `django_cache` 48.

These tables track applied migrations, app/model permissions, user and group membership, administrative changes, login attempts and access logs, session state, and cached values. The user table holds Django password hashes rather than plaintext passwords. These records are operational data, not website catalogue content.

| Table | Production fields |
|---|---|
| `django_migrations` | `id` bigint PK; `app`, `name` varchars; `applied` timestamp. |
| `django_content_type` | `id` integer PK; `app_label`, `model` varchars. |
| `auth_permission` | `id` integer PK; `name`, `codename` varchars; `content_type_id` integer FK. |
| `auth_group` | `id` integer PK; unique `name` varchar. |
| `auth_group_permissions` | `id` bigint PK; `group_id`, `permission_id` integers FK. |
| `auth_user` | `id` integer PK; `password`, `username`, `first_name`, `last_name`, `email` varchars; `last_login` nullable timestamp; `is_superuser`, `is_staff`, `is_active` booleans; `date_joined` timestamp. |
| `auth_user_groups` | `id` bigint PK; `user_id`, `group_id` integers FK. |
| `auth_user_user_permissions` | `id` bigint PK; `user_id`, `permission_id` integers FK. |
| `django_admin_log` | `id` integer PK; `action_time` timestamp; `object_id`, `change_message` text; `object_repr` varchar; `action_flag` smallint; nullable `content_type_id` integer FK; `user_id` integer FK. |
| `axes_accessattempt` | `id` integer PK; `user_agent`, `http_accept`, `path_info` varchars; nullable `ip_address` inet and `username` varchar; `attempt_time` timestamp; `get_data`, `post_data` text; `failures_since_start` integer. |
| `axes_accesslog` | `id` integer PK; `user_agent`, `http_accept`, `path_info`, `session_hash` varchars; nullable `ip_address` inet and `username` varchar; `attempt_time` timestamp; nullable `logout_time` timestamp. |
| `axes_accessfailurelog` | `id` integer PK; `user_agent`, `http_accept`, `path_info` varchars; nullable `ip_address` inet and `username` varchar; `attempt_time` timestamp; `locked_out` boolean. |
| `axes_accessattemptexpiration` | `access_attempt_id` integer PK and FK to `axes_accessattempt`; `expires_at` timestamp. |
| `django_session` | `session_key` varchar PK; `session_data` text; `expire_date` timestamp. |
| `django_cache` | `cache_key` varchar PK; `value` text; `expires` timestamp. |

The framework foreign keys connect permissions to content types, group and user membership rows to their user/group/permission parents, admin log entries to users and content types, and access-attempt expiration rows to login attempts.

## Production security state

Row Level Security (RLS) is disabled on all 32 public tables, including booking, quote, subscriber, admin, session and cache tables. Supabase’s schema inspection warns that the `anon` and `authenticated` Supabase client roles can read and modify rows when using Supabase client APIs. RLS was left unchanged as previously directed. This is a database/API-role exposure concern; it is distinct from access rules implemented by the Django website. Enabling RLS without policies could block legitimate database access, so no policy or schema change was made for this report.

## Schema difference to resolve

Production `website_sitesettings` contains `whatsapp_number`, but the current checked-out `website/models.py` and tracked migrations contain no such field. The live database can store it, but Django currently has no model-level field for reading or editing it. This is schema drift and should be reconciled in a separately authorized code/database change.
