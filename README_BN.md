# CRP Order Backend v2 (প্রস্তুতিমূলক API)

এটি Backend API source; এটি নিজে থেকে Android APK বা Admin website নয়।

## গুরুত্বপূর্ণ
- বর্তমান Supabase schema-র সঙ্গে মিলিয়ে লেখা হয়েছে; `orders.idempotency_key` কলাম যোগ করতে `migrations/001_idempotency_and_notes.sql` একবার SQL Editor-এ চালাতে হবে। আগে backup নিন।
- পুরনো ডেটা truncate/drop করার কোনো নির্দেশ নেই।
- Employees-এর role UNASSIGNED এবং password_hash NULL থাকলে তারা login করতে পারবে না; Admin-কে একবার bootstrap করে role/password সেট করতে হবে।
- `BOOTSTRAP_ADMIN_ID` অবশ্যই employees টেবিলে থাকা Employee ID হতে হবে। `BOOTSTRAP_ADMIN_PASSWORD` একটি শক্তিশালী অস্থায়ী গোপন পাসওয়ার্ড। Bootstrap endpoint একবারই কাজ করবে; পরে Render environment থেকে দুইটি variable সরিয়ে দিন।
- Supabase service/database credentials শুধু server environment-এ রাখবেন; GitHub-এ নয়, ChatGPT-তে নয়।

## Deploy settings
Root Directory: `.` (repository root-এ app/ এবং requirements.txt থাকতে হবে)
Build: `pip install -r requirements.txt`
Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
Environment: DATABASE_URL, JWT_SECRET; bootstrap variables শুধু প্রথম Admin তৈরির সময়।

## API
`/health`, `/docs`, `/auth/login`, `/auth/change-password`, `/auth/bootstrap-admin`, `/me`, `/customers`, `/products`, `/orders`, `/sales/summary`; Admin: `/admin/*`; Depot: `/depot/*`।

## সীমাবদ্ধতা/পরবর্তী কাজ
এই সংস্করণ production-certified নয়। Role hierarchy assignment UI, full audit coverage, customer-source label mapping, detailed monthly report, print/PDF, Android client, responsive web Admin/Depot UI, offline local queue/sync client, automated tests, backup/restore drill, security review এবং real device testing এখনো বাকি। Sales summary endpoint approved order-ই গণনা করে; production rollout-এর আগে role scope এবং concurrency tests আবশ্যক।
