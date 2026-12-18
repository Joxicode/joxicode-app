-- 1. Columns for media, sessions and offline classes
alter table joxicode_lessons add column if not exists offline_price numeric, add column if not exists content text, add column if not exists video_url text;
alter table joxicode_ebooks add column if not exists cover_url text, add column if not exists file_url text;

-- 2. Storage for uploads (public read, admin write)
insert into storage.buckets (id, name, public) values ('joxicode-media', 'joxicode-media', true) on conflict do nothing;
create policy "admin uploads" on storage.objects for insert with check (bucket_id = 'joxicode-media' and joxicode_is_admin());
create policy "admin deletes" on storage.objects for delete using (bucket_id = 'joxicode-media' and joxicode_is_admin());

-- 3. Demo lessons (sessions are one per line). Prices 0 are free demos.
insert into joxicode_lessons (title, description, category, level, price, offline_price, is_published, content) values
('Python for Beginners', 'Start programming with simple projects.', 'Programming', 'Beginner', 0, 25000, true, E'Installing Python and your editor\nVariables and data types\nIf statements and loops\nFunctions\nBuild a small calculator'),
('Web Development with HTML, CSS and JavaScript', 'Build and publish your first website.', 'Web', 'Beginner', 15000, 40000, true, E'How websites work\nHTML structure\nStyling with CSS\nJavaScript basics\nPublish your site'),
('Build Mobile and Web Apps with Flet', 'Create full apps in Python.', 'App development', 'Intermediate', 20000, 50000, true, E'Flet basics\nLayouts and navigation\nConnect Supabase\nDeploy to Render'),
('UI and UX Design Basics', 'Design screens people enjoy using.', 'Design', 'Beginner', 0, 30000, true, E'Design principles\nColour and type\nWireframes\nPrototype a mobile app'),
('AI Tools and Prompting', 'Use AI to work faster.', 'AI', 'Beginner', 10000, 30000, true, E'What AI can and cannot do\nWriting strong prompts\nAI for research\nAI for content\nAutomate simple tasks'),
('Digital Marketing and Monetization', 'Turn skills into income online.', 'Business', 'Beginner', 12000, 35000, true, E'Pick your offer\nBuild an audience\nSell digital products\nTrack your results');

-- 4. Demo ebooks
insert into joxicode_ebooks (title, description, category, price, is_published) values
('Digital Skills Starter Guide', 'A free overview of the skills in demand.', 'Guide', 0, true),
('AI Sprint: Prompts That Work', 'Ready-to-use prompts for business and study.', 'AI', 3500, true),
('Launch Your First App', 'From idea to live app, step by step.', 'Development', 5000, true),
('Monetize Your Skills', 'Seven ways to earn from what you know.', 'Business', 4500, true);
