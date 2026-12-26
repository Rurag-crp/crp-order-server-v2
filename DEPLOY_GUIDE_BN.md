# CRP Order — Render Deploy Guide (Bangla)

## এই Repository-তে কী আছে
FastAPI backend API। এটি নিজে Android APK বা সম্পূর্ণ Admin website নয়।

## Deploy
1. https://dashboard.render.com/ খুলে GitHub দিয়ে sign in করুন।
2. New + → Blueprint নির্বাচন করুন।
3. Repository: Rurag-crp/crp-order-server-v2, branch: main।
4. Blueprint-এ Environment Variables দিন:
   - DATABASE_URL: Supabase-এর PostgreSQL connection URI (গোপন রাখবেন)।
   - BOOTSTRAP_ADMIN_ID: employees টেবিলে থাকা Admin হিসেবে ব্যবহার করবেন এমন Employee ID।
   - BOOTSTRAP_ADMIN_PASSWORD: শক্তিশালী অস্থায়ী Admin password।
   - JWT_SECRET: Render generate করবে।
5. Apply চাপুন। Deploy শেষে পাওয়া URL-এর /health খুলে status ok এবং database connected দেখুন।
6. প্রথম Admin তৈরি করতে POST /auth/bootstrap-admin একবার কল করতে হবে। তারপর Render থেকে BOOTSTRAP_ADMIN_PASSWORD সরিয়ে redeploy করুন।

## নিরাপত্তা
কোনো password বা DATABASE_URL GitHub-এ commit করবেন না। এগুলো শুধু Render Environment Variables-এ রাখবেন।
Free service নিষ্ক্রিয় থাকলে sleep করতে পারে; প্রথম request দেরি হতে পারে।
Live database integration test ছাড়া API production-ready নয়। Android app, Admin UI এবং offline sync client আলাদাভাবে তৈরি ও পরীক্ষা করতে হবে।
